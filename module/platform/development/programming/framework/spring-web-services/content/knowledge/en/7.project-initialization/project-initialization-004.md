# Organizing Directories for Contracts, Generated Code, Endpoints, Services, and Clients

## 1. Why Is Project Structure Part of Contract-First SOAP Design?

Suppose a team builds an order lookup service over SOAP for an ERP system. They agree on XSD/WSDL with partners, use JAXB to generate Java classes, build endpoints with Spring Web Services (Spring-WS), and write a SOAP client to call an accounting system. When a project is small, putting all XSDs, Java files, and configs in one folder seems convenient. Yet without clear separation between **public contracts**, **auto-generated code**, and **application logic**, a single schema change easily triggers cascading edits across business services and clients.

Common real-world incidents include:

- Developers directly edit generated JAXB classes to add validation. The next build regeneration overwrites those edits.
- Endpoints return JPA entities directly; internal storage structure leaks into XML, causing the schema to mutate alongside database changes.
- The same XSD is copied to both server and client and edited independently on each side; mismatches surface only at integration time.
- SOAP clients are written inside business services with hardcoded URLs, certificates, and retry logic; testing or swapping endpoints becomes painful.
- Tests only invoke Java methods directly without verifying namespaces, XML payloads, SOAP Faults, or exposed WSDLs.

The **Project Initialization** chapter of the **SPRING_WEB_SERVICES** module addresses these issues upfront: organizing project layout for **contract-first** SOAP development, managing XSD/WSDL, JAXB mapping, creating Spring-WS endpoints, structuring SOAP clients, and reserving clear boundaries for interceptors, XML security, WS-Security, certificates, and compatibility testing.

**After this lesson, you will be able to:**

1. Propose a scalable directory structure for a Spring-WS project.
2. Identify which files are contract sources, which are generated from contracts, and which are application code.
3. Establish the **XSD/WSDL → JAXB → endpoint/mapper → application service** flow without leaking generated classes into the domain.
4. Organize SOAP clients, configuration, and test directories by clear responsibility.
5. Manage version lifecycles, builds, testing, and security without introducing reverse dependencies between layers.

## 2. Three Artifact Groups That Must Be Distinguished

A contract-first project typically has three component groups with distinct lifecycles:

| Group | Who Produces It? | Stored in Source Control? | Who Can Edit It? |
|---|---|---|---|
| **XSD/WSDL Contracts** | Integration team and consumers mutually agree | **Yes**, single source of truth for the public interface | Changes require review/versioning/contract tests |
| **Generated JAXB Code** | XJC/JAXB tools from schemas and bindings | Usually **no**; regenerated inside build directories | Never hand-edit; change schema or binding customizations |
| **Application Code** | Software developers | **Yes** | Endpoints, mappers, domain, application services, client adapters, config |

Fundamental rule: **generated code is a build artifact**, not the place to define business rules. To change XML structure, update the XSD/WSDL and regenerate. To change logic, update application services or mappers. To adjust generated Java types, configure JAXB bindings/versions rather than editing individual generated files.

### 2.1. Desired Dependency Diagram

```mermaid
flowchart TD
    C["XSD/WSDL (source-controlled contract)"] --> G["XJC/JAXB code generation"]
    G --> J["Generated JAXB DTO"]
    J --> M["SOAP mapper / adapter"]
    E["Spring-WS @Endpoint"] --> M
    M --> A["Application service / use case"]
    A --> D["Domain model and rules"]
    A --> P["Repository / gateway interface"]
    P --> I["Infrastructure implementation"]
    X["SOAP client adapter"] --> J
    X --> W["WebServiceTemplate + transport/security"]
```

Arrows represent direct usage or code generation flow, not a mandate that every box be a separate Maven module. What matters: **the domain never imports generated JAXB classes** and has no dependency on SOAP Envelopes or WSDLs.

## 3. Recommended Directory Structure for a Spring-WS Application

Starting from a single-module Spring Boot application is usually sufficient for this course and mid-sized services. The example uses Maven, Java 17+, and a Jakarta-based Spring/JAXB stack; dependency versions should be aligned with the Spring Boot release adopted by your organization:

```text
partner-orders-soap/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
├── src/
│   ├── main/
│   │   ├── java/com/example/orders/
│   │   │   ├── OrdersApplication.java
│   │   │   ├── config/
│   │   │   │   ├── SoapWebServiceConfiguration.java
│   │   │   │   └── SoapClientConfiguration.java
│   │   │   ├── soap/
│   │   │   │   ├── endpoint/
│   │   │   │   │   └── OrderEndpoint.java
│   │   │   │   ├── mapper/
│   │   │   │   │   └── OrderContractMapper.java
│   │   │   │   ├── fault/
│   │   │   │   │   └── OrderFaultResolver.java
│   │   │   │   └── client/
│   │   │   │       ├── AccountingSoapClient.java
│   │   │   │       └── AccountingContractMapper.java
│   │   │   ├── application/
│   │   │   │   ├── OrderQueryService.java
│   │   │   │   └── OrderCommandService.java
│   │   │   ├── domain/
│   │   │   │   ├── OrderSnapshot.java
│   │   │   │   └── OrderStatus.java
│   │   │   └── infrastructure/
│   │   │       └── OrderRepositoryAdapter.java
│   │   └── resources/
│   │       ├── application.yml
│   │       └── contracts/
│   │           ├── orders/
│   │           │   └── v1/
│   │           │       ├── orders.xsd
│   │           │       └── orders.wsdl      (if using static WSDL)
│   │           └── accounting/
│   │               └── v1/
│   │                   ├── accounting.wsdl
│   │                   └── accounting.xsd
│   └── test/
│       ├── java/com/example/orders/
│       │   ├── soap/endpoint/OrderEndpointTest.java
│       │   ├── soap/client/AccountingSoapClientTest.java
│       │   └── application/OrderQueryServiceTest.java
│       └── resources/soap/
│           ├── request/get-order-valid.xml
│           ├── request/get-order-invalid.xml
│           ├── response/get-order-valid.xml
│           └── fault/order-not-found.xml
└── target/
    ├── generated-sources/jaxb/
    │   ├── com/example/orders/soap/generated/orders/v1/
    │   └── com/example/orders/soap/generated/accounting/v1/
    ├── classes/
    └── ...
```

Files marked `(if using static WSDL)` illustrate an option; you generally do not both store a static WSDL and have Spring-WS dynamically generate a WSDL for the same address. The `target/` directory appears only after building and should normally be ignored in Git.

### 3.1. Purpose of Each Directory

| Directory | Contents and Responsibilities | Keep Out |
|---|---|---|
| `resources/contracts/orders/v1/` | XSD/WSDL managed as the service's published contract | Java classes, business logic |
| `resources/contracts/accounting/v1/` | External WSDL/XSD consumed by the SOAP client | Arbitrarily modified files treated as partner's official contract |
| `target/generated-sources/jaxb/` | Java generated by XJC/JAXB; builds can wipe and recreate it | Hand-written logic, manually edited annotations |
| `soap/endpoint/` | Receives SOAP requests, invokes use cases, returns payloads or Faults | SQL, long-running business transactions, scattered audit policies |
| `soap/mapper/` | Converts JAXB DTOs ↔ application models | HTTP calls, repositories, major business decisions |
| `application/` | Use cases, transaction boundaries, orchestration, and business policies | Direct references to SOAP Envelope/`WebServiceTemplate` |
| `domain/` | Business concepts, rules, and state | Generated JAXB classes, servlets, SOAP headers |
| `soap/client/` | Adapters calling external SOAP services, mapping requests/responses, handling Faults | Hardcoded URLs and passwords in source |
| `config/` | Spring-WS endpoint, marshaller, HTTP message sender, and security setup | Order business logic |
| `test/resources/soap/` | Representative request/response/Fault XMLs matching the contract | Arbitrary snapshots bypassing schema review |

**Package names are not mandated by Spring-WS.** What must stay stable are dependency direction and responsibilities. Small projects can place `endpoint` directly under the root package; larger projects can slice by business capability, such as `orders`, `billing`, and `shipping`, each owning its adapters.

## 4. Contracts as the Source of Truth: Where Do XSD and WSDL Live?

In **contract-first**, store XSD/WSDL inside `src/main/resources` or a dedicated contract module so that:

- Builds load schemas from a deterministic path.
- Spring-WS can read XSDs and publish WSDLs.
- Test suites validate against the exact production schemas.
- Git surfaces contract changes clearly during code reviews.
- Consuming teams receive the exact approved artifacts.

Simple example for `contracts/orders/v1/orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://schemas.example.org/orders/v1"
           targetNamespace="https://schemas.example.org/orders/v1"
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
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

This XSD defines two **global elements** whose local names follow the `Request`/`Response` convention. Spring-WS can use it to derive a WSDL 1.1 with the `GetOrder` operation via `DefaultWsdl11Definition`.

### 4.1. Namespace, Version, and Package Are Three Distinct Concepts

| Element | Example | Role |
|---|---|---|
| XML target namespace | `https://schemas.example.org/orders/v1` | Distinguishes wire QNames; client/server use it to identify payloads |
| WSDL service/port/binding | `OrdersPort`/`OrdersService` | Advertises operations and communication bindings |
| Java generated package | `com.example.orders.soap.generated.orders.v1` | Organizes Java build artifacts; customizable via bindings |
| XSD folder | `contracts/orders/v1/` | Organizes artifacts in the repository |

Public namespaces and element names are **part of the wire protocol**. Renaming Java packages or relocating application code normally does not force partners to alter SOAP requests; changing namespaces can prevent `@PayloadRoot`, JAXB, and legacy clients from recognizing messages.

Do not invent a new namespace just because a folder moved; contract versioning requires an explicit decision and review.

### 4.2. Static WSDL or Generated WSDL?

Both options fit comfortably within a contract-first workflow:

**Approach A — XSD as input, Spring-WS generates WSDL 1.1.** Well suited for relatively straightforward document/literal services using `GetOrderRequest`/`GetOrderResponse` naming conventions. Always inspect the final WSDL: operation names, bindings, SOAPAction, port, and exposed URL.

**Approach B — Maintain a partner-approved static WSDL.** Well suited when WSDL structure, bindings, headers, policies, faults, and endpoints must remain strictly as agreed. Expose the static WSDL via `SimpleWsdl11Definition` while generating JAXB classes from the same XSD.

Never silently replace a published WSDL with an auto-generated one of different structure simply because the Spring-WS server still starts up fine. The contract signature is what consumers observe on the wire.

## 5. Where Is Generated JAXB Code Placed and How Is It Created?

JAXB bridges XML contracts and Java objects. Typical pipeline:

```mermaid
flowchart LR
    X["orders.xsd"] --> P["XJC/JAXB generation"]
    P --> G["target/generated-sources/jaxb"]
    G --> J["GetOrderRequest / GetOrderResponse"]
    J --> E["@Endpoint / @RequestPayload"]
    J --> C["SOAP client marshalling"]
```

**Important convention:** assign a dedicated generated package, e.g. `com.example.orders.soap.generated.orders.v1`. Avoid placing generated types in `domain` or alongside endpoints; later, when generating schema v2, v1 and v2 can coexist cleanly.

### 5.1. Foundational Dependencies

For Spring Boot using Spring-WS, `pom.xml` typically includes the starter:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web-services</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.ws</groupId>
    <artifactId>spring-ws-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

This is an illustrative dependency snippet, not a complete `pom.xml`. The project must configure the Spring Boot parent or dependency management, JDK, build plugins, and compatible Spring-WS/JAXB versions. On modern Jakarta-based stacks, generated code must use Jakarta JAXB API/runtime; never mix legacy `javax.xml.bind.*` with modern `jakarta.xml.bind.*`.

### 5.2. Generating Classes from XSD During the Build Phase

One option is a Maven XJC/JAXB plugin. The configuration example below shows **`org.jvnet.jaxb:jaxb-maven-plugin`** from the JAXB RI ecosystem; pin the concrete plugin version to match your project's JDK and JAXB stack:

```xml
<plugin>
  <groupId>org.jvnet.jaxb</groupId>
  <artifactId>jaxb-maven-plugin</artifactId>
  <version>4.0.8</version>
  <executions>
    <execution>
      <id>generate-orders-v1</id>
      <goals>
        <goal>generate</goal>
      </goals>
      <configuration>
        <schemaDirectory>
          src/main/resources/contracts/orders/v1
        </schemaDirectory>
        <schemaIncludes>
          <include>orders.xsd</include>
        </schemaIncludes>
        <generatePackage>
          com.example.orders.soap.generated.orders.v1
        </generatePackage>
        <generateDirectory>
          target/generated-sources/jaxb
        </generateDirectory>
      </configuration>
    </execution>
  </executions>
</plugin>
```

This snippet illustrates how to **specify schema paths, target package, and output directory**; it does not guarantee compatibility across every plugin release or organizational build policy. Verify the plugin/version, JAXB dependencies, generation flags, and source root registered in your build. Other XJC tools such as Gradle plugins have their own property names and conventions.

With Maven, common commands are:

```bash
./mvnw clean generate-sources
./mvnw test
```

On Windows, use `mvnw.cmd` or the Maven command configured in your environment. Do not generate Java files into `src/main/java` unless the organization explicitly decides to and enforces guards against manual edits; standard practice generates into `target/`, which can be cleaned and regenerated anytime.

### 5.3. Ensuring Reproducible Builds

So a CI runner generates the exact same model as a developer's workstation:

1. Pin the JDK, Maven/Gradle wrapper, JAXB/XJC plugin, and related dependency versions.
2. Store XSDs and binding files in the repository.
3. Never hand-edit generated classes after generation.
4. Ensure a clean build runs `generate-sources` and `test` without relying on committed generated files.
5. Control schema imports/includes from trusted local sources; never let builds fetch "latest" XSDs from mutable URLs.

If the tool generates `JAXBElement<T>` instead of a class annotated with `@XmlRootElement`, endpoints and SOAP clients must use `ObjectFactory`/appropriate adapters. Do not manually edit generated classes to "add" annotations.

## 6. Endpoint: Translating SOAP into Application Calls

The endpoint translates public payloads into use case invocations. It should stay thin so changes to schemas, SOAP versions, or interceptors never pollute business logic.

Example:

```java
package com.example.orders.soap.endpoint;

import com.example.orders.application.OrderQueryService;
import com.example.orders.soap.mapper.OrderContractMapper;
import com.example.orders.soap.generated.orders.v1.GetOrderRequest;
import com.example.orders.soap.generated.orders.v1.GetOrderResponse;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS =
            "https://schemas.example.org/orders/v1";

    private final OrderQueryService orderQueryService;
    private final OrderContractMapper mapper;

    public OrderEndpoint(
            OrderQueryService orderQueryService,
            OrderContractMapper mapper) {
        this.orderQueryService = orderQueryService;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        var order = orderQueryService.findById(request.getOrderId());
        return mapper.toResponse(order);
    }
}
```

With the illustrative XSD contract above, `@PayloadRoot` matches `{https://schemas.example.org/orders/v1}GetOrderRequest`. The Java method name `getOrder` does not dictate the SOAP element name. The code assumes XJC generated `GetOrderRequest` and `GetOrderResponse` from the schema with the expected getters/setters.

An endpoint should make three responsibilities clear:

- **Receive:** Spring-WS selects the method by payload QName after configured authentication/validation checks.
- **Dispatch:** converts XML data into application service inputs and executes the use case.
- **Respond:** mapper creates the JAXB response or an exception resolver builds a contract-compliant SOAP Fault.

Never put SQL queries, long HTTP retries, pricing rules, or certificate loading directly inside `OrderEndpoint`.

### 6.1. Mapper Decoupling Contract from Domain

Suppose the application service returns a model:

```java
package com.example.orders.domain;

public record OrderSnapshot(String id, String status) {
}
```

The mapper converts between domain models and XSD-generated DTOs:

```java
package com.example.orders.soap.mapper;

import com.example.orders.domain.OrderSnapshot;
import com.example.orders.soap.generated.orders.v1.GetOrderResponse;
import org.springframework.stereotype.Component;

@Component
public class OrderContractMapper {

    public GetOrderResponse toResponse(OrderSnapshot snapshot) {
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(snapshot.id());
        response.setStatus(snapshot.status());
        return response;
    }
}
```

The endpoint and mapper depend on generated JAXB types, while `OrderSnapshot` has no awareness that `GetOrderResponse` exists. When XSD v2 arrives, the app can add a v2 mapper while sharing the same domain model.

### 6.2. Controlling the Request/Response Lifecycle

`GetOrder` is a query. Commands like `SubmitOrder`, however, need idempotency across client timeouts, authorization, and transaction boundaries. That logic belongs in application services/gateways with an appropriate backing store; never solve it by modifying generated DTOs or storing temporary state in a singleton endpoint.

Layer separation also supports data protection: the endpoint receives the payload, while the application service verifies the caller is authorized to read that `orderId`. An XSD-valid XML request does not prove caller authorization.

## 7. Application Service and Domain: Keeping Business Logic SOAP-Independent

`OrderQueryService` lives in `application/`:

```java
package com.example.orders.application;

import com.example.orders.domain.OrderSnapshot;

public interface OrderQueryService {
    OrderSnapshot findById(String orderId);
}
```

The implementation queries a repository or calls another system; when an order is missing, it throws a business exception mapped to a Fault at the SOAP boundary:

```java
package com.example.orders.application;

import com.example.orders.domain.OrderSnapshot;
import org.springframework.stereotype.Service;

@Service
public class DefaultOrderQueryService implements OrderQueryService {
    private final OrderGateway gateway;

    public DefaultOrderQueryService(OrderGateway gateway) {
        this.gateway = gateway;
    }

    @Override
    public OrderSnapshot findById(String orderId) {
        return gateway.find(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

In this example, `OrderGateway` is a data-access interface and `OrderNotFoundException` is an application-defined business exception. Their full definitions are omitted because the lesson focuses on **structure and dependency direction**.

**Why use an interface/gateway?** Application services can be tested with mock gateways; swapping a database for an ERP or queue never alters the SOAP contract. Repository adapters in `infrastructure/` can use JPA, JDBC, or external clients without the domain knowing implementation details.

### 7.1. Never Expose Raw Java Exceptions onto the Contract

Consumers do not understand Java's `OrderNotFoundException`. Spring-WS must map that error to a SOAP Fault with stable fault codes, reasons, and details if specified by the contract. Renaming a Java exception must never force partners to update clients.

A mapping convention table:

| Internal Error | Expected SOAP Result | Where Handled |
|---|---|---|
| `OrderNotFoundException` | Business fault `ORDER_NOT_FOUND` per spec | `soap/fault/` or exception resolver |
| Schema-invalid XML | Invalid request fault | Schema validation interceptor/resolver |
| Unauthorized caller | Authorization fault per policy | Security layer and fault mapping |
| DB timeout | Appropriate server fault; hide DB details | Application/infrastructure + resolver |

Spring-WS offers `SoapFaultMappingExceptionResolver` and customizable `AbstractSoapFaultDefinitionExceptionResolver`. For typed fault details and WSDL typed faults, design matching XSD/WSDL definitions; never just throw a Java exception and assume clients have an error contract.

## 8. Registering Spring-WS and Exposing WSDLs

Place protocol-layer configuration in `config/` or `soap/config/`, isolated from business logic.

Example Spring-WS configuration using XSD at `resources/contracts/orders/v1/orders.xsd`:

```java
package com.example.orders.config;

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

@EnableWs
@Configuration
public class SoapWebServiceConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersV1Schema() {
        return new SimpleXsdSchema(
                new ClassPathResource("contracts/orders/v1/orders.xsd"));
    }

    @Bean(name = "ordersV1")
    public DefaultWsdl11Definition ordersV1Wsdl(XsdSchema ordersV1Schema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace(
                "https://schemas.example.org/orders/v1");
        wsdl.setSchema(ordersV1Schema);
        return wsdl;
    }
}
```

When listening at the root context path, this configuration typically exposes the WSDL at `/ws/ordersV1.wsdl`. The SOAP request endpoint is `/ws` (which may differ behind a reverse proxy or environment config). The `GetOrder` operation is derived from `GetOrderRequest`/`GetOrderResponse` element names per WSDL generation conventions.

**Note for Spring Boot:** Web Services starter versions include their own auto-configuration. When explicitly registering a servlet as shown, verify you do not register **two `MessageDispatcherServlet` instances** on the same path. A project can rely entirely on Boot auto-configuration or register manually; do not do both without a clear reason.

`setTransformWsdlLocations(true)` rewrites WSDL addresses based on incoming requests; behind a reverse proxy or API gateway, verify the actual HTTPS scheme, public host, and forwarded headers. A WSDL advertising internal hostnames misconfigures clients even when the SOAP endpoint itself works.

### 8.1. Grouping Configuration by Responsibility

| Bean / Config | Role |
|---|---|
| `MessageDispatcherServlet` | HTTP entry point for SOAP |
| `XsdSchema` | Loads schemas for WSDL generation or validation |
| `DefaultWsdl11Definition` / `SimpleWsdl11Definition` | Exposes generated WSDL from XSD or static WSDL |
| `EndpointInterceptor` / `PayloadValidatingInterceptor` | Cross-cutting concerns, validation |
| `SoapFaultMappingExceptionResolver` | Maps exceptions to Faults |
| `Wss4jSecurityInterceptor` | Message-level WS-Security policies when contract requires |
| `WebServiceTemplate` + marshaller | Outbound SOAP calls inside client adapters |

Avoid cramming everything into a thousand-line configuration class. Split into `SoapEndpointConfiguration`, `SoapSecurityConfiguration`, and `SoapClientConfiguration` as contracts, certificates, or endpoints grow. Conversely, avoid creating excessive config classes just to wrap one line of code; split based on real responsibility.

## 9. Organizing SOAP Clients Calling External Systems

Spring-WS supports both **server** and **client** roles. A single service might receive SOAP from partner ERP A while calling SOAP on partner ERP B. Separate:

- Contracts you **publish** (`orders/v1/orders.xsd`).
- Contracts **owned by partners** that you merely consume (`accounting/v1/accounting.wsdl` and related XSDs).
- Java JAXB generated packages per contract.
- Adapters per external system, each with its own mappers and endpoint/security configs.

Diagram:

```mermaid
flowchart LR
    E["Orders @Endpoint"] --> A["Order application service"]
    A --> G["AccountingGateway (interface)"]
    G --> C["AccountingSoapClient"]
    C --> T["WebServiceTemplate"]
    T --> P["Partner Accounting SOAP"]
    R["accounting.wsdl/xsd"] --> X["Generated accounting JAXB"]
    X --> C
```

The application service knows only `AccountingGateway`, an interface expressed in internal domain terms. The SOAP adapter implements that interface using `WebServiceTemplate`. If SOAP later switches to REST or the partner changes, the application service requires no edits.

### 9.1. Sample Marshaller and Client Template Configuration

```java
package com.example.orders.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller accountingMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
                "com.example.orders.soap.generated.accounting.v1");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate accountingWebServiceTemplate(
            Jaxb2Marshaller accountingMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(accountingMarshaller);
        template.setUnmarshaller(accountingMarshaller);
        // URI should come from environment configuration in real applications.
        template.setDefaultUri("https://accounting.example.org/ws");
        return template;
    }
}
```

This is an **illustrative skeleton** for a JAXB client; the endpoint URL is an example domain, not a live service. In production projects, URLs, timeouts, truststores, credentials, SOAP versions, and WS-Security policies should be externalized properly. If generated classes use `JAXBElement` for the root element, the adapter must wrap elements using `ObjectFactory` before calling `marshalSendAndReceive`.

### 9.2. Organizing Environment Configuration

Example in `application.yml`:

```yaml
app:
  soap:
    accounting:
      endpoint: https://accounting.example.org/ws
      connect-timeout: 3s
      read-timeout: 10s
```

Timeout values are illustrative; choose them from actual SLAs and retry policies. Config files can reference environment variables or secret managers. Never commit passwords, private keys, or secret keystore contents to the repository. Declaring properties does not automatically apply timeouts to `WebServiceTemplate`; bind them via `@ConfigurationProperties` or an equivalent Spring mechanism and pass them to the message sender.

### 9.3. SOAPAction, Faults, and Retries

Some SOAP 1.1 contracts require a specific SOAPAction. With `WebServiceTemplate`, supply a `SoapActionCallback` on `marshalSendAndReceive` matching the approved binding. Never guess SOAPAction from Java method names.

Client adapters must also translate SOAP Faults and network failures into meaningful application-level errors. Distinguish:

| Situation | Client Handling Strategy |
|---|---|
| Valid SOAP response | Unmarshal JAXB, map to internal model |
| Business SOAP Fault | Safely extract fault code/detail; map to business exception/result |
| Server-side SOAP Fault | Evaluate retryability based on contract and operation type |
| Timeout after side-effect command | Outcome may be unknown; use idempotency keys/reconciliation |
| Invalid signature/certificate | Do not retry indefinitely; raise configuration/security alert |

Do not let the application service depend on `SoapFaultClientException` details when the boundary adapter can translate errors into stable internal types.

## 10. Splitting into Modules When Contracts and Clients Are Reused

A single-module layout enables a fast start. When multiple services share contracts or server/client teams deploy on independent lifecycles, consider splitting:

```text
partner-order-integration/
├── pom.xml                        (aggregator)
├── partner-order-contract/
│   ├── pom.xml
│   └── src/main/resources/
│       └── contracts/orders/v1/orders.xsd
├── partner-order-soap-server/
│   ├── pom.xml
│   └── src/main/java/.../
│       ├── soap/endpoint/
│       ├── soap/mapper/
│       ├── application/
│       └── domain/
└── partner-accounting-soap-client/
    ├── pom.xml
    └── src/main/java/.../
        ├── adapter/
        └── config/
```

There are two strategies for publishing contract artifacts:

1. **Share only XSD/WSDL:** each consumer generates JAXB using its own toolchain. Suitable for polyglot integrations; the contract itself has zero Java dependency.
2. **Also share a generated Java binding artifact:** Java apps sharing the same JAXB/model versions can consume the pre-generated dependency, provided Jakarta compatibility, runtime, and versioning are tightly controlled. .NET partners do not need a Java JAR.

Recommended dependency rules:

```text
SOAP server adapter ──> contract/bindings
SOAP client adapter ──> external contract/bindings
Application core    ──> domain
SOAP adapters       ──> application ports
Domain              ──> (no dependency on JAXB/Spring-WS)
```

Do not split modules simply because a project has one XSD and one endpoint; dependency versioning, CI, and release overhead increase before delivering value. **Reuse needs, ownership, and release cadences** are the real drivers.

## 11. Generating Code from Multiple Schemas and Managing Versions

A single application may call `accounting/v1` and `shipping/v2` SOAP APIs while exposing `orders/v1`. Running XJC into a single shared package causes problems:

- Duplicate class names like `GetStatusRequest` collide.
- Type names overwrite each other or bind to wrong namespaces.
- It becomes unclear which classes belong to which WSDL when partners upgrade versions.

Organize inputs and packages by **contract + version**:

| Contract | Primary Input | Suggested Generated Package |
|---|---|---|
| Published Orders v1 | `contracts/orders/v1/orders.xsd` | `...generated.orders.v1` |
| Consumed Accounting v1 | `contracts/accounting/v1/accounting.wsdl` and companion XSD | `...generated.accounting.v1` |
| Consumed Shipping v2 | `contracts/shipping/v2/shipping.wsdl` and related XSDs | `...generated.shipping.v2` |

To prevent package collisions, configure separate plugin executions or split into separate contract modules if your plugin/build tool requires it. Ensure schema imports/includes resolve to trusted artifacts and builds never depend on unstable external URLs.

**V1 and v2 can run side-by-side:** keep both generated packages and endpoint mappings keyed by distinct QName namespaces. V1 and v2 mappers can target the same application model when business semantics align. Retire v1 only after deprecation policy windows close and all consumers have migrated.

## 12. Layered Testing and Where Tests Belong

A well-organized `test` directory mirrors the levels of guarantees you verify:

| Test Type | Where to Place It | Purpose |
|---|---|---|
| XSD/WSDL contract validation | `src/test/resources/contracts` or `src/test/java/.../contract` | Schema validity, QNames, types, cardinality, WSDL consistency |
| JAXB marshal/unmarshal | `.../soap/mapper` | XML ↔ generated DTO, namespaces, fields, decimals/timezones |
| Endpoint integration | `.../soap/endpoint` | `@PayloadRoot` routes correctly, SOAP responses/Faults conform |
| Application unit/integration | `.../application` | Business rules, authorization, transactions, idempotency independent of SOAP |
| SOAP client contract | `.../soap/client` | Outbound XML/SOAPAction correctness; response/Fault interpretation |
| Security/infrastructure | `.../soap/security` or integration tests | WS-Security, certificates, secure XML parser, timeouts, proxies |
| Interoperability | Cross-system/consumer test suite | Non-Spring clients parse WSDL and successfully invoke the service |

### 12.1. Golden XML: Minimal Example

In `src/test/resources/soap/request/get-order-valid.xml`:

```xml
<ord:GetOrderRequest
    xmlns:ord="https://schemas.example.org/orders/v1">
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
```

In `src/test/resources/soap/response/get-order-valid.xml`:

```xml
<ord:GetOrderResponse
    xmlns:ord="https://schemas.example.org/orders/v1">
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:status>PAID</ord:status>
</ord:GetOrderResponse>
```

These samples are **payload fragments**, suited for `MockWebServiceClient` tests; external SOAP clients send/receive full `Envelope/Body` wrappers. When comparing XML, assert namespace URIs, local names, XSD ordering, and values; prefixes like `ord` or `ns2` can differ while XML remains equivalent.

### 12.2. Where Does Spring-WS Testing Fit?

For the server, `MockWebServiceClient` creates a mock client wired to the Spring-WS context, sends XML request payloads to the dispatcher, and asserts responses/Faults. For outbound clients, `MockWebServiceServer` attaches to `WebServiceTemplate` to verify requests emitted by the adapter and return simulated XML responses.

Essential test cases:

1. Valid request with matching namespace → endpoint executes and returns schema-valid response.
2. Wrong namespace/localPart → never misrouted to another operation.
3. Missing `orderId` or XSD violation → receives validation Fault or rejection per design.
4. `OrderNotFoundException` → SOAP Fault with a stable code.
5. SOAP client timeout → application handles unknown outcome per policy without blindly retrying commands.
6. Server behind reverse proxy → WSDL advertises the exact public address.
7. Invalid certificate/WS-Security → rejected before producing side effects.

Unit-testing an endpoint by directly calling `endpoint.getOrder(...)` helps verify mapping, yet never replaces real SOAP message dispatch tests.

## 13. Preparing Space for XML Security, Interceptors, and Certificates

During project initialization, you do not need to implement every security policy immediately in a learning sample, yet **you must establish clean configuration boundaries** so they plug in cleanly later:

```text
src/main/java/com/example/orders/
├── soap/
│   ├── endpoint/
│   ├── fault/
│   └── security/
│       ├── SoapSecurityConfiguration.java
│       └── SoapAuditInterceptor.java
└── config/
    ├── SoapWebServiceConfiguration.java
    └── SoapClientConfiguration.java
```

Responsibilities to separate:

| Responsibility | Typical Setup |
|---|---|
| XML parser security | Disable DTD/external entities, XXE; enforce XML size and depth limits |
| Schema validation | Validate payloads against trusted XSDs, usually via interceptor |
| TLS/mTLS | HTTPS, certificates, and truststores on transport/server/client |
| WS-Security | UsernameToken, signature, encryption, and timestamp per policy, e.g. via `Wss4jSecurityInterceptor` |
| Authorization | Verify actor/partner permissions on `orderId` inside the application boundary |
| Logging/audit | Correlation ID, operation name, latency, errors; mask secret-bearing payloads |

Private keys, passwords, and sensitive credentials do not belong in `resources/contracts/` or generated sources. XSD/WSDL are source-controlled contracts; secret keystores must be provisioned via a secret manager or controlled operational environments. Public certificates may be distributed intentionally per organizational policy, though public certs must never be conflated with private keys.

**Message-level security and transport security are distinct responsibilities:** TLS protects the HTTP channel; WS-Security protects parts of the SOAP message as required when traversing intermediaries. Configure based on actual partner policies rather than attaching an interceptor and assuming all requirements are covered.

## 14. Common Project Organization Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| XSD stored in `target/` | Treating generated files as contract sources | Move source XSD/WSDL to `src/main/resources/contracts` or contract module |
| Business code edits generated JAXB classes | Contract DTOs and domain not separated | Introduce mapper to application/domain models |
| Client and server share an unversioned `generated` package | Different schemas produce colliding class names | Package by contract/version; split executions or modules |
| Endpoint queries repositories and calculates prices | Endpoint carries business logic | Move logic to application service; keep endpoint as coordinator |
| `WebServiceTemplate` appears in domain | Reverse dependency on transport protocol | Introduce gateway interface + SOAP client adapter |
| Hardcoded HTTP URLs and passwords | Environment config not separated | Externalize endpoints, timeouts, TLS/WS-Security secrets |
| Generated files committed then hand-edited | Non-reproducible builds, overwritten changes | Generate during build; pin plugin and schemas |
| Broken compatibility after changing XSD namespace | QName is part of the contract | Version namespaces and test consumers |
| Only Java methods tested, no SOAP tests | Missing XML/WSDL/dispatch verification | Use `MockWebServiceClient`/`MockWebServiceServer` and golden XMLs |
| WSDL exposes internal URLs | Proxy/forwarded headers misconfigured | Inspect WSDL from an external client perspective |
| One folder holds both published and partner-owned schemas | Unclear edit ownership | Separate `contracts/orders` and `contracts/accounting` |

## 15. End-to-End Workflow from Schema to Deployment

```mermaid
sequenceDiagram
    participant BA as Business/Integration
    participant C as Contract repository
    participant B as Build/XJC
    participant S as Spring-WS server
    participant T as Contract tests
    participant P as Partner client
    BA->>C: Agree on operations and XSD/WSDL
    C->>B: Supply approved schema version
    B-->>S: Generated JAXB DTOs
    S->>T: Endpoint + mapper + application logic
    T-->>S: Schema/XML/Fault/interop results
    S-->>P: Expose WSDL + endpoint
    P->>S: Contract-compliant SOAP request
    S-->>P: SOAP response / Fault
```

An actionable implementation workflow:

1. **Lock business scope** and the SOAP operation list before creating project code.
2. **Create contract folders by service + version**; commit XSDs and static WSDLs if any, along with sample requests/responses/Faults.
3. **Select a synchronized toolchain:** JDK, Spring Boot, Spring-WS, JAXB/XJC, Maven/Gradle wrappers.
4. **Configure JAXB generation** into a dedicated build directory with clear contract/version packages.
5. **Write endpoints and mappers** per operation; keep business logic inside application services.
6. **Register schemas/WSDLs and the servlet** consistently with your chosen auto-configuration approach.
7. **Implement SOAP client adapters** when calling external systems; preserve partner WSDLs/XSDs at their exact versions and policies.
8. **Add schema validation, Fault mapping, XML security, transport security**, and resource limits as required.
9. **Test end-to-end from JAXB through SOAP**, including golden XMLs and interoperability checks.
10. **Automate clean CI builds** and verify exposed WSDLs from a production-like environment.

Starting with a clean contract directory gives every schema change a controlled gate: review XSD/WSDL → regenerate DTOs → adapt mappers/endpoints/clients → run contract tests → notify partners of the new version.

## 16. When Should You Adjust the Structure?

No single rigid layout fits every project. Watch for these signals:

| Situation | Appropriate Adjustment |
|---|---|
| Small SOAP service, one schema, one team | Single Spring Boot module with `soap/application/domain` packages is clear enough |
| Multiple SOAP operations for one capability | Group by business capability; split endpoints/mappers as needed |
| One XSD consumed by multiple Java apps | Create a versioned contract artifact or dedicated publication pipeline |
| Both .NET and Java clients consume it | Share standard XSD/WSDL; avoid treating a generated Java JAR as the sole contract |
| Multiple external systems with distinct WSDLs | Separate contract inputs, generated packages, and client adapters per partner/version |
| Must run v1 and v2 simultaneously | Keep schemas, generated bindings, mappers, and QName-mapped endpoints side-by-side |
| Complex WS-Security/certificate policies | Separate security configuration and secrets management per endpoint/partner |

Decisions to split packages or modules must serve **change management, ownership, and testing**. Prematurely splitting modules adds dependency and release overhead without clear gains.

## 17. Practice Exercises

### Exercise 1 — Initialize the Project

Create a Spring Boot application structured like `partner-orders-soap`. Add `orders.xsd` under `src/main/resources/contracts/orders/v1/` and configure JAXB tooling to generate classes into `target/generated-sources/jaxb`. Verify:

- A clean build generates all Java classes completely.
- Generated files are neither hand-edited nor accidentally committed.
- The generated package includes `orders.v1` to avoid collisions with other contracts.
- `OrderEndpoint`, `OrderContractMapper`, `OrderQueryService`, and `OrderSnapshot` sit in their proper layers.

### Exercise 2 — Add a SOAP Client

Assume a partner provides `accounting.wsdl` and companion XSDs. Create `contracts/accounting/v1/` and a separate JAXB generation execution. Implement `AccountingGateway` and `AccountingSoapClient` using `WebServiceTemplate`. Explain:

1. Why the accounting JAXB package must not be mixed with orders.
2. Where endpoint URI and timeouts are configured.
3. How partner SOAP Faults map to internal errors.
4. How you ensure the application service does not import `WebServiceTemplate`.

### Exercise 3 — Build a Contract Test Suite

Write tests for a valid `GetOrderRequest` with the right namespace, a wrong-namespace request, a missing `orderId`, and a nonexistent order. Use `MockWebServiceClient` to verify dispatch/response/Fault; use `MockWebServiceServer` if testing an outbound SOAP client. Run an external standalone SOAP client against the WSDL to verify interoperability.

### Exercise 4 — Upgrade to v2

A partner requests a new version adding shipping information. Do the following:

1. Create `contracts/orders/v2/` and an agreed new version namespace.
2. Generate the `orders.v2` JAXB package alongside `orders.v1`.
3. Write v2 mappers/endpoints while keeping `OrderQueryService` and the shared domain if semantics remain compatible.
4. Verify v1 consumers continue working prior to end-of-support.
5. Define how v1/v2 WSDLs are exposed, the deprecation schedule, and breaking-change tests.

## 18. Pre-Completion Initialization Checklist

- [ ] Source XSD/WSDL organized by contract and version, committed in Git.
- [ ] Version-pinned JAXB/XJC toolchain; clean build generates classes cleanly.
- [ ] Generated Java lives in a separate build directory/package, never hand-edited.
- [ ] Endpoints handle only the SOAP boundary and delegate to application services.
- [ ] Mappers isolate JAXB models from the domain.
- [ ] SOAP clients are outbound adapters reading endpoints/timeouts/certs from proper config.
- [ ] Exposed WSDL matches the SOAP version, namespace, operations, and URL required by partners.
- [ ] Clear places reserved for XML validation, SOAP Faults, interceptors, and policy-driven security.
- [ ] Golden XMLs and SOAP-level server/client tests exist, not merely Java method unit tests.
- [ ] Versioning, CI, and compatibility check processes established for contract changes.

---

**Key Takeaway:** In contract-first Spring Web Services, **XSD/WSDL are version-controlled contracts**, **generated JAXB code is a reproducible build artifact**, and **endpoints, mappers, application services, domain, and SOAP clients** are layers with clear boundaries. Getting organization right at initialization keeps partner contracts stable, makes internal technical changes easier, and lays a clean foundation for SOAP Faults, interceptors, XML/WS-Security, certificates, and compatibility testing in subsequent steps.

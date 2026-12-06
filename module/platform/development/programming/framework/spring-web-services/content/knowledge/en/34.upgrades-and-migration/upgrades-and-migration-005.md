# Starter Names, Auto-Configuration, and Test Support Differences Across Spring Boot Lines

> **Scope:** `SPRING_WEB_SERVICES` — **contract-first** SOAP service development with Spring Web Services (Spring-WS): designing XSD/WSDL, JAXB mapping, implementing `@Endpoint`, invoking services via SOAP clients, handling SOAP Faults, interceptors, XML security, and WS-Security. This lesson focuses on how **Spring Boot 2.7, 3.x, and 4.x** affect dependency declarations, auto-configuration, and testing in enterprise integration systems.

A SOAP service can preserve its WSDL, namespaces, operations, and XML payloads when upgrading Spring Boot, yet that does not guarantee the old build or tests will keep running. The most error-prone differences are **Maven artifact names**, **test annotation packages**, and **the scope of Boot auto-configured components**. Keep three things clearly separated: Spring-WS handles SOAP message processing; Spring Boot configures infrastructure based on classpath and beans; and the XSD/WSDL contract governs partner compatibility.

## 1. Quick Version Matrix

| Aspect | Spring Boot 2.7.x | Spring Boot 3.x (e.g., 3.5.x) | Spring Boot 4.x |
|---|---|---|---|
| SOAP server/client starter | `org.springframework.boot:spring-boot-starter-web-services` | `org.springframework.boot:spring-boot-starter-web-services` | **`org.springframework.boot:spring-boot-starter-webservices`** |
| Old starter on Boot 4 | Canonical name for this line | Canonical name for this line | `spring-boot-starter-web-services` remains as a **deprecated compatibility name**; replace with `spring-boot-starter-webservices` |
| Test dependencies | `spring-boot-starter-test`; add `org.springframework.ws:spring-ws-test` for Spring-WS mocks | Same as Boot 2.7 | **`spring-boot-starter-webservices-test`** (pulls in appropriate test infrastructure transitively) |
| `@WebServiceClientTest` / `@WebServiceServerTest` | `org.springframework.boot.test.autoconfigure.webservices.client/server` | `org.springframework.boot.test.autoconfigure.webservices.client/server` | **`org.springframework.boot.webservices.test.autoconfigure.client/server`** |
| Jakarta/XML binding | Many JAXB/JAX-WS APIs under `javax.*` | Migrated to `jakarta.*` matching Spring Framework 6 | Continues on `jakarta.*`; also adjust Boot imports after module splits |
| Spring-WS auto-configuration | Supports endpoints, servlet, WSDL/XSD, and `WebServiceTemplateBuilder` | Same model, on the new Spring/Jakarta generation | Same operating model; auto-configuration/test classes reorganized into technology-specific modules/packages |

**Key distinction:** `spring-boot-starter-web-services` (**web-services**) and `spring-boot-starter-webservices` (**webservices**) are two different artifact strings. Feature documentation sometimes writes `webservices` without a hyphen; when declaring dependencies for **Boot 2.x/3.x**, verify the artifact for that exact Boot line. For **Boot 4.x**, choose the new artifact without a hyphen between `web` and `services`. Do not confuse the SOAP starter with `spring-boot-starter-web`/`spring-boot-starter-webmvc`: those serve Spring MVC and do not replace the Spring-WS starter.

## 2. Choosing the Right Dependencies for Each Boot Line

### Spring Boot 2.7 or 3.x Project with Maven

Assuming the project already uses `spring-boot-starter-parent` or the `spring-boot-dependencies` BOM matching the **exact Boot version in use**:

```xml
<dependencies>
    <!-- SOAP server, SOAP client, and Spring Web Services -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <!-- Spring-WS MockWebServiceClient/MockWebServiceServer -->
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

On Boot 2.7, legacy JAXB code may import `javax.xml.bind.*`; when moving to Boot 3, you must migrate to the `jakarta.xml.bind.*` API and align JAXB codegen libraries/runtime to the corresponding generation. Do not manually force Spring-WS, Spring Framework, or JAXB versions outside the BOM without verified justification.

### Spring Boot 4.x Project with Maven

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webservices</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webservices-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Boot 4's dedicated Spring-WS test starter bundles test support for this module and pulls in `spring-boot-starter-test`; you typically do not need to declare the generic test starter again just to run SOAP tests. If a module also tests other technologies, add the test starter corresponding to each technology. Using `spring-boot-starter-test-classic` is only a transitional step when migrating legacy apps, not the default choice for new code.

With Gradle, the equivalent idea is:

```gradle
// Boot 3.x
implementation 'org.springframework.boot:spring-boot-starter-web-services'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.ws:spring-ws-test'

// Boot 4.x: replace the dependency block above with
// implementation 'org.springframework.boot:spring-boot-starter-webservices'
// testImplementation 'org.springframework.boot:spring-boot-starter-webservices-test'
```

These are **two mutually exclusive configurations by version**, not lines enabled together in a single build.

## 3. What Does Spring Boot Auto-Configure?

Spring-WS is message-driven: SOAP messages pass through `MessageDispatcherServlet`, get resolved by payload/endpoint mapping, invoke an `@Endpoint` method, and return an XML/SOAP response. Spring Boot can register the servlet and supporting components when dependencies and auto-configuration conditions match.

```mermaid
flowchart LR
    A[SOAP client] --> B[HTTP /soap]
    B --> C[MessageDispatcherServlet]
    C --> D[Endpoint mapping]
    D --> E[Spring-WS @Endpoint]
    E --> F[Business Service]
    E --> G[SOAP response / Fault]
    G --> A
    W[WSDL / XSD contract] -. constrains payload .-> A
    W -. constrains payload .-> E
```

| Capability | Boot Default Support | What the Application Must Still Define |
|---|---|---|
| Receiving SOAP | Registers Spring-WS/`MessageDispatcherServlet` infrastructure when conditions match | `@Endpoint`, `@PayloadRoot` rules, business logic, desired mappings and routes |
| Exposing contracts | Creates `SimpleWsdl11Definition` and `SimpleXsdSchema` beans from WSDL/XSD found at configured locations | Valid XSD/WSDL sets, namespaces, and contract stability |
| Generating WSDL from XSD | `DefaultWsdl11Definition` class exists in Spring-WS | **Must declare the bean and proper parameters**; dynamic WSDL does not appear automatically just by putting an XSD in resources |
| SOAP client | Provides `WebServiceTemplateBuilder` | Create `WebServiceTemplate` yourself, set endpoint URL, marshaller, timeouts, TLS, WS-Security, retries if needed |
| SOAP Fault / WS-Security | Integrates Spring-WS mechanisms | Configure exception resolvers, interceptors, certificates, security policies, and corresponding tests yourself |

**Boot does not auto-create a global `WebServiceTemplate` bean by default.** Boot provides `WebServiceTemplateBuilder` so each client explicitly constructs templates tailored to its partner's contract and authentication. Misunderstanding this commonly triggers `NoSuchBeanDefinitionException` when injecting `WebServiceTemplate` directly without declaring a bean.

Auto-configured SOAP infrastructure does not mean you can skip HTTP testing: servlet path config, reverse proxies, authentication, and live WSDL fetching can still change behavior on deployment.

## 4. Key Properties That Stay Relatively Stable Across Lines

Example `application.yml` for an application storing WSDLs/XSDs under `src/main/resources/wsdl/`:

```yaml
spring:
  webservices:
    path: /soap
    wsdl-locations: classpath:/wsdl
    servlet:
      load-on-startup: 1
```

| Property | Meaning | What to Verify |
|---|---|---|
| `spring.webservices.path` | Base path for the SOAP servlet; default is typically `/services` | Client URLs, reverse proxies, firewalls, and published URLs |
| `spring.webservices.wsdl-locations` | Locations scanned for WSDL/XSD to publish as definition/schema beans | Files must actually exist on classpath after packaging; WSDL files differ from XSD files |
| `spring.webservices.servlet.load-on-startup` | Initialization priority of the SOAP servlet | Mainly when infrastructure errors need to surface early at startup |
| `spring.webservices.servlet.init.*` | Init parameters for the Spring-WS servlet for special needs | Do not blindly copy manual servlet settings from older versions |

Once `spring.webservices.path=/soap` is chosen, SOAP HTTP endpoints are typically handled under `/soap`; a WSDL bean named `orders` is fetched at a path like `/soap/orders.wsdl` when published by Spring-WS. Actual URLs also depend on context path, proxies, and servlet configuration. **Do not treat a downloadable WSDL as proof that endpoints process payloads properly.**

In contract-first projects, prefer **static, versioned WSDLs** once the organization has delivered the contract to consumers. `spring.webservices.wsdl-locations` works well for pre-packaged contracts. If you genuinely want to generate WSDL from XSD, configure beans explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration(proxyBeanMethods = false)
class OrdersContractConfiguration {

    @Bean
    XsdSchema ordersSchema() {
        return new SimpleXsdSchema(new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        var wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/soap");
        wsdl.setTargetNamespace("urn:example:orders:v1");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
```

This example **assumes** `src/main/resources/xsd/orders.xsd` already exists with suitable request/response elements. Inspect the generated WSDL, operation names, and `soap:address` (especially behind a gateway) before releasing to partners. WSDL dynamically generated from XSD can drift unexpectedly if naming rules change; when a contract represents a compatibility commitment, archive the approved WSDL and diff it in CI.

## 5. Accompanying Issues When Upgrading from Boot 2 to Boot 3

The changes are usually broader than the starter name: Boot 3 uses Spring Framework 6 and Jakarta APIs. In a contract-first JAXB project, the minimum typical change looks like:

```java
// Legacy Boot 2.x/JAXB code may use:
import javax.xml.bind.JAXBElement;
import javax.xml.bind.annotation.XmlRootElement;

// Boot 3.x/4.x code with Jakarta JAXB must change to:
// import jakarta.xml.bind.JAXBElement;
// import jakarta.xml.bind.annotation.XmlRootElement;
```

The snippet above illustrates **the difference in imports**; in an actual Java file keep only the import group matching your Boot line. JAXB classes generated from XSD must also be regenerated using a tool version supporting `jakarta.xml.bind.*` when moving to Boot 3/4. Never mix `javax`-compiled bytecode with a Jakarta runtime and try to patch over it by adding multiple JAXB implementations.

Related checklist:

1. Check XJC plugin/codegen, JAXB package (`javax`/`jakarta`), `ObjectFactory`, `JAXBElement`, and generated class namespaces; preserve XML namespaces even if Java packages change.
2. Check that `Jaxb2Marshaller` uses the right `contextPath` or `classesToBeBound`, schema validation, and root element handling (some JAXB types require `JAXBElement`).
3. Inspect the actual XML payload returned, `xsi:nil`, `minOccurs`, element ordering, and date/time formatting; these are the details SOAP partners observe.
4. Verify interceptors, SOAP Fault resolvers, WS-Security, XML signatures, keystores/truststores, and related implementations are compatible with the new Spring-WS line.

If code fails to compile due to `javax.xml.bind.*` or missing packages, fix generated sources and dependencies accordingly; **never change the target namespace to fix a compile error**. Changing namespaces alters the integration contract.

## 6. Testing SOAP Endpoints: Keep Test Semantics, Update Imports by Boot Line

Spring Boot provides the `@WebServiceServerTest` slice test for the server side. It initializes the Spring-WS infrastructure needed for endpoints and supplies `MockWebServiceClient` to send **SOAP payloads via internal dispatch** without opening an HTTP port. This is a fast, reliable way to verify `@PayloadRoot` routing and SOAP response contents.

Example of a small endpoint using `Source` so the exercise does not depend on generated JAXB models:

```java
import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.transform.StringSource;

@Endpoint
public class PingEndpoint {
    public static final String NS = "urn:example:health:v1";

    @PayloadRoot(namespace = NS, localPart = "PingRequest")
    @ResponsePayload
    public Source ping(@RequestPayload Source request) {
        return new StringSource("""
            <p:PingResponse xmlns:p="urn:example:health:v1">
              <p:message>pong</p:message>
            </p:PingResponse>
            """);
    }
}
```

`javax.xml.transform.Source` here is the **Java XML Transformation API** (`javax.xml.transform`), *not* JAXB `javax.xml.bind`. It remains valid on newer Boot lines; do not change it to `jakarta.xml.transform` (no such package exists).

Corresponding test **for Boot 4.x**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webservices.test.autoconfigure.server.WebServiceServerTest;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

@WebServiceServerTest(PingEndpoint.class)
class PingEndpointTest {
    @Autowired
    MockWebServiceClient client;

    @Test
    void traVeDungPayloadSoap() {
        client.sendRequest(withPayload(new StringSource("""
                <p:PingRequest xmlns:p="urn:example:health:v1"/>
                """)))
            .andExpect(payload(new StringSource("""
                <p:PingResponse xmlns:p="urn:example:health:v1">
                  <p:message>pong</p:message>
                </p:PingResponse>
                """)));
    }
}
```

For **Boot 2.7 and 3.x**, most of the test stays the same; change **only the annotation import** in the example above to:

```java
import org.springframework.boot.test.autoconfigure.webservices.server.WebServiceServerTest;
```

Java text blocks in the example require Java 15+; Boot 2.7 can run on Java 17 so they work there as well. If running a Boot 2 project on Java 11, replace text blocks with regular Java strings. `MockWebServiceClient` belongs to **Spring-WS test** (`org.springframework.ws.test.server`), so its import **does not change just because Boot upgraded to 4**.

Test slices do not automatically pull in every business service or repository. For endpoints depending on other beans, declare collaborators appropriately with `@Import`, mock beans per your Boot line, or provide test configuration; avoid booting the entire application just to satisfy one endpoint dependency.

## 7. Testing SOAP Clients: Mock Partners, No Network Calls

`@WebServiceClientTest` runs a client-side slice, configuring `MockWebServiceServer` and integrating with `WebServiceTemplateBuilder`. That is why clients built via the builder are usually easier to test than clients that instantiate `WebServiceTemplate` with `new` and attach message senders manually.

A minimal client working directly with XML (use JAXB marshaling in real projects):

```java
import org.springframework.boot.webservices.client.WebServiceTemplateBuilder;
import org.springframework.stereotype.Service;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.xml.transform.StringResult;
import org.springframework.xml.transform.StringSource;

@Service
public class PartnerPingClient {
    private final WebServiceTemplate template;

    public PartnerPingClient(WebServiceTemplateBuilder builder) {
        this.template = builder.build();
    }

    public String ping() {
        var response = new StringResult();
        template.sendSourceAndReceiveToResult(
            "https://partner.example.invalid/soap",
            new StringSource("""
                <p:PingRequest xmlns:p="urn:example:health:v1"/>
                """),
            response);
        return response.toString();
    }
}
```

Example **Boot 4.x** test; the mock intercepts `WebServiceTemplate` calls with no DNS or partner system needed:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webservices.test.autoconfigure.client.WebServiceClientTest;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

@WebServiceClientTest(PartnerPingClient.class)
class PartnerPingClientTest {
    @Autowired
    MockWebServiceServer server;

    @Autowired
    PartnerPingClient client;

    @Test
    void guiDungRequestVaDocResponse() {
        server.expect(payload(new StringSource("""
                <p:PingRequest xmlns:p="urn:example:health:v1"/>
                """)))
            .andRespond(withPayload(new StringSource("""
                <p:PingResponse xmlns:p="urn:example:health:v1">
                  <p:message>pong</p:message>
                </p:PingResponse>
                """)));

        assertTrue(client.ping().contains("pong"));
        server.verify();
    }
}
```

For **Boot 2.7/3.x**, change the annotation import to:

```java
import org.springframework.boot.test.autoconfigure.webservices.client.WebServiceClientTest;
```

`MockWebServiceServer`, `payload(...)`, and `withPayload(...)` belong to `spring-ws-test`; they **do not move into a Spring Boot 4 package**. Real tests should also assert `SOAPAction`, `QName`, namespaces, SOAP Faults, or XML schemas rather than only checking `contains("pong")`. In slice tests where clients inject `WebServiceTemplate` directly instead of the builder, configure the template explicitly; on Boot 2.7/3.x you can check `@AutoConfigureWebServiceClient(registerWebServiceTemplate = true)`.

## 8. Choosing the Right Test Level After an Upgrade

| Goal | Suggested Tool | What It Catches | What It Cannot Prove Alone |
|---|---|---|---|
| Non-XML Java logic | JUnit/Mockito unit tests | Business branches, exceptions | SOAP contract correctness |
| Server-side SOAP handling | `@WebServiceServerTest` + `MockWebServiceClient` | Payload routing, responses, loaded interceptors/exception handling | HTTP ports, proxies, TLS, production config |
| Client-side SOAP calls | `@WebServiceClientTest` + `MockWebServiceServer` | Outbound XML/SOAP requests and client-side response/fault handling | Real partner compatibility, certificates, networking |
| Bean wiring & auto-configuration | `@SpringBootTest` | Bean assembly, real configuration, auto-configuration conditions | WSDL stability or gateway behavior |
| Contract/compatibility | Versioned WSDL/XSD diffs + XML schema validation + old/new SOAP fixtures | `QName`, namespaces, cardinality, structure, payload readability | TLS/WS-Security if untested |
| Realistic end-to-end | `@SpringBootTest(webEnvironment = RANDOM_PORT)` or integration env sending real HTTP SOAP | Servlet mappings, filters, TLS/proxies when configured realistically | Long-term stability without load testing and alerting |

`@SpringBootTest` and `@WebServiceServerTest` are not the same test type. Use slices for fast feedback loops; keep real HTTP tests to cover integration risks. With a full Spring Boot context, you can combine a dedicated mock auto-configuration annotation (`@AutoConfigureMockWebServiceClient` per package/version) if you want to send mocked SOAP calls without opening a port.

### Non-Negotiable Test Cases for Enterprise Systems

- **Contract-first:** compare WSDL/XSD against the published baseline; verify request/response QNames, namespaces, and required elements.
- **JAXB:** test requests with `xsi:nil`, repeating elements, unfamiliar enums, and Unicode characters; validate XML against XSD and parse with older client versions.
- **SOAP Fault:** send invalid requests; confirm `faultcode`, `faultstring`/`Reason`, and detail match the contract without leaking stack traces or sensitive data.
- **Interceptors:** verify correlation IDs and interceptor execution order; never log payloads containing sensitive information.
- **XML security:** verify XXE/DTD blocking and payload size limits per active policy; update XML parser libraries if relevant security patches exist.
- **WS-Security/TLS:** test signatures, timestamps, expired certificates, trust chains, and invalid signatures; never assume a mock SOAP client tested mTLS.
- **Interoperability:** replay partner SOAP fixtures both before and after the upgrade; inspect HTTP status, `SOAPAction`, and external gateway WSDL URLs.

## 9. Controlled Upgrade Procedure

### Scenario A: Boot 2.7 -> 3.x

1. Lock down and archive baseline WSDL/XSD, SOAP requests/responses, and fault messages.
2. Upgrade Boot along with its BOM, Java, and required plugins; continue using `spring-boot-starter-web-services`.
3. Migrate `javax.xml.bind` to `jakarta.xml.bind`, regenerate JAXB classes with a matching XJC, and verify interceptors and XML/WS-Security libraries.
4. Keep the Boot test import `org.springframework.boot.test.autoconfigure.webservices.*` and rerun server/client slice tests.
5. Test full context, HTTP SOAP, and partner contracts; diff the WSDL post-upgrade.

### Scenario B: Boot 3.x -> 4.x

1. Prefer bringing the project to the latest appropriate 3.x patch release before the major jump and resolve deprecated APIs.
2. Rename `spring-boot-starter-web-services` to **`spring-boot-starter-webservices`**; add **`spring-boot-starter-webservices-test`** in test scope.
3. Update test annotation imports from `org.springframework.boot.test.autoconfigure.webservices...` to **`org.springframework.boot.webservices.test.autoconfigure...`**. Audit other Spring Boot auto-configuration imports since Boot 4 modularized and reorganized packages.
4. Run server/client slice tests; if test beans are missing, check the dedicated starter and bean scan scope rather than enabling all auto-configuration blindly to mask errors.
5. Verify `spring.webservices.path`, WSDL/XSD, `WebServiceTemplateBuilder`, TLS/certificates, SOAP Faults, and before/after XML fixtures.
6. Once the new build is stable, clean up remaining classic compatibility starters and lock in the CI test matrix.

During transition, a project may still run with the legacy Boot 4 SOAP starter name since it remains compatible, but switch to the new name to drop reliance on deprecated artifacts. **Do not change XML schemas/namespaces just because starter names changed**; contract changes require their own versioning workflow.

## 10. Quick Diagnosis When Tests or Services Break

| Symptom | Likely First Cause to Check | Concrete Action |
|---|---|---|
| Maven cannot find `spring-boot-starter-webservices` in Boot 3 | Used the Boot 4 artifact name | On Boot 3 revert to `spring-boot-starter-web-services` |
| `WebServiceServerTest` not found after upgrading to Boot 4 | Still importing Boot 3 package or missing the new test starter | Switch to package `org.springframework.boot.webservices.test.autoconfigure.server` and add `spring-boot-starter-webservices-test` |
| Test fails to inject `MockWebServiceClient` or `MockWebServiceServer` | Wrong slice type, missing test dependency, or full context without enabling the mock | Pick the matching annotation and inspect the dependency tree |
| `NoSuchBeanDefinitionException: WebServiceTemplate` | Assumed Boot always creates a default template bean | Inject `WebServiceTemplateBuilder` and build the template or declare a bean |
| `ClassNotFoundException` for `javax.xml.bind.*` | JAXB codegen/dependencies not yet migrated to Jakarta | Regenerate classes and align JAXB API/runtime for the new line |
| HTTP 404 when calling SOAP or fetching WSDL | Wrong path, servlet registration, WSDL bean, or context path | Check `spring.webservices.path`, `@Endpoint` mappings, external proxy URLs, and WSDL bean name |
| HTTP 200 returned, yet partner reports contract mismatch | `QName`, namespace, `SOAPAction`, XML order, or WSDL differs from baseline | Compare actual XML, validate against XSD, and run compatibility tests |
| Mocks pass, production fails authentication | Mocks bypassed real TLS/WS-Security | Add integration tests with test certs, signed messages, and real gateway config |
| `NoSuchMethodError` / cryptic auto-config error | Mixed Spring Boot/Spring-WS JARs across lines or manual BOM overrides | Print dependency tree, align BOM/starters, and remove unnecessary overrides |

## 11. Practical Exercise and Completion Criteria

**Context:** an enterprise operates an `OrderLookup` SOAP service exposing `orders.wsdl` under namespace `urn:example:orders:v1`. The system runs on Boot 3.x; the team wants to upgrade to Boot 4.x without requiring existing ERP clients to release a new version.

**Tasks:**

1. Switch Maven runtime and test starters to Boot 4, updating `@WebServiceServerTest`/`@WebServiceClientTest` imports.
2. Preserve `@PayloadRoot`, XML namespaces, and delivered WSDL/XSD; confirm endpoints still receive legacy requests under the existing servlet path.
3. Add a server slice test using `MockWebServiceClient` for both a successful request and a rejected request returning a SOAP Fault.
4. Add a client slice test using `MockWebServiceServer` verifying `QName`/`SOAPAction` and SOAP Fault handling.
5. Run an HTTP integration test, verify the WSDL URL and a simulated partner using test certificates; record any contract diff.

**Acceptance criteria:** the build is valid under the Boot 4 BOM, both slice tests pass, no Boot 3 test auto-configuration imports remain, requests/responses/faults and published WSDL remain compatible with baseline fixtures, and TLS/WS-Security is verified at the integration level. If the system intentionally alters the contract, that constitutes a new API version requiring its own compatibility plan.

## 12. Version-Specific Reference Documentation

- [Spring Boot 3.5 — Web Services](https://docs.spring.io/spring-boot/3.5/reference/io/webservices.html): auto-configuration, WSDL/XSD, `WebServiceTemplateBuilder`.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): Spring-WS test slices under package `org.springframework.boot.test.autoconfigure.webservices`.
- [Spring Boot 4.0 — Build Systems](https://docs.spring.io/spring-boot/4.0/reference/using/build-systems.html): `spring-boot-starter-webservices` and `spring-boot-starter-webservices-test` names, legacy starter deprecated.
- [Spring Boot 4.x — Web Services](https://docs.spring.io/spring-boot/reference/io/webservices.html): next-generation infrastructure configuration and SOAP client.
- [Spring Boot 4.x — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): test annotation packages after modularization.
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): renamed starters, test modules, and migration strategy.
- [Spring Boot 2.7 — Reference](https://docs.spring.io/spring-boot/docs/2.7.x/reference/html/): reference for systems still running Spring Boot 2.7.

When consulting documentation, **pin links to your project's Boot version line** instead of copying imports and starters from the `reference` URL that always points to the latest release. This rule is especially important for Spring-WS tests because annotation names stayed nearly identical while packages and artifacts changed substantially in Boot 4.

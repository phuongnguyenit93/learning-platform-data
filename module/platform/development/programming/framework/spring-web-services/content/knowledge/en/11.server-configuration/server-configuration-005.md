# WsConfigurationSupport and When Deep Configuration Control Is Needed

> **Chapter:** Server Configuration  
> **Module:** SPRING_WEB_SERVICES – contract-first SOAP development with Spring Web Services (Spring-WS), XSD/WSDL, JAXB, endpoints, and SOAP clients; managing SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise integration.

## 1. Learning objectives

`WsConfigurationSupport` sits at the **SOAP server processing configuration layer** in Spring-WS. Learning about this class does not mean every project should subclass it. Most applications should start with `@EnableWs` and `WsConfigurer`; bring core configuration mechanisms under direct control only when you truly need to alter default infrastructure components.

After this lesson, you will be able to:

1. Explain the roles of `MessageDispatcherServlet`, `MessageDispatcher`, endpoint mappings, endpoint adapters, interceptors, and exception resolvers on the SOAP request path.
2. Distinguish the responsibilities of `@EnableWs`, `WsConfigurer`, `WsConfigurationSupport`, and `DelegatingWsConfiguration`.
3. Know when adding interceptors/argument resolvers is sufficient versus when extending or replacing infrastructure configuration is required.
4. Avoid duplicate bean registrations, QName-mismatched endpoint mappings, lost default handlers, or accidental changes to published WSDLs.
5. Build a verification checklist covering XSD/WSDL, SOAP Faults, WS-Security, certificates, and client compatibility after a server configuration change.

### An important guiding principle

**Deep configuration carries operational cost.** Every time core components change, the application must re-verify dispatch, XML binding, error handling, and security policies. Low-level customization is worthwhile only when requirements cannot be met through standard configuration APIs or dedicated beans.

## 2. Map of the SOAP server layers

To understand `WsConfigurationSupport`, you need to see where it fits in the flow:

~~~mermaid
flowchart TD
  Client["SOAP client (CXF/JAX-WS, Spring-WS, .NET...)"]
  HTTP["HTTP server / servlet container"]
  Servlet["MessageDispatcherServlet"]
  Dispatcher["MessageDispatcher"]
  Mapping["EndpointMapping: select handler"]
  Chain["EndpointInterceptor chain"]
  Adapter["EndpointAdapter: invoke method"]
  Endpoint["&#64;Endpoint"]
  Service["Business service"]
  Client -->|SOAP Envelope HTTP POST| HTTP
  HTTP --> Servlet --> Dispatcher
  Dispatcher --> Mapping
  Mapping --> Chain
  Chain --> Adapter --> Endpoint --> Service
  Service --> Endpoint
  Endpoint --> Adapter
  Adapter --> Chain
  Chain --> Dispatcher
  Dispatcher --> Servlet
  Servlet -->|SOAP response/Fault| Client
~~~

This diagram is a conceptual responsibility model. Spring-WS provides hooks for requests, responses, and faults at different stages; exceptions can be routed to `EndpointExceptionResolver` instances. Hook order and specific behavior must be checked against your actual version and configuration.

| Component | Responsible for | Not a substitute for |
|---|---|---|
| `MessageDispatcherServlet` | Receiving HTTP requests and integrating Spring-WS into the servlet layer | Rules mapping QNames to methods |
| `MessageDispatcher` | Coordinating SOAP message processing | XSD contracts or business services |
| `EndpointMapping` | Locating the endpoint/method for a request, e.g., by payload root | XML schema validation |
| `EndpointAdapter` | Invoking the endpoint and converting parameters/results per supported adapters | HTTP URL routing |
| `EndpointInterceptor` | Cross-cutting SOAP processing: validation, auditing, security, correlation | Full WS-SecurityPolicy or business authorization |
| `EndpointExceptionResolver` | Translating certain endpoint exceptions into error handling / SOAP Faults | Handling transport errors occurring before the dispatcher |
| `XsdSchema`, WSDL definition | Data structure contract and published service contract | Runtime dispatch configuration |
| `Jaxb2Marshaller` | XML ↔ Java via JAXB | Automatically ensuring all XML passes XSD validation |

**Core boundary:** endpoints are routed by payload QName or another mapping mechanism; the XSD/WSDL contract defines the XML clients are permitted to send. It is possible to configure the dispatcher properly yet publish the wrong WSDL, or publish the right WSDL yet misconfigure endpoint mappings.

## 3. Four mechanisms commonly seen in Spring-WS configuration

### 3.1. `@EnableWs`: enabling annotation-based endpoint configuration

In standard Java configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;

@Configuration
@EnableWs
public class SoapServerConfig {
    // XSD/WSDL, interceptor, and servlet beans as needed.
}
~~~

`@EnableWs` brings the infrastructure configuration for annotation-driven endpoints into the Spring context. Within Spring-WS, configuration runs through `DelegatingWsConfiguration` backed by `WsConfigurationSupport`, gathering `WsConfigurer` beans from the application.

By itself, `@EnableWs` **does not create** business-compliant XSDs, partner-ready WSDLs, or guarantee HTTP servlet mappings are registered correctly for your environment. Those parts must be declared or supplied by compatible auto-configuration.

### 3.2. `WsConfigurer`: adding capabilities while keeping defaults

`WsConfigurer` is the extension point intended for applications. Its key callbacks include:

- `addInterceptors(List<EndpointInterceptor>)` to register server interceptors.
- `addArgumentResolvers(List<MethodArgumentResolver>)` to add endpoint method parameter converters.
- `addReturnValueHandlers(List<MethodReturnValueHandler>)` to add return-value handlers.

These callbacks are invoked by annotation-driven configuration. For needs such as XSD payload validation or logging, most applications only need `WsConfigurer`; there is no need to replace the core configuration directly.

Example:

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapConfig implements WsConfigurer {

    private final EndpointInterceptor auditingInterceptor;

    public SoapConfig(EndpointInterceptor auditingInterceptor) {
        this.auditingInterceptor = auditingInterceptor;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(auditingInterceptor);
    }
}
~~~

Here `auditingInterceptor` is a bean **already provided by the developer**. The snippet shows where to register it; it is not a complete application. When using multiple `WsConfigurer` beans, verify the effective interceptor order across requests/responses/faults; do not rely on orderings not guaranteed by contract.

### 3.3. `WsConfigurationSupport`: the low-level base class

`org.springframework.ws.config.annotation.WsConfigurationSupport` is the configuration class that supplies the foundational beans for annotation-based endpoints and exposes `protected` extension hooks. An application **can** create a `@Configuration` class extending it directly if deep control over default beans/hooks is required.

Remember: `WsConfigurationSupport` is **configuration infrastructure**, not an endpoint annotation and not a SOAP servlet. Choosing direct inheritance means taking responsibility for ensuring foundational components are created properly.

### 3.4. `DelegatingWsConfiguration`: bridge to multiple WsConfigurers

`DelegatingWsConfiguration` extends `WsConfigurationSupport` and coordinates all registered `WsConfigurer` beans. This is why you can split interceptor and adapter configurations into separate config classes while placing `@EnableWs` in one place.

Visualizing the relationship:

~~~mermaid
flowchart TB
  Enable["@EnableWs"]
  Delegate["DelegatingWsConfiguration"]
  Core["WsConfigurationSupport"]
  A["WsConfigurer: audit"]
  B["WsConfigurer: schema validation"]
  C["WsConfigurer: custom XML resolver"]
  Enable --> Delegate
  Delegate --> Core
  A --> Delegate
  B --> Delegate
  C --> Delegate
~~~

A common design mistake is **using both `@EnableWs` and a standalone `@Configuration extends WsConfigurationSupport` in the same application context**. The two configurations can register duplicate infrastructure beans (depending on bean names, auto-configuration conditions, and bean-overriding policy). Pick a single owner for annotation-driven configuration and inspect the actual bean registry when changing it.

## 4. Foundational beans managed by WsConfigurationSupport

Spring-WS versions providing annotation-driven configuration typically use the following components:

| Bean / capability | Purpose | Symptom when misconfigured |
|---|---|---|
| `PayloadRootAnnotationMethodEndpointMapping` | Matches `@PayloadRoot(namespace, localPart)` against the first SOAP Body payload QName | Client sends schema-valid XML yet gets endpoint-not-found |
| `SoapActionAnnotationMethodEndpointMapping` | Matches endpoint methods based on `@SoapAction` / binding SOAPAction | Unexpected SOAPAction; request hits wrong handler |
| `AnnotationActionEndpointMapping` | Maps WS-Addressing actions when used | Clients using WS-Addressing are not routed |
| `DefaultMethodEndpointAdapter` | Invokes annotation-based methods; coordinates argument resolvers and return handlers | `@RequestPayload`/`@ResponsePayload` are not processed |
| `EndpointInterceptor` chain | Validates requests and handles responses/faults cross-cuttingly | Validation/logging/security does not execute at the right stage |
| `EndpointExceptionResolver` | Maps exceptions to faults as configured | Business errors return as uncontrolled internal errors |

Exact bean names and sets can vary across Spring-WS version lines; in real projects, verify against the Javadoc of the **exact version in use** and the live Spring context at runtime. Do not copy internal bean names from a guide and assume they remain immutable across upgrades.

### Commonly misunderstood issue: endpoint mapping ordering

Spring-WS supports multiple request mapping strategies; which one selects the endpoint depends on active mappings, their order, and the actual SOAP data. **Do not infer precedence merely from the names `@PayloadRoot` or `@SoapAction`.**

Suppose one method is annotated to match payload root and another matches SOAPAction, and a request carries both. If endpoint mapping configuration changes, endpoint selection can change. Avoid ambiguous contracts, establish one primary dispatch mechanism, and write regression tests for overlapping cases.

In SOAP 1.1, `SOAPAction` is an HTTP header that may be defined by the binding; in SOAP 1.2, action representation involves media type/profile rules. `@PayloadRoot` is based on **XML QName**, not HTTP URLs or Java method names.

## 5. Default configuration style: @EnableWs + WsConfigurer

For a contract-first service, a **practical, maintainable** configuration uses `@EnableWs` and registers only the needed interceptors. Suppose `orders.xsd` is on the classpath, defining global elements `GetOrderRequest` and `GetOrderResponse` in namespace `urn:example:orders:v1`.

~~~java
package com.example.orders.config;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class OrdersWsConfig implements WsConfigurer {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("orders.xsd"));
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();

        validator.setXsdSchema(ordersSchema());
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
~~~

This configuration is **a standalone illustrative example**; it requires a project with compatible Spring-WS and an existing `orders.xsd`. With default `@Configuration` bean-method proxying, calling `ordersSchema()` inside the same class returns the Spring-managed bean. If using `proxyBeanMethods=false`, organize dependency injection differently to avoid creating unintended schema instances.

What this configuration does and does not do:

- **Does:** enables annotation-driven Spring-WS; registers an interceptor to validate requests/responses against the schema.
- **Does not yet include:** HTTP servlet mapping, WSDL bean, sample XSD, JAXB models, or business endpoints.
- **Does not automatically provide:** WS-Security, certificate validation, XML size limits, business authorization, or retry/idempotency.

To maintain clean control, keep server configuration at the `WsConfigurer` level first. When you need to replace a specific bean, check whether defining a dedicated bean or using an official extension point is enough without overriding the entire core mechanism.

## 6. When must you reach for WsConfigurationSupport directly?

Some requirements call for deeper access to the default annotation mapping/adapter machinery, for example:

1. **Changing how endpoints are selected:** multiple actions/QNames need explicit precedence logic, or a specialized legacy dispatch mechanism must be integrated.
2. **Customizing foundational mapping/adapter beans:** needing control over ordering, applied interceptors, or bean lifecycles not exposed by `WsConfigurer`.
3. **Registering custom argument resolvers / return handlers and managing the exact list:** custom XML envelope/header semantics that standard binding cannot handle.
4. **Separating multiple SOAP infrastructure contexts:** one application where groups of contracts/endpoints have genuinely independent config requirements, requiring control over context/bean creation.
5. **Intervening in foundational bean initialization for legacy compatibility:** preserving specific partner-facing behavior after a runtime upgrade.

These are **judgment-call scenarios**; not every case forces subclassing `WsConfigurationSupport`. Often a smaller change—adding an `EndpointInterceptor`, a custom `EndpointMapping`, or a custom `MethodArgumentResolver` via `WsConfigurer`—suffices.

### 6.1. Direct inheritance configuration

Example taking control of the base class's protected extension points. This configuration **replaces the `@EnableWs` approach in section 5**; both must not be enabled independently in the same context.

~~~java
package com.example.orders.config;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.WsConfigurationSupport;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class ExplicitWsInfrastructure extends WsConfigurationSupport {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("orders.xsd"));
    }

    @Override
    protected void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();

        validator.setXsdSchema(ordersSchema());
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
~~~

This example primarily **illustrates control**. If you are only adding a validation interceptor, the code in section 5 is usually sufficient and clearer. Subclassing `WsConfigurationSupport` makes sense when you actually need to customize the underlying configuration further while **accepting responsibility** for the beans/hooks the framework otherwise sets up for you.

**Do not put `@EnableWs` on a configuration directly extending `WsConfigurationSupport` in the same context** if it introduces `DelegatingWsConfiguration` and duplicates infrastructure beans. When using Spring Boot auto-configuration, carefully inspect which beans are already auto-registered. Bean overriding behavior, servlet registration, and default paths depend on configuration versions.

### 6.2. Reading protected hooks for their intended purpose

In Spring-WS versions supporting this model, key hooks include:

~~~java
// Illustrative signatures in the extended configuration class:
protected void addInterceptors(
        List<EndpointInterceptor> interceptors);

protected void addArgumentResolvers(
        List<MethodArgumentResolver> argumentResolvers);

protected void addReturnValueHandlers(
        List<MethodReturnValueHandler> returnValueHandlers);
~~~

The argument resolver / return value handler interfaces belong to Spring-WS's endpoint method adapter mechanism; exact imports and certain APIs can differ across versions. In real projects, verify signatures against `WsConfigurationSupport` and `DefaultMethodEndpointAdapter` **for your exact dependency version** before adding `@Override`.

These hooks are meant for **adding** elements to existing machinery, not an invitation to wipe out all default resolvers/handlers. When customizing at a lower level by instantiating `DefaultMethodEndpointAdapter` yourself, take special care to preserve support for `@RequestPayload`, `@ResponsePayload`, DOM/`Source`, JAXB, and all method signatures used by the app.

### 6.3. Context and duplicate-bean considerations

When developing a project involving Spring Boot auto-configuration, `@EnableWs`, and a custom `WsConfigurationSupport` subclass, check:

- **How many** beans exist of type `PayloadRootAnnotationMethodEndpointMapping`, `DefaultMethodEndpointAdapter`, and `MessageDispatcherServlet`?
- Are they in the **same** or **different** application contexts?
- Are there duplicate bean names? If so, is Spring failing startup or silently overriding?
- Is the interceptor attached to the mapping **actually serving requests** or to an unused bean?
- After splitting contexts, are `@Endpoint` beans still picked up by component scanning?

Duplicate configurations can cause startup failures (bean definition conflicts) or—harder to detect—the servlet/mapping ignoring the bean you intended to configure. Therefore, **inspecting the live Spring context** matters more than assuming behavior from an annotation in source code.

## 7. HTTP servlet configuration and WSDL publication are separate concerns

A common mistake when studying `WsConfigurationSupport` is thinking that subclassing it publishes WSDLs and opens SOAP URLs automatically. In practice, you must explicitly define servlet configuration, contracts, and WSDL beans.

Illustrative explicit servlet mapping for a Spring Boot application intentionally managing `MessageDispatcherServlet` itself:

~~~java
package com.example.orders.config;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapServletConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            soapServletRegistration(ApplicationContext context) {
        MessageDispatcherServlet servlet =
                new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
~~~

**If Spring Boot already auto-registers a servlet** for your starter/version, do not register a second servlet without controlling the mappings. The snippet above is an explicit configuration option, not something every project must copy.

A WSDL 1.1 can be generated from an XSD via a bean:

~~~java
@Bean(name = "orders")
public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
    DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
    wsdl.setPortTypeName("OrdersPort");
    wsdl.setTargetNamespace("urn:example:orders:v1");
    wsdl.setLocationUri("/ws");
    wsdl.setSchema(ordersSchema);
    return wsdl;
}
~~~

With the `/ws/*` servlet mapping and bean name `orders`, the published URL is typically `/ws/orders.wsdl`. Import `org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition` and ensure `ordersSchema` is defined. A WSDL generated from elements suffixed with `Request` and `Response` can produce corresponding operations; inspect the **actual WSDL** to confirm messages, bindings, and operations match the contract.

If an enterprise contract has a **fixed standard WSDL** approved by partners, prioritize controlling the published WSDL content and all XSD imports/includes. Dynamically generated WSDLs can shift due to schema/config or generator changes, creating compatibility risks.

### 7.1. Boundaries of URL, QName, and SOAPAction

A SOAP 1.1 example with `GetOrderRequest`:

~~~http
POST /ws HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
~~~

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

This is an **illustrative sample**; the `SOAPAction` value must follow the actual WSDL binding rather than being copied arbitrarily. The message passes through three distinct mechanisms:

1. HTTP path `/ws` selects the servlet.
2. `SOAPAction` or WS-Addressing Action (if configured) can participate in mapping.
3. `@PayloadRoot(namespace="urn:example:orders:v1", localPart="GetOrderRequest")` matches the global element in the SOAP Body.

Changing the HTTP URL does not change the QName. Changing the payload QName does not change the WSDL URL. When investigating failures, pinpoint which exact layer is rejecting the request.

## 8. EndpointMapping and EndpointAdapter: customizing at the right boundary

### 8.1. When multiple routing mechanisms exist

A legacy system may route by `SOAPAction`, while a new service uses payload QName. Before modifying mappings:

1. Identify the exact QNames, SOAPActions, and WS-Addressing Actions present in each partner's requests.
2. Choose one primary dispatch mechanism based on the contract; avoid letting multiple mappings match the same request without clear precedence rules.
3. If reordering or adding a custom `EndpointMapping`, test both **matching** and **non-matching** requests, including cases where two mappings could both match.
4. Prove the new mapping does not route requests to endpoints outside the scope of security interceptors.
5. Diff the published WSDL before and after the change, since adjusting dispatch should not silently alter the contract.

When intervening deeply by overriding bean-creation methods of `WsConfigurationSupport`, read the **Javadoc/source of the running version** and preserve interceptors, ordering, bean names, and lifecycles. Hacking mappings just to "make a request pass" without diagnosing why `SOAPAction`/QName mismatched easily causes regressions for existing clients.

### 8.2. Custom argument resolver

`WsConfigurer#addArgumentResolvers` or the corresponding protected hook lets you add a `MethodArgumentResolver`, e.g., converting a SOAP header correlation ID into a dedicated Java parameter. A well-written resolver should:

- Have `supportsParameter` accept only the exact annotation/type it genuinely understands.
- Have `resolveArgument` check the exact namespace/header, length, and syntax; never treat a correlation ID as proof of identity.
- Avoid preempting default JAXB, DOM, and `Source` resolvers.
- Be tested on methods having both a standard `@RequestPayload` parameter and the custom parameter.

Illustrative configuration snippet inside a class implementing `WsConfigurer`:

~~~java
@Override
public void addArgumentResolvers(
        List<MethodArgumentResolver> resolvers) {
    resolvers.add(new CorrelationHeaderResolver());
}
~~~

`CorrelationHeaderResolver` is an application class you must implement yourself; `MethodArgumentResolver` belongs to Spring-WS's endpoint adapter API. Use imports matching your dependency version. Include this only after implementing a resolver covering all expected request and error branches.

### 8.3. Custom return-value handler

`addReturnValueHandlers` is used when a special return type cannot be handled by default handlers. Ensure a custom handler:

- Processes only its supported return type without accidentally intercepting normal `@ResponsePayload` methods.
- Produces an **XML payload** with the QName and structure defined by the XSD, without generating nested double Envelopes.
- Preserves nil/optional rules and serialization error handling.
- Does not bypass response validation, SOAP Faults, or WS-Security.
- Is tested with an independent client, not just Java unit tests.

For ordinary JAXB/DOM/`Source` types, default endpoint adapters are sufficient. **Replacing the entire `DefaultMethodEndpointAdapter` is a major change** requiring verification of every endpoint method signature in use.

| Requirement | Intervention to try first | Risk of broad customization |
|---|---|---|
| XSD validation | `addInterceptors` | Validation does not run on the active mapping |
| Access SOAP header via custom type | `addArgumentResolvers` | Resolver hijacks unintended parameters |
| Return custom payload type | `addReturnValueHandlers` | Marshals with wrong XML QName |
| Control SOAPAction/QName precedence | Tested dedicated mapping/config | Wrong endpoint selected, security bypassed |
| Replace entire method invocation mechanism | Evaluated `WsConfigurationSupport` / custom adapter | Loss of default JAXB/DOM/Source handlers |

## 9. Interceptors, faults, and processing order

### 9.1. Interceptors are not the sole coordinator

`EndpointInterceptor` provides request, response, and fault hooks at the endpoint mapping layer. Typical responsibilities include:

- `PayloadValidatingInterceptor` verifies XML structure against XSD.
- Auditing/tracing interceptors record correlation IDs, latency, and error codes while redacting sensitive data.
- WSS4J interceptors process WS-Security tokens, timestamps, and signatures/encryption per policy.
- Checking contract headers/versions or SOAP-boundary business preconditions.

Interceptor ordering can affect when signature verification, XML validation, and logging run; response/fault hooks may run in a different order or path than requests. **Test actual ordering**, especially when multiple `WsConfigurer` beans are registered.

HTTP or XML parsing layers can reject a request **before** endpoint mapping resolves a handler, so you cannot assume every error passes through the same interceptor.

### 9.2. Translating exceptions into SOAP Faults

`EndpointExceptionResolver` helps handle endpoint errors; `SoapFaultMappingExceptionResolver` can map matching exceptions to SOAP Faults. Cases to distinguish:

| Failure | Layer typically detecting it |
|---|---|
| Malformed XML, wrong SOAP version | Message factory / parser |
| No endpoint matching payload/action | Endpoint mapping / dispatcher |
| Request violates XSD | Schema validation interceptor |
| JAXB fails to unmarshal | Method adapter / binding |
| Insufficient permissions | Security or business service |
| Business error with modeled fault | Business service + fault resolver |
| Response marshalling error | Adapter / serializer |

Do not return Java stack traces, certificate details, internal paths, or sensitive body content in fault details. SOAP Fault code/reason/detail must conform to the SOAP version, WSDL, and partner profile; **HTTP 500 alone does not prove a valid fault**. When changing mappers/adapters, re-test both modeled faults and undeclared exceptions.

### 9.3. Validation and authorization are different

SOAP XML can satisfy the schema while the sender is unauthorized to query the data. XSD does not authenticate identity, certificates do not automatically grant business permissions, and successful JAXB unmarshalling does not prove facets were validated when no validator is configured.

~~~mermaid
flowchart TB
  A["HTTP/SOAP request"] --> B["Transport + XML parser limits"]
  B --> C["Authentication and WS-Security policy"]
  C --> D["XSD validation"]
  D --> E["XML/JAXB binding"]
  E --> F["Business authorization and validation"]
  F --> G["Business operation"]
  G --> H["Response marshal + validation"]
  H --> I["Signature/encryption per policy"]
  I --> J["SOAP response/Fault"]
~~~

This is a responsibility model rather than a claim about every implementation's internal ordering. The critical principle is that untrusted data is checked before being used.

## 10. WS-Security, XML security, and certificates

Extending `WsConfigurationSupport` does not establish end-to-end security on its own. Separate layers must be configured:

| Protection layer | What to verify |
|---|---|
| HTTP/TLS | HTTPS, hostname/certificate validation, proxy termination, mutual TLS if required |
| XML parser | XXE/DTD/external entities, XML size and depth limits, schema resolution |
| WS-Security | Timestamps, tokens, signatures, encryption, which parts of Body/Header are protected |
| Keystore/truststore | Private keys, certificate chains, rotation, expiration, and access permissions |
| SOAP authorization | Principal has permission to call the operation and access specific resources |
| Logging | Do not log tokens, attachments, account numbers, or sensitive plaintext |

Spring-WS integrates with WSS4J to handle many WS-Security requirements. Still, partner `WS-SecurityPolicy` profiles must be verified against your actual runtime and modules. **TLS protects the transport link; WS-Security can protect messages across intermediaries.** A service returning SOAP 200 over HTTPS does not mean signatures match the required profile.

When adding custom mappings/adapters, verify that all dispatch routes still execute security interceptors. Never position a custom interceptor such that unverified requests are treated as authenticated. Avoid feeding untrusted XML/binary payloads to parsers without resource limits; Base64, MTOM, and XML signatures can amplify CPU/memory usage.

## 11. Multiple SOAP services in one application

Suppose an application has two contracts: `{urn:example:orders:v1}GetOrderRequest` and `{urn:example:invoices:v1}GetInvoiceRequest`. A single `MessageDispatcherServlet` can serve both and route by QName. However, **two HTTP URLs do not automatically mean two independent endpoint sets** if the servlets point to one application context sharing endpoint mappings.

| Approach | Suitable when | Must verify |
|---|---|---|
| One shared servlet and infrastructure | Services share operational policies, differing only in namespace and business logic | QName mapping, interceptors, and schema validation distinguish each contract properly |
| Multiple separate servlets/contexts | Truly distinct security policies, lifecycles, or HTTP limits are needed | Bean registry, component scan, WSDL URLs, security isolation, routing |
| One service with multiple contract versions | Legacy clients must be supported during migration | Namespaces, payload roots, XSD/WSDL versions, and regression suite |

If multiple services share one `PayloadValidatingInterceptor` whose schema declares only one namespace, valid requests for other services may be rejected. Scope validation properly per endpoint/contract rather than enabling a single global validator blindly.

When security differs by partner, test that partner A's request sent to partner B's path **is properly rejected**. Separating URLs only in the gateway while allowing the dispatcher to accept every QName on every URL can open unintended access paths.

## 12. Testing deep configuration after every change

Checks needed in order:

1. **Bean registry:** the application has only the designed mapping/adapter infrastructure, without duplicate beans generated by both `@EnableWs` and a subclass running together.
2. **Servlet and WSDL:** HTTP POST hits the right SOAP URL; GET WSDL publishes the right global elements, bindings, endpoint address, XSD imports, and scheme behind proxies.
3. **Positive mapping:** every QName/SOAPAction/WS-Addressing Action resolves deterministically to one handler.
4. **Negative mapping:** wrong namespaces or actions do not accidentally invoke another endpoint.
5. **XML binding:** `@RequestPayload`, `@ResponsePayload`, JAXB, and custom resolvers still handle both new and legacy requests.
6. **Schema validation:** missing fields, wrong `xs:sequence` order, or invalid patterns fail appropriately before business logic.
7. **SOAP Faults:** business, parser, and unmarshaller errors follow the profile without leaking stack traces.
8. **Security:** valid signatures succeed; missing signatures, invalid certificates, and expired timestamps are rejected.
9. **Independent clients:** JAX-WS/CXF or .NET clients generated from the official WSDL remain compatible.

### 12.1. MockWebServiceClient tests mapping at the application level

Once you have a real `@Endpoint`, `MockWebServiceClient` (`spring-ws-test` dependency) can test payload dispatching without opening an HTTP port:

~~~java
@SpringBootTest
class OrdersEndpointTest {
    @Autowired
    ApplicationContext context;

    @Test
    void acceptsGetOrderRequest() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        Source request = new StringSource("""
            <o:GetOrderRequest xmlns:o="urn:example:orders:v1">
              <o:orderId>ORD-1001</o:orderId>
            </o:GetOrderRequest>
            """);

        Source expected = new StringSource("""
            <o:GetOrderResponse xmlns:o="urn:example:orders:v1">
              <o:status>PROCESSING</o:status>
            </o:GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
~~~

This is a **test pattern**; add JUnit/Spring imports, `withPayload` from `RequestCreators`, `payload` from `ResponseMatchers`, and an endpoint returning a schema-compliant response. By itself, `MockWebServiceClient` does not test servlet mappings, HTTP headers, proxies, or TLS. Add integration tests POSTing SOAP over real HTTP and partner interoperability tests.

### 12.2. A SOAP POST checking the servlet

~~~bash
curl -i -sS \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1/GetOrder"' \
  --data-binary @request.xml \
  http://localhost:8080/ws
~~~

The `SOAPAction` value and port here are illustrative and must match your actual WSDL and environment. `request.xml` must be a SOAP 1.1 Envelope containing `GetOrderRequest` in namespace `urn:example:orders:v1`. Inspect both the HTTP status **and the SOAP Envelope**, not just one of them.

## 13. Diagnosing common errors

| Symptom | Possible cause | Check first |
|---|---|---|
| Context fails to start due to duplicate beans | Two controlling SOAP configs active simultaneously | `@EnableWs`, `WsConfigurationSupport` subclass, auto-configuration |
| GET WSDL returns 404 | Wrong servlet mapping or WSDL bean name | `/ws/*`, `orders` bean, `/ws/orders.wsdl` |
| POST returns 404 | Wrong servlet URL or context path | URL before debugging XML |
| WSDL contains internal address | `locationUri` / reverse proxy misconfigured | `soap:address` as seen from external clients |
| SOAP Fault endpoint not found | Wrong QName/Action, or endpoint not scanned | `@PayloadRoot` and actual XML Body |
| Different endpoint invoked | Multiple mappings match, custom ordering | Test comparing QName + SOAPAction |
| JAXB endpoints start failing | Custom resolver/adapter dropped default handlers | `DefaultMethodEndpointAdapter` and resolvers |
| Validation rejects another service's requests | Validator uses wrong XSD/namespace | Interceptor scope and right schema |
| SOAP Fault format changed | Exception resolver order or different error path | Inspect fault XML, HTTP status, internal logs |
| Security skipped on new mapping | Interceptor not attached properly | Test unsigned request and expired timestamp |
| Regression after library upgrade | API or default bean changes | Compare Spring contexts and run full SOAP regression |

## 14. Architecture selection by requirement

| Need | Preferred approach |
|---|---|
| Add XSD validation, correlation/audit interceptors | `@EnableWs` + `WsConfigurer` |
| Add specialized parameter/return-value types | `WsConfigurer` with narrowly scoped resolver/handler |
| Need to alter foundational mapping/adapter beans | Consider `WsConfigurationSupport` directly with full regression tests |
| Need to change WSDL URL, host, or proxy handling | Check servlet, WSDL definition, forwarded-header policy |
| Multiple incompatible security policies | Design isolated context/servlet/security scopes |
| Change XSD/WSDL already used by partners | Manage contract versioning and client migration; do not treat as a mere config change |
| Upgrade Spring/Jakarta line | Align Spring Framework/Boot/Spring-WS, JAXB, and corresponding APIs |

A `WsConfigurationSupport` subclass can be the right solution when an application has runtime requirements genuinely differing from defaults. Still, when you only need to add an interceptor, a simple `WsConfigurer` class is easier to review and reduces the risk of breaking existing infrastructure.

## 15. Exercises and checklist

**Exercise 1.** A project has `@EnableWs` on class A and `@Configuration extends WsConfigurationSupport` on class B in the same context. Startup reports a bean definition conflict. What is the cause?  
*Hint:* Both mechanisms can create the same infrastructure beans. Choose one owning configuration and verify the bean registry.

**Exercise 2.** A client POSTs to the right URL yet sends `GetOrderRequest` in namespace `urn:example:orders:v2` instead of `v1`. Why is no endpoint found?  
*Answer:* `@PayloadRoot` compares QName (namespace URI + localPart), not the HTTP URL.

**Exercise 3.** A custom `MethodArgumentResolver` returns `true` for nearly every object type, breaking previously working JAXB endpoint methods. How do you fix it?  
*Hint:* Restrict `supportsParameter` to the exact annotation/type and test existing methods.

**Exercise 4.** A new mapping accepts requests even when the SOAP Body lacks the required signature. What must you check?  
*Hint:* Whether the security interceptor is applied on the active mapping/context, its order, and signature/timestamp verification policies.

Pre-handover checklist:

- [ ] Clearly distinguish `@EnableWs`, `DelegatingWsConfiguration`, `WsConfigurer`, and `WsConfigurationSupport`.
- [ ] One SOAP configuration owner per context; no unintended duplicate infrastructure beans.
- [ ] Servlet URL and published WSDL URL are accurate from the client's perspective.
- [ ] XSD/WSDL QNames, SOAP version, actions, and bindings are preserved.
- [ ] Custom mappings, argument resolvers, and return handlers do not break existing endpoints.
- [ ] Validation, Fault, and WS-Security interceptors apply to the right scope.
- [ ] XML parser limits, payload/attachment sizes, and certificates are controlled.
- [ ] Positive, negative, and regression tests via HTTP and independent clients are designed.
- [ ] Any contract-affecting change has a versioning and compatibility plan.

**Key takeaway:** `WsConfigurationSupport` is the entry point for controlling the **core configuration mechanism** of a Spring-WS annotation-driven server. Most needs for adding interceptors/resolvers are handled more cleanly via `@EnableWs` and `WsConfigurer`. When going deeper is unavoidable, verify endpoint dispatch, XSD/WSDL, SOAP Faults, XML/WS-Security, certificates, and deployed client behavior together.

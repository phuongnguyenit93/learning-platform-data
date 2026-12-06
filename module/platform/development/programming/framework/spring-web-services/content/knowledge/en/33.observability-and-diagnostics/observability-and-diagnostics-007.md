# Adapter Errors: Unsupported Method Signatures and Parameter Types

## 1. Recognizing Adapter Errors

A SOAP request may have valid HTTP, a valid Envelope, and a payload with the right QName, yet still fail to invoke the endpoint. A common cause is a method in an `@Endpoint` class whose signature Spring-WS does not know how to populate arguments for or how to handle its return value.

~~~java
@Endpoint
public class ShipmentEndpoint {
    @PayloadRoot(
        namespace = "urn:example:shipment:v1",
        localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public GetShipmentStatusResponse getStatus(
            GetShipmentStatusRequest request,
            String partnerCode) {
        // ...
    }
}
~~~

Java reflection only tells the framework which types the method accepts; it cannot automatically infer the data source for each parameter. The framework needs to know whether `request` comes from the SOAP Body, whether `partnerCode` comes from a SOAP Header or another source, and which resolver converts the message context into the right type.

This lesson belongs to the **Observability and Diagnostics** chapter of **SPRING_WEB_SERVICES**. The module covers contract-first SOAP with XSD/WSDL, JAXB, endpoints, clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing.

After this lesson, you will be able to distinguish `EndpointMapping`/`EndpointAdapter`/resolvers/return handlers, read stack traces, write supported signatures, separate resolver errors from JAXB errors, extend resolvers safely, and test through the Spring-WS context.

## 2. Endpoint Invocation Involves Multiple Steps

~~~mermaid
flowchart TD
    A[HTTP SOAP request] --> B[MessageDispatcherServlet]
    B --> C[EndpointMapping]
    C --> D[EndpointInvocationChain]
    D --> E[EndpointInterceptor]
    E --> F[EndpointAdapter]
    F --> G[MethodEndpoint]
    G --> H[MethodArgumentResolver list]
    H --> I[Invoke method]
    I --> J[MethodReturnValueHandler list]
    J --> K[SOAP response or Fault]
~~~

| Component | Responsibility |
| --- | --- |
| EndpointMapping | Finds an endpoint for the message |
| EndpointAdapter | Invokes the discovered endpoint type |
| DefaultMethodEndpointAdapter | Invokes annotated method endpoints |
| MethodArgumentResolver | Produces a value for each parameter |
| MethodReturnValueHandler | Processes the return value |
| Marshaller/Unmarshaller | Converts between objects and XML |

Mapping happens before the method is invoked. A resolver fails when the framework cannot produce an argument. A JAXB error usually happens after the resolver selected how to read the payload, but XML conversion fails.

## 3. EndpointMapping Is Not EndpointAdapter

`@PayloadRoot` maps a payload root QName to a method:

~~~java
@PayloadRoot(
    namespace = "urn:example:shipment:v1",
    localPart = "GetShipmentStatusRequest")
@ResponsePayload
public GetShipmentStatusResponse getStatus(
        @RequestPayload GetShipmentStatusRequest request) {
    // ...
}
~~~

A wrong namespace/local name prevents Spring-WS from finding the endpoint method: this is a mapping issue. If the QName matches yet the adapter cannot resolve a parameter or return value, this is an invocation/signature issue.

Do not alter `@PayloadRoot` to fix parameter type errors; likewise, do not change JAXB classes when the true root cause is a missing resolver.

## 4. How Does DefaultMethodEndpointAdapter Work?

`DefaultMethodEndpointAdapter` is the default adapter for annotated method endpoints. It uses `MethodArgumentResolver` to produce arguments and `MethodReturnValueHandler` to handle results.

~~~text
MethodEndpoint
  parameter 0 -> resolver supports? -> resolve
  parameter 1 -> resolver supports? -> resolve
  invoke Java method
    return value -> handler supports? -> write response
~~~

If no resolver supports a parameter, the framework cannot supply the argument. If no handler supports the return value, the response cannot be written as expected.

Do not confuse the adapter with `MessageDispatcherServlet`, `PayloadRootAnnotationMethodEndpointMapping`, `Jaxb2Marshaller`, or `WebServiceTemplate`.

## 5. Minimal Endpoint Signature

With contract-first JAXB, the most controllable signature takes one payload request and returns one response object:

~~~java
@Endpoint
public class ShipmentEndpoint {
    private static final String NS = "urn:example:shipment:v1";
    private final ShipmentApplicationService service;

    public ShipmentEndpoint(ShipmentApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS,
        localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public GetShipmentStatusResponse getStatus(
            @RequestPayload GetShipmentStatusRequest request) {
        ShipmentStatusView view =
                service.getStatus(request.getShipmentId());
        return toResponse(view);
    }
}
~~~

The request/response are typically JAXB types generated from XSD or classes with JAXB annotations. Service, view, and mapper are application-defined types. The signature makes serialization source and target clear: the payload binds into the request object, and the returned object is serialized into the response payload.

## 6. Common Parameter Sources

### 6.1. SOAP Body

`@RequestPayload` marks a parameter bound from the payload inside the SOAP Body. The type requires a matching resolver, such as a JAXB object, XML `Source`, or DOM depending on configuration.

~~~java
@ResponsePayload
@PayloadRoot(namespace = "urn:example:shipment:v1",
    localPart = "CreateShipmentRequest")
public CreateShipmentResponse create(
        @RequestPayload CreateShipmentRequest request) {
    // ...
}
~~~

In Java 17, `Source` belongs to `javax.xml.transform.Source`; it is not the entire SOAP Envelope. Verify the resolver list for your Spring-WS/JAXB version.

### 6.2. SOAP Header

Do not add a `String partnerCode` parameter expecting the framework to read a header automatically. When a SOAP header is needed, use `SoapHeader` or a header element via an appropriate resolver:

~~~java
import org.springframework.ws.soap.SoapHeader;

@ResponsePayload
@PayloadRoot(namespace = "urn:example:shipment:v1",
    localPart = "GetShipmentStatusRequest")
public GetShipmentStatusResponse getStatus(
        @RequestPayload GetShipmentStatusRequest request,
        SoapHeader soapHeader) {
    return serviceResponse(request, soapHeader);
}
~~~

Verify exact signatures against your SOAP version and runtime resolvers. Headers are not automatically trustworthy: tenant, partner, role, or user ID must be authenticated/authorized according to security policy.

### 6.3. MessageContext

~~~java
import org.springframework.ws.context.MessageContext;

@PayloadRoot(namespace = "urn:example:shipment:v1",
    localPart = "InspectRequest")
public void inspect(
        @RequestPayload InspectRequest request,
        MessageContext messageContext) {
    // Access request/response messages via API.
}
~~~

`MessageContext` lets the endpoint work directly with the message context. Accept the raw message only when SOAP-specific facilities are truly required; never push transport internals into business services.

### 6.4. XPath

`@XPathParam` binds values from an XPath expression:

~~~java
@PayloadRoot(namespace = "urn:example:shipment:v1",
    localPart = "FindShipmentRequest")
@ResponsePayload
public FindShipmentResponse find(
        @XPathParam("/sh:FindShipmentRequest/sh:shipmentId")
        String shipmentId) {
    return service.find(shipmentId);
}
~~~

Prefixes in XPath must be mapped to the right namespace URI per configuration. XPath prefixes are not automatically picked up from arbitrary prefixes in the XML instance. Check the expression and namespace context before concluding a resolver type error.

## 7. Parameter Types That Commonly Cause Errors

| Signature | Problem | Fix |
| --- | --- | --- |
| Unannotated `String` | Unclear payload/header source | Use JAXB + `@RequestPayload` or a resolver |
| Custom DTO without binding | Cannot unmarshal payload | Generate JAXB types/configure marshalling |
| `HttpServletRequest` | Not a default SOAP endpoint argument | Move HTTP logic to filters/transport |
| `Map<String,Object>` | No matching resolver | Use a DTO/custom resolver |
| `Object` as request | Ambiguous payload representation | Use a concrete JAXB/XML type |
| `InputStream` for Body | No arbitrary default binding | Use `Source`/DOM/attachment API |
| `byte[]` for MTOM | Not automatically an attachment resolver | Configure attachment mapping |
| `ResponseEntity` | Spring MVC type, not a default SOAP return handler | Return a SOAP DTO/XML |
| `CompletableFuture` | Not a default SOAP async response | Design an explicit async transport |
| Unmarshallable domain DTO | JAXB cannot handle the object graph | Map to a SOAP response DTO |

These types are not strictly forbidden: an application can add custom resolvers/handlers. What matters is that the runtime actually supports them.

## 8. Resolver Failure vs. JAXB Unmarshalling

**No resolver supports the parameter:** the adapter does not know how to construct the argument; usually related to type, annotation, or registration. The method may not even be invoked.

**A resolver ran yet unmarshalling failed:** JAXB/marshaller could not map the XML to the type. Causes include root QName, JAXB annotations, `JAXBElement`, context path, schema/type mismatches, or invalid XML.

`UnmarshalException` is not the same as "no suitable argument resolver". Do not change the parameter type when the root cause is that the JAXB context does not recognize the root element.

## 9. The Return Value Is Also Half of the Signature

A method may resolve all parameters yet fail when handling its return value.

~~~java
@ResponsePayload
@PayloadRoot(namespace = "urn:example:shipment:v1",
    localPart = "GetShipmentStatusRequest")
public ShipmentStatusView getStatus(
        @RequestPayload GetShipmentStatusRequest request) {
    return service.getStatus(request.getShipmentId());
}
~~~

`ShipmentStatusView` may be a domain projection unsupported by the JAXB marshaller. Map it to the generated response type:

~~~java
@ResponsePayload
@PayloadRoot(namespace = "urn:example:shipment:v1",
    localPart = "GetShipmentStatusRequest")
public GetShipmentStatusResponse getStatus(
        @RequestPayload GetShipmentStatusRequest request) {
    ShipmentStatusView view =
            service.getStatus(request.getShipmentId());
    return responseMapper.toSoapResponse(view);
}
~~~

Distinguish having no return handler from marshalling failing after the handler selects a marshaller. `void` is only appropriate for explicitly designed one-way/message-context flows; never assume every `void` produces a valid response.

## 10. Annotations Must Match the Contract

| Annotation | Role |
| --- | --- |
| `@Endpoint` | Marks an endpoint component |
| `@PayloadRoot` | Maps payload QName |
| `@RequestPayload` | Payload-bound argument |
| `@ResponsePayload` | Response payload return |
| `@SoapAction` | Maps by SOAPAction when supported |
| `@XPathParam` | Binds an XPath value |
| `@Namespace` | Declares namespace context per usage |

Use annotations from `org.springframework.ws.server.endpoint.annotation` and verify imports for your version. Missing namespace URIs or annotations unsupported by resolvers can both cause errors.

## 11. When Is a Custom `MethodArgumentResolver` Needed?

A dedicated resolver is needed when an endpoint wants to receive an abstraction not supported by default resolvers and that value has a clear source in the message/request context.

Annotation example:

~~~java
@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
public @interface PartnerContext {
}

public record VerifiedPartnerContext(
        String partnerId,
        Set<String> authorities) {
}
~~~

The resolver must match a specific annotation and type:

~~~java
public final class PartnerContextArgumentResolver
        implements MethodArgumentResolver {

    @Override
    public boolean supportsParameter(MethodParameter parameter) {
        return parameter.hasParameterAnnotation(PartnerContext.class)
                && parameter.getParameterType()
                    .equals(VerifiedPartnerContext.class);
    }

    @Override
    public Object resolveArgument(
            MessageContext messageContext,
            MethodParameter parameter) {
        return verifiedContextProvider.currentContext();
    }
}
~~~

This is a skeleton; imports, interface signatures, and provider must match your Spring-WS version. Context must come from verified authentication—never parse a raw `partnerId`/role out of the SOAP Body and trust it as identity.

A resolver must fail closed: match the exact annotation/type, never fabricate a dummy value when context is missing, throw an appropriate exception, never log sensitive data, and have tests covering current context/request lifecycle. Never write a resolver accepting any `Object` or `String`, as it can easily hijack unrelated parameters.

## 12. Registering Resolvers While Preserving Default Behavior

Spring-WS configuration provides a hook to add argument resolvers. For example, in API versions providing `WsConfigurerAdapter`:

~~~java
@Configuration
@EnableWs
public class SoapConfiguration extends WsConfigurerAdapter {
    private final PartnerContextArgumentResolver partnerResolver;

    public SoapConfiguration(PartnerContextArgumentResolver partnerResolver) {
        this.partnerResolver = partnerResolver;
    }

    @Override
    public void addArgumentResolvers(
            List<MethodArgumentResolver> resolvers) {
        resolvers.add(partnerResolver);
    }
}
~~~

Check the Javadoc before extending an adapter class; configuration APIs can change or be deprecated. Versions with `WsConfigurationSupport` provide an `addArgumentResolvers(List)` hook.

Do not manually declare a second `DefaultMethodEndpointAdapter` if the framework already registers the default adapter, unless you explicitly manage bean overriding and all default resolvers. A replacement adapter missing JAXB/header resolvers will break other endpoints.

## 13. Version Differences and Custom Return Handlers

`DefaultMethodEndpointAdapter` exposes `setMethodArgumentResolvers(...)` and `setMethodReturnValueHandlers(...)`. Configuration hooks via `WsConfigurationSupport` allow adding resolvers/handlers. Some legacy custom-resolver accessors are deprecated in newer versions.

Do not copy Spring-WS 2.x blog snippets into a 4.x/5.x project without verifying compilation/Javadoc. Cross-check dependencies, Java baseline, configuration classes, and runtime resolvers.

If a custom `MethodReturnValueHandler` is needed, match a specific type/annotation, convert the object into a contract-compliant response, check for null/empty, avoid writing the response twice, and test across SOAP versions. Usually mapping a wrapper to a JAXB response inside the endpoint is easier to maintain. Never create a handler that catches every return type and serializes `toString()`.

## 14. Diagnosing from Stack Traces and Runtime Context

| Clue | Stage | What to Check |
| --- | --- | --- |
| No endpoint found | Mapping | QName, namespace, SOAPAction |
| No adapter for endpoint | Adapter selection | Endpoint type, adapter beans |
| Unsupported parameter/cannot resolve | Argument resolution | Type, annotation, resolver list |
| JAXB UnmarshalException | Payload conversion | JAXB context, root QName, XSD |
| MarshallingException | Return serialization | Return type, marshaller |
| SOAP Fault from interceptor | Security/validation | WSS4J/XSD/interceptor |
| Method invocation target exception | Java method executed | Business method root cause |

Exception names may vary by version/wrapping layer. Read the root cause and stack frame position rather than guessing from generic messages.

Inspect the application context: does the adapter bean exist, was `@EnableWs` configuration loaded, is the resolver in the list, did a profile condition exclude a bean, did resolver ordering capture the wrong parameter, and is the marshaller wired into the chain?

Log endpoint/method, parameter index/type, selected resolver class, and correlation ID; never log raw SOAP bodies, UsernameToken, Authorization, private keys, or PII.

## 15. Parameter-by-Parameter Debugging Workflow

1. Record the index, Java type, and annotations of each parameter.
2. Identify the intended source: Body, Header, XPath, context, or verified actor.
3. Choose the resolver supporting that type/annotation.
4. Verify that the resolver is present in the runtime adapter.
5. For payload, check XSD/JAXB context/root QName.
6. For header, check QName/namespace and SOAP version.
7. For XPath, check namespace map/expression.
8. For custom types, unit test `supports`/`resolve`.
9. Check the return handler once arguments resolve.
10. Send a fixture through the integration endpoint and assert response/Fault.

Changing one parameter at a time isolates the root cause. Do not temporarily switch to `Object`/`Map`/`String` just to see if it runs.

## 16. Unit and Integration Tests

Test `supportsParameter` on custom resolvers for both positive and negative cases: matching annotation/type is supported; unannotated `String` is rejected. Test that `resolveArgument` returns the verified context, fails closed when context is missing, and does not reuse context across messages.

Integration tests must use a real application context with `@EnableWs`, the endpoint, and `MockWebServiceClient`:

~~~java
@SpringBootTest
class ShipmentEndpointAdapterTest {
    @Autowired
    ApplicationContext applicationContext;
    private MockWebServiceClient client;

    @BeforeEach
    void setUp() {
        client = MockWebServiceClient.createClient(applicationContext);
    }

    @Test
    void mapsRequestAndReturnsSoapResponse() {
        client.sendRequest(withPayload(new ClassPathResource(
                "soap/get-status-request.xml")))
            .andExpect(noFault())
            .andExpect(payload(new ClassPathResource(
                "soap/get-status-response.xml")));
    }
}
~~~

Imports, test dependencies, and fixture resources must be declared in the project. This test verifies dispatch/adapter inside the context; testing real HTTP headers, TLS, or transport-level WS-Security requires integration through an HTTP/TLS server.

Test the marshaller separately: marshal the response, verify root QName, validate against XSD, unmarshal back, and compare business fields. Then test the endpoint to confirm the return handler is selected.

## 17. Common Configuration Mistakes

- Replacing the entire resolver list with a list containing only the custom resolver.
- Creating a new adapter that lacks default JAXB/Source/header resolvers.
- Writing a custom resolver that accepts any `String`/`Object`.
- Forgetting `@EnableWs` or misconfiguring profiles.
- Configuring a marshaller on another bean that the adapter does not use.
- Mismatch between annotation/type and resolver.
- Using deprecated/version-shifted APIs.
- Multiple adapters causing unexpected selection order.

Prefer adding resolvers via the default configuration hook rather than replacing the whole adapter. If you must instantiate an adapter manually, restore version-appropriate default behavior and cover it with integration tests.

Simplify the signature whenever a business string can be a JAXB request field, context can come from a trusted security context, the return type is a domain view mapped to a JAXB response, or servlet details do not belong in the SOAP contract. Write a custom resolver only when the type is meaningful at the boundary and reused.

## 18. Anti-Patterns and Implementation Workflow

Anti-patterns:
- Unannotated/unresolved parameters: unclear source.
- Using `String` as a payload object: missing binding.
- `HttpServletRequest` in an endpoint: mixing transport with SOAP.
- Returning domain entities: leaks persistence models and may not marshal.
- Arbitrarily creating a new adapter: loses default resolvers.
- A resolver supporting any `Object`: captures wrong parameters.
- Trusting tenant/role from a SOAP Header: headers alone do not prove identity.
- Fixing JAXB errors by changing the adapter: wrong boundary.
- Only unit testing `supportsParameter`: does not prove registration.
- Copying old samples: APIs may have changed.
- Swallowing resolver exceptions: hides errors.

Workflow:
1. Identify the request QName and mapped method.
2. Inspect the signature, parameter annotations, and return type.
3. Classify as mapping, adapter selection, argument resolution, JAXB, return handling, or business error.
4. Check the Spring-WS version and runtime `DefaultMethodEndpointAdapter`.
5. Identify the resolver/handler for each parameter/return value.
6. Use JAXB DTOs at the contract boundary.
7. Bind Header/XPath/context through explicit mechanisms.
8. Add custom resolvers via the version-appropriate hook if needed.
9. Preserve default resolver/handler lists.
10. Unit test `supports`/`resolve`/return handling.
11. Integration test through `MessageDispatcher`/adapter.
12. Check WSDL/XSD, SOAP 1.1/1.2, Faults, and WS-Security.
13. Enable bounded diagnostics without logging credentials/PII.
14. Run the regression suite after changes.

## 19. Hands-On Exercises

1. **Invalid signature:** add an unannotated `String partnerCode`, observe the failure, and fix it with an explicit resolver.
2. **JAXB root mismatch:** misconfigure `@XmlRootElement`/namespace, distinguishing unmarshalling errors from unsupported parameters.
3. **Unmarshallable return type:** return `ShipmentStatusView`, then map to a JAXB response and validate against XSD.
4. **Custom resolver:** create `@PartnerContext`, test annotation/type matching, verified context, and fail-closed behavior.
5. **Registration:** add the resolver via the `WsConfigurer` hook and prove the default JAXB resolver still runs.
6. **XPath:** configure a wrong prefix, then fix the namespace context.
7. **SOAP Header:** test missing, duplicate, wrong QName, and untrusted tenant values.
8. **Version compatibility:** run signature/resolver tests across supported Spring-WS versions.
9. **Fault behavior:** map missing security context safely to a Fault.
10. **Regression corpus:** send valid/invalid SOAP fixtures through the adapter in CI.

## 20. Pre-Production Checklist

- [ ] `@PayloadRoot` QName has the right namespace URI/local name.
- [ ] `EndpointMapping` and `EndpointAdapter` are clearly distinguished.
- [ ] `DefaultMethodEndpointAdapter` is present and configured properly.
- [ ] Every parameter has a clear data source and resolver.
- [ ] Payloads use supported types/annotations.
- [ ] Headers use a version-compatible SOAP header resolver.
- [ ] XPath has an accurate namespace context.
- [ ] No arbitrary `String`/`Object`/`Map`/servlet request/stream parameters added.
- [ ] Custom types have registered resolvers.
- [ ] Resolvers match annotation + exact type.
- [ ] Return types are supported by a handler/marshaller.
- [ ] Domain results map to contract-compliant SOAP DTOs.
- [ ] JAXB `UnmarshalException` is distinguished from resolver failures.
- [ ] `MarshallingException` is distinguished from unsupported return handlers.
- [ ] Default resolver/handler lists were not accidentally replaced.
- [ ] Configuration API matches the version without relying on deprecated accessors.
- [ ] Security context comes from verified identity, never raw SOAP Headers.
- [ ] Unit tests for `supports`/`resolve` and adapter integration tests exist.
- [ ] Fixtures validate against the right WSDL/XSD.
- [ ] SOAP 1.1/1.2 and Fault mappings are verified.
- [ ] Logs contain no credentials, PII, or sensitive SOAP bodies.

## 21. References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/reference/): annotated endpoints, method signatures, payload/header binding, and XPath.
- [DefaultMethodEndpointAdapter — Spring-WS 4.1.2 Javadoc](https://www.springframework.org/spring-ws/docs/4.1.2/api/org/springframework/ws/server/endpoint/adapter/DefaultMethodEndpointAdapter.html): resolver/return handler lists.
- [MethodArgumentResolver — Spring-WS API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/server/endpoint/adapter/method/MethodArgumentResolver.html): strategy for resolving endpoint parameters.
- [WsConfigurationSupport — Spring-WS 4.0.x Javadoc](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/config/annotation/WsConfigurationSupport.html): `addArgumentResolvers`/default adapter configuration.
- [Spring-WS endpoint adapter package](https://docs.spring.io/spring-ws/docs/4.0.9/api/org/springframework/ws/server/endpoint/adapter/package-summary.html): adapter classes and legacy adapters.
- [Spring Web Services — Testing](https://docs.spring.io/spring-ws/reference/testing.html): `MockWebServiceClient`/`MockWebServiceServer`.
- [Jakarta XML Binding — Specification](https://jakarta.ee/specifications/xml-binding/): binding and XML/Java mapping; verify `javax`/`jakarta` namespaces.
- [W3C — XML Schema](https://www.w3.org/TR/xmlschema11-1/): element/type/cardinality/nillable.
- [W3C — Namespaces in XML](https://www.w3.org/TR/xml-names/): namespace URI and expanded QName.
- [OASIS — WS-Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): security headers, tokens, and integrity.

Examples are patterns/code skeletons; custom resolver imports/configuration hooks must be verified against your exact Spring-WS/JDK/JAXB versions. Not every parameter/return type is strictly forbidden: applications can register additional resolvers/handlers, provided the runtime registers them properly.

## 22. Summary

**Adapter errors regarding method signatures occur when Spring-WS cannot supply an argument or process a return value using registered resolvers/handlers.** `EndpointMapping` selects the method by QName/SOAPAction; `DefaultMethodEndpointAdapter` invokes the method; `MethodArgumentResolver` binds parameters; `MethodReturnValueHandler` converts the result into a SOAP response. Identifying the right boundary prevents misguided edits to WSDL, JAXB, or routing.

For contract-first **SPRING_WEB_SERVICES**, prefer explicit signatures: JAXB requests via `@RequestPayload`, SOAP Header/XPath/message context via matching resolvers, and response DTOs marshalled per XSD. When custom types are needed, add custom resolvers/handlers with exact annotation/type matching via the configuration hook of your Spring-WS version; retain default resolvers and write integration tests. Never assume a Java type is supported merely because it compiles.

Read stack traces to distinguish resolver failures, JAXB unmarshal/marshal failures, and business method exceptions; inspect the signature, runtime resolver list, return handlers, and application context. When every parameter has a clear source and every return value has a handler, adapter errors become easy to reproduce, diagnose, and fix cleanly.

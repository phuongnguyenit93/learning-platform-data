# WsConfigurer Configuration, Replaced APIs, and Extension Signature Differences

> **Chapter:** Upgrades and Migration
> **Scope:** Spring Web Services (Spring-WS), specifically Java Config SOAP server configuration and extension points during library version upgrades.

## 1. Purpose and Applicable Scenarios

In a **contract-first** SOAP system, XSD/WSDL is the contract with partners; on the Java side, JAXB, endpoints, interceptors, SOAP Faults, and WS-Security mechanisms enforce that contract. When upgrading Spring Web Services, a small change in the configuration layer can silently prevent XML validation chains, signature verification, endpoint parameter binding, or return value handling from being registered as before, even when the WSDL document itself is unchanged.

This lesson helps you:

1. Distinguish the roles of **WsConfigurer**, **WsConfigurerAdapter**, **DelegatingWsConfiguration**, and **WsConfigurationSupport**.
2. Read the exact signatures of the three callbacks for configuring interceptors, argument resolvers, and return value handlers.
3. Migrate from the legacy adapter to implementing **WsConfigurer** appropriately for Spring-WS 4.1 and later, and know what to check when moving from 4.x to 5.x.
4. Handle APIs marked deprecated/for removal without losing framework default behaviors.
5. Design regression tests for SOAP contracts, faults, WS-Security, and enterprise client compatibility.

**Boundary:** `WsConfigurer` is a **SOAP server** extension point, not for MVC controllers or SOAP clients. Client-side `WebServiceTemplate`, `ClientInterceptor`, truststore, and certificate configurations have their own lifecycles; they must be verified in the overall upgrade plan but are not registered through `WsConfigurer`'s three callbacks.

## 2. Where Does WsConfigurer Fit in the Initialization Flow?

When a configuration class carries **@EnableWs**, Spring imports the base infrastructure via **DelegatingWsConfiguration** (which extends **WsConfigurationSupport**). That class collects all beans implementing **WsConfigurer** and invokes their callbacks to register components for SOAP endpoint processing.

~~~mermaid
flowchart TD
    A["@Configuration + @EnableWs"] --> B["DelegatingWsConfiguration"]
    C["WsConfigurer bean: auditing"] --> B
    D["WsConfigurer bean: validation"] --> B
    B --> E["WsConfigurationSupport"]
    E --> F["EndpointMapping + EndpointInterceptor"]
    E --> G["DefaultMethodEndpointAdapter"]
    G --> H["MethodArgumentResolver / MethodReturnValueHandler"]
    F --> I["SOAP endpoint"]
    H --> I
~~~

The three common callbacks:

| WsConfigurer Callback | What Can It Customize? | Concrete Scenario |
| --- | --- | --- |
| **addInterceptors(...)** | Registers **EndpointInterceptor** instances participating in server SOAP request/response processing. | XSD validation, redacted auditing, WS-Security verification. |
| **addArgumentResolvers(...)** | Registers **MethodArgumentResolver** instances converting incoming inputs into endpoint method parameters. | Extracting a custom data type from a SOAP message/header. |
| **addReturnValueHandlers(...)** | Registers **MethodReturnValueHandler** instances handling endpoint method return types. | Writing a specialized result type into the SOAP response body. |

These callbacks customize **server behavior**; they do not generate WSDLs, modify XSDs, or create security policies on their own. Schema/WSDL definitions, JAXB, endpoint mappings, and WS-Security must stay synchronized through testing.

## 3. Differences Across Version Branches

Check the **actual Spring-WS version in the dependency tree** before editing source code. The same method name can have a different API status across releases.

| Branch | WsConfigurer | WsConfigurerAdapter | Migration Impact |
| --- | --- | --- | --- |
| **4.0.x** | The three callback methods are **abstract** in the interface. | Can extend the adapter with empty methods to override only what is needed. | Switching directly to `implements WsConfigurer` on 4.0.x requires implementing all three methods. |
| **4.1.x** | The three methods become **default methods**; implement directly and override only what is needed. | Marked **@Deprecated(since = "4.1.0", forRemoval = true)**. | Prefer `implements WsConfigurer`; remove adapter inheritance and empty `super` calls. |
| **5.0.x** | Continue implementing **WsConfigurer** directly with default callbacks. | Do not rely on the old adapter; verify the exact target version's API at compile time. | Also evaluate Spring Framework 7, Jakarta EE 11, and null-safety platform changes. |
| **5.1.x** | Direct interface implementation remains the recommended pattern. | The 5.1 line removes legacy APIs previously marked for removal. | Scan code for deprecated APIs and compile against the target artifact; also verify security/observability changes. |

Platform notes: Spring-WS **4.0** aligns with Spring Framework 6, Java 17, and moves many Java EE APIs from **javax.*** to **jakarta.***; Spring-WS **5.0** moves to Spring Framework 7, Jakarta EE 11, and adopts JSpecify for null safety. The Jakarta package migration applies only to the corresponding EE APIs (such as Servlet/JAXB); it does **not** rename **org.springframework.ws.***.

As of November 2026, Spring-WS 5.1.0 has been released. In real projects, consult the release notes and Javadoc for the exact patch version pinned in Maven/Gradle; avoid inferring deprecation status from "current" documentation URLs, which may point to a different branch.

## 4. Extension Signatures Must Be Exact

In Spring-WS **4.1+**, the interface has the following effective shape (abbreviated from the public API):

~~~java
package org.springframework.ws.config.annotation;

public interface WsConfigurer {
    default void addInterceptors(
            java.util.List<org.springframework.ws.server.EndpointInterceptor> interceptors) {
    }

    default void addArgumentResolvers(
            java.util.List<org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver> resolvers) {
    }

    default void addReturnValueHandlers(
            java.util.List<org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler> handlers) {
    }
}
~~~

**This is a signature reference for learning, not code to copy over the library.** When overriding callbacks in practice, declare **public void** and preserve the exact **List** element types:

~~~java
import java.util.List;

import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;

public class SoapExtensions implements WsConfigurer {

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        // Add SOAP server interceptors if needed.
    }

    @Override
    public void addArgumentResolvers(List<MethodArgumentResolver> resolvers) {
        // Add Spring-WS resolvers if needed.
    }

    @Override
    public void addReturnValueHandlers(List<MethodReturnValueHandler> handlers) {
        // Add Spring-WS handlers if needed.
    }
}
~~~

On Spring-WS 4.1+, you can omit empty callbacks and keep only the callbacks you actually use. If you are still on 4.0.x, deleting the two empty callbacks will prevent the implementing class from compiling because all three methods are still abstract there.

### Two Easily Confused API Families

- **Spring-WS:** `org.springframework.ws.server.EndpointInterceptor` and `org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver` / `MethodReturnValueHandler`.
- **Spring MVC:** `org.springframework.web.servlet.HandlerInterceptor` and `org.springframework.web.method.support.HandlerMethodArgumentResolver` / `HandlerMethodReturnValueHandler`.

They serve two completely different pipelines. Letting an IDE auto-import a similar name causes **@Override mismatches** or **name clash** errors from generic type erasure. Always keep **@Override** so the compiler catches mistakes immediately. Parameter variable names can vary; **method name, parameter count/types, and visibility** determine the signature.

**Access modifier distinction:** on the `WsConfigurer` interface, overridden methods must be **public**; whereas hooks with the same names in **WsConfigurationSupport** can be **protected** because they are superclass template methods. Never copy **protected void** verbatim from a subclass example into a class implementing `WsConfigurer`.

## 5. Replacing WsConfigurerAdapter Step by Step

### 5.1. Legacy Code: Extending the Adapter

A familiar configuration in 4.0.x:

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurerAdapter;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.interceptor.PayloadLoggingInterceptor;

@Configuration
@EnableWs
public class LegacySoapConfig extends WsConfigurerAdapter {

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(new PayloadLoggingInterceptor());
    }
}
~~~

In 4.1.x, the adapter class is marked **deprecated for removal**. To avoid depending on an API scheduled for removal, rewrite it as follows.

### 5.2. Modern Code: Implementing WsConfigurer

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.interceptor.PayloadLoggingInterceptor;

@Configuration
@EnableWs
public class SoapConfig implements WsConfigurer {

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(new PayloadLoggingInterceptor());
    }
}
~~~

The new code only needs to override one callback on Spring-WS 4.1+. **`PayloadLoggingInterceptor` here only illustrates hook registration**: never enable payload logging containing passwords, tokens, signatures, personal data, or sensitive business data in real environments.

Minimal edits during conversion:

1. Replace **extends WsConfigurerAdapter** with **implements WsConfigurer**.
2. Update the import to **org.springframework.ws.config.annotation.WsConfigurer**; keep the Spring-WS **EndpointInterceptor** import.
3. Delete empty adapter calls like **super.addInterceptors(...)**, **super.addArgumentResolvers(...)**, **super.addReturnValueHandlers(...)**.
4. Use **public void** with the exact **List** element type; if **@Override** was missing before, add it to catch signature errors.
5. On Spring-WS 4.1+ you may drop empty methods; on Spring-WS 4.0.x you must keep all callbacks or temporarily retain the adapter.
6. Restart the context and verify the callbacks execute and the interceptors actually appear in the endpoint mapping chain.

### 5.3. Realistic Contract-First Example: XSD Validation Before the Endpoint

Suppose a system exposes the SOAP operation **submitOrder**, with contract at **src/main/resources/xsd/orders.xsd**, JAXB mapping request/response from the schema, and an endpoint handling orders. A clean way to organize this is defining dedicated schema and interceptor beans, then registering the interceptor in server config.

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

import java.util.List;

@Configuration
class OrderSchemaConfig {

    @Bean("ordersSchema")
    XsdSchema ordersSchema() {
        return new SimpleXsdSchema(new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean("ordersValidator")
    PayloadValidatingInterceptor ordersValidator(
            @Qualifier("ordersSchema") XsdSchema schema) {

        PayloadValidatingInterceptor validator = new PayloadValidatingInterceptor();
        validator.setXsdSchema(schema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        return validator;
    }
}

@Configuration
@EnableWs
class OrderSoapConfig implements WsConfigurer {
    private final PayloadValidatingInterceptor validator;

    OrderSoapConfig(
            @Qualifier("ordersValidator") PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }
}
~~~

Assumptions: both classes lie within the application's component-scan scope, compatible Spring-WS dependencies are declared, and the XSD file exists at that path. With this setup, schema-invalid XML structures can be rejected before the endpoint executes. If requests/responses intentionally differ from the schema, apply proper versioning or validation policies rather than turning off validation to "let errors pass."

In systems using **Wss4jSecurityInterceptor**, the order of signature verification, decryption, and XSD validation affects outcomes. Configure the interceptor chain in a single clearly ordered configuration and test signed/encrypted messages, invalid signatures, and SOAP Faults. Never assume data is secure merely because an interceptor bean initialized: prove it with real requests and tests.

## 6. Multiple WsConfigurer Configurations in One Application

**@EnableWs** should only be placed on **one** **@Configuration** class per application context to import Spring-WS infrastructure. Conversely, you can have **multiple WsConfigurer beans**:

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.interceptor.PayloadLoggingInterceptor;

@Configuration
@EnableWs
class EnableSoapServer {
}

@Configuration
class SoapLoggingConfiguration implements WsConfigurer {
    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(new PayloadLoggingInterceptor());
    }
}
~~~

**The snippet above illustrates two cooperating configuration classes**, where payload logging is suitable only for controlled test data. `DelegatingWsConfiguration` collects `WsConfigurer` beans to apply their callbacks; there is no need to assemble a **WsConfigurerComposite** manually. For chains where **order is security-critical**, manage interceptor registration in a single configurer and test the runtime order rather than assuming bean scan order is always deterministic.

If an application serves both SOAP and REST, implementing **WebMvcConfigurer** does not replace **WsConfigurer**. They configure different parts of the application.

## 7. Replaced APIs and How to Read Migration Guidance

Besides `WsConfigurerAdapter`, several other APIs commonly trigger warnings during upgrades:

| Legacy API or Signal | Status / Meaning | How to Handle |
| --- | --- | --- |
| **WsConfigurerAdapter** | Deprecated for removal since **4.1.0**. | Use **implements WsConfigurer**; on 4.1+ override only needed callbacks. |
| **WsConfigurerComposite** | Deprecated for removal since **4.0.12**; docs note **no direct replacement**. | Let **DelegatingWsConfiguration** collect `WsConfigurer` beans or manage the callback chain yourself for special cases. |
| **DelegatingWsConfiguration.setConfigurers(List&lt;WsConfigurer&gt;)** | Overload accepting a List is marked deprecated for removal. | Normally do not call manually; let Spring auto-detect `WsConfigurer` beans. If customizing infrastructure, check overloads and APIs on your exact version. |
| **DefaultMethodEndpointAdapter.setCustomMethodArgumentResolvers(...)** | Deprecated since **4.1.0**, moving toward a single resolver list model. | Prefer **WsConfigurer.addArgumentResolvers(...)**; when configuring the adapter directly, inspect **setMethodArgumentResolvers(...)** and retain required default resolvers. |
| **DefaultMethodEndpointAdapter.setCustomMethodReturnValueHandlers(...)** | Deprecated since **4.1.0**. | Prefer **WsConfigurer.addReturnValueHandlers(...)**; when configuring the adapter directly, inspect **setMethodReturnValueHandlers(...)**. |
| **getCustomMethodArgumentResolvers() / getCustomMethodReturnValueHandlers()** | Deprecated since **4.1.0**; Javadoc notes no direct equivalent replacement. | Re-evaluate why "custom" entries are being read; the unified **getMethodArgumentResolvers() / getMethodReturnValueHandlers()** list is not synonymous with an extensions-only list. |

**Critical trap:** when configuring **DefaultMethodEndpointAdapter** directly, calling the replacement setter with a list containing **only custom resolvers** can wipe out default resolvers for JAXB, DOM, or supported argument types. If you want to append rather than replace, use `WsConfigurer`'s **addArgumentResolvers** / **addReturnValueHandlers** callbacks; if you must configure the adapter directly, explicitly verify the default list and ordering in the active version.

Distinguish Javadoc labels:

- **@Deprecated**: the API still compiles in the current version but is no longer recommended.
- **forRemoval = true**: scheduled for removal in a future version; **does not mean it was already removed** in the first version carrying the annotation.
- **Removed / symbol not found**: you must change the call site or configuration approach. Never simply suppress compiler warnings.

During an upgrade, the blast radius can span Spring Boot, Spring Framework, servlets, JAXB, HTTP transport, WSS4J, and Spring Security. Separate **WsConfigurer** configuration errors from dependency or namespace errors to fix the true root cause.

## 8. When to Use WsConfigurationSupport Instead of WsConfigurer?

**WsConfigurer** only exposes the three callbacks listed above. If you need deeper customization, such as recreating **PayloadRootAnnotationMethodEndpointMapping** or **DefaultMethodEndpointAdapter** with custom settings, Spring-WS documentation guides customizing via a subclass of **WsConfigurationSupport**.

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurationSupport;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.interceptor.PayloadLoggingInterceptor;

@Configuration
public class AdvancedSoapConfiguration extends WsConfigurationSupport {

    @Override
    protected void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(new PayloadLoggingInterceptor());
    }
}
~~~

When **extending WsConfigurationSupport**, the hooks use **protected** access; this configuration class **must not also carry @EnableWs** because `@EnableWs` imports `DelegatingWsConfiguration` and can cause overlapping infrastructure registration. When overriding superclass methods originally annotated with **@Bean**, review **@Bean** annotations on the overriding method per Javadoc guidance and verify actual bean lifecycles.

Take this route only when `WsConfigurer` callbacks genuinely fall short. Replacing the adapter or mapping outright can affect how **@PayloadRoot**, **@SoapAction**, argument resolvers, SOAP Faults, and legacy endpoints behave; the testing cost is significantly higher than adding interceptors via the interface.

## 9. Common Signature Errors During Upgrades

| Symptom | Common Cause | How to Detect / Fix |
| --- | --- | --- |
| **method does not override or implement a method from a supertype** | Accidentally imported **org.springframework.web.servlet.HandlerInterceptor** or an MVC resolver. | Inspect the fully qualified class and **@Override**. |
| **attempting to assign weaker access privileges** | Wrote **protected** while implementing the `WsConfigurer` interface. | Use **public void**. |
| **class is not abstract and does not override ...** on Spring-WS 4.0 | The interface still has three abstract methods. | Implement all three or temporarily extend the adapter until upgrading. |
| **cannot find symbol: WsConfigurerAdapter** | Upgraded to an artifact that no longer ships the adapter class. | Use **implements WsConfigurer**; remove old import and `super` calls. |
| **name clash: same erasure** | Generic list parameter uses the wrong interceptor/resolver type, e.g., MVC instead of Spring-WS. | Fix imports and method declarations rather than creating workaround overloads. |
| Context starts, yet SOAP requests bypass validator | Configuration not component-scanned, `@EnableWs` missing where needed, or custom mapping omits interceptors. | Inspect beans/configuration and send a schema-invalid request to verify the interceptor actually runs. |
| Previously working JAXB payload fails to map | Overwrote default resolvers/handlers on `DefaultMethodEndpointAdapter`. | Append via `WsConfigurer` or rebuild the full list. |
| SOAP Fault / WS-Security behavior changes | Wrong interceptor order, missing handler after refactor, or security library changes. | Test both happy paths and error paths, including signatures/certificates. |

Example error from a wrong import:

~~~java
// WRONG: Spring MVC HandlerInterceptor, not SOAP EndpointInterceptor.
import org.springframework.web.servlet.HandlerInterceptor;

// @Override below will not match WsConfigurer.addInterceptors.
public void addInterceptors(List<HandlerInterceptor> interceptors) {
}
~~~

~~~java
// RIGHT: use Spring-WS endpoint interceptor.
import org.springframework.ws.server.EndpointInterceptor;

@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
}
~~~

## 10. Safe Migration Process in Enterprise Projects

Suppose you are migrating an order-receiving SOAP service from Spring-WS 4.0/4.1 to 5.x. You can structure the work around these verification gates.

### Phase A — Capture Pre-Upgrade Behavior

1. Pin current JDK, Spring Boot/Spring Framework, and Spring-WS versions; export the dependency tree to locate every Spring-WS, Spring XML, JAXB, Jakarta, and WSS4J artifact.
2. Archive the published WSDL/XSD and sample SOAP requests/responses and Faults from partners. Record namespaces, QNames, `SOAPAction`, WS-Security headers, and certificate chains.
3. Inventory every class extending `WsConfigurerAdapter`, assembling `WsConfigurerComposite`, overriding `WsConfigurationSupport`, or manually configuring `DefaultMethodEndpointAdapter`.
4. Run baseline tests: endpoint mapping, JAXB marshaling/unmarshaling, schema validation, SOAP Faults, `WebServiceTemplate` clients, and negative security cases.

### Phase B — Update Code and Configuration

1. Pick a target version aligned with Spring Framework/Boot; migrate **javax -> jakarta** imports where required by platform libraries.
2. Change **extends WsConfigurerAdapter -> implements WsConfigurer**; verify the three signatures, empty callbacks, and interceptor ordering.
3. For other deprecated APIs, read the target version's Javadoc; never assume a new setter/getter is a 1:1 equivalent of the old API.
4. Confirm SOAP is enabled in only one place; verify other `WsConfigurer` configurations are still registered as beans and picked up.
5. Keep the XSD/WSDL contract unchanged when the goal is solely an infrastructure upgrade. If contract changes are needed, manage versioning and assess client impact separately.

### Phase C — Behavioral Verification

| Test Case | Input | Observable Outcome |
| --- | --- | --- |
| Valid SOAP | XML matching namespace/XSD, existing operation. | Endpoint invoked, JAXB maps cleanly, response contract unchanged. |
| Schema-invalid SOAP | Missing required field, wrong type, wrong namespace. | Validation interceptor runs and returns the expected error; no unintended business execution. |
| Unknown SOAP operation | Non-matching `QName` or `SOAPAction`. | Endpoint mapping and Fault follow expected policy. |
| Business SOAP Fault | Endpoint throws a mapped exception. | Fault code/string/detail meet integration specs without leaking sensitive stack traces. |
| Valid WS-Security | SOAP with valid signature/token/certificate. | Authentication succeeds and security verification order works. |
| Invalid WS-Security | Bad signature, expired token, untrusted certificate. | Request rejected; endpoint never executes unauthorized logic. |
| Client regression | Legacy client invokes WSDL/endpoint as before. | No unintended changes in SOAP envelope, headers, encoding, action, or Faults. |
| Context bootstrap | Start the full application with the new config. | No duplicate bean errors, no lost resolvers/handlers, callbacks run properly. |

You can use **MockWebServiceClient** to test server requests/responses and **MockWebServiceServer** to test SOAP clients. For WS-Security, certificates, TLS, or external integrations, add integration tests over real transport. A passing mock endpoint alone does not prove end-to-end security configuration is right.

### Phase D — Controlled Rollout

Keep before/after test records, WSDL/XSD diffs, review logs/metrics, and test against at least one real client. Review remaining deprecation warnings; address them per target version, prioritizing **forRemoval=true** APIs. When WS-Security or certificates change, coordinate key rotation schedules and partner trust capabilities rather than assuming clients will adapt automatically.

## 11. Practice Scenario

**Context:** The **submitOrder** service uses a fixed XSD schema, and legacy code extends `WsConfigurerAdapter` to register a validator and WSS4J interceptor. After upgrading, the IDE reports the adapter cannot be found; a developer switches to `WsConfigurer` but copies **protected void addInterceptors(...)** from a `WsConfigurationSupport` example.

**Tasks:**

1. Identify two independent mistakes: the adapter class is no longer present in the target artifact; interface method overrides must be **public**, not `protected`.
2. Migrate the configuration to **implements WsConfigurer** and **public void addInterceptors(List&lt;EndpointInterceptor&gt;)**.
3. Ensure the interceptor list includes both validation and security in the verified order via tests; do not drop application resolver/handler callbacks if they perform specialized conversions.
4. Test two SOAP requests: one valid signed message, and one invalid-signature message that still passes XSD. The second must be rejected before `submitOrder` business logic runs.
5. Diff the WSDL before/after upgrading and rerun legacy clients to detect contract or Fault regressions.

**Acceptance criteria:** source compiles against the target dependency; context loads without duplicates; callbacks are applied; integration tests pass; and no XSD-invalid or signature-invalid request slips through. Successful compilation alone **is not enough** to prove a correct migration.

## 12. Takeaways and Reference Documentation

- **WsConfigurer** is the Java Config extension point for the **SOAP server**. Use **@Override** and **org.springframework.ws.*** types.
- Spring-WS **4.0.x**: the three interface callbacks are abstract. **4.1+**: callbacks are default and **WsConfigurerAdapter** is deprecated for removal.
- **WsConfigurationSupport** is the deeper infrastructure customization path; hooks can be **protected**, unlike **public** on the interface.
- Avoid replacing default resolver/handler lists with custom-only lists. Read API docs carefully when moving off **setCustom...**.
- Preserve contract-first behavior across XSD/WSDL, JAXB, endpoint mapping, Faults, WS-Security, certificates, and compatible clients.

Official version-specific references:

1. [Spring-WS 4.0.x — WsConfigurer Javadoc](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/config/annotation/WsConfigurer.html).
2. [Spring-WS 4.1.1 — WsConfigurer Javadoc](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/config/annotation/WsConfigurer.html).
3. [Spring-WS 4.1.1 — @EnableWs Javadoc](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/config/annotation/EnableWs.html).
4. [Spring-WS 4.1.1 — Deprecated API](https://docs.spring.io/spring-ws/docs/4.1.1/api/deprecated-list.html).
5. [Spring-WS 4.1.1 — DefaultMethodEndpointAdapter Javadoc](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/server/endpoint/adapter/DefaultMethodEndpointAdapter.html).
6. [Spring-WS 4.0.x — WsConfigurationSupport Javadoc](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/config/annotation/WsConfigurationSupport.html).
7. [Spring-WS 5.0.0 — release announcement](https://spring.io/blog/2025/11/18/spring-ws-5-0-0-available-now/).
8. [Spring-WS 5.1.0 — release announcement](https://spring.io/blog/2026/11/19/spring-ws-5-1-0-available-now/).

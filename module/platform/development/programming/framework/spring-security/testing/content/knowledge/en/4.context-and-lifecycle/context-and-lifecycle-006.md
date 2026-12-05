# @SecurityTestExecutionListeners in the Appropriate Scope

When testing a service protected by Spring Security, sometimes you only need to mock a user with `@WithMockUser` and call a business method. You do not need to start an `ApplicationContext`, inject beans, manage transactions, or run other Spring Test listeners. In such lightweight cases, `@SecurityTestExecutionListeners` registers only the security test listeners.

However, this annotation has a very important characteristic: it is designed to **enable only Spring Security's listeners**. Therefore, placing it on a test class that relies on `@SpringBootTest`, `@SpringJUnitConfig`, dependency injection, or test transactions can strip away required default listeners. This lesson belongs to the **Context and Lifecycle** chapter of the **SPRING_SECURITY_TESTING** module, focusing on choosing the right scope, coordinating with `@TestExecutionListeners`, and testing Servlet/Reactive with `spring-security-test`.

## 1. What Is @SecurityTestExecutionListeners?

`@SecurityTestExecutionListeners` lives in package:

~~~java
org.springframework.security.test.context.annotation.SecurityTestExecutionListeners
~~~

It is a type-level annotation with runtime retention and is marked `@Inherited`. It is meta-annotated with `@TestExecutionListeners`. In current Spring Security versions, its semantic equivalent is:

~~~java
@TestExecutionListeners(
    inheritListeners = false,
    listeners = {
        WithSecurityContextTestExecutionListener.class,
        ReactorContextTestExecutionListener.class
    }
)
~~~

These two listeners serve two context models:

| Listener | Role |
| --- | --- |
| `WithSecurityContextTestExecutionListener` | Processes annotations like `@WithMockUser`, `@WithUserDetails`, and custom `@WithSecurityContext` annotations; sets and clears `SecurityContext` for tests |
| `ReactorContextTestExecutionListener` | Supplies security context for reactive method security tests via `ReactiveSecurityContextHolder` |

The annotation has no attributes for adding arbitrary listeners. Its goal is to register **the required security listeners** for a test class that does not need the full set of default Spring TestContext listeners.

In current Spring Security releases, the annotation registers both listeners listed above. Some older versions had a different listener list, so check the Javadoc for your exact version of `spring-security-test`. The `spring-security-test` dependency must also match the application's Spring Security version.

## 2. When Should You Use It?

The ideal fit is a test class that:

- Needs Spring TestContext to receive `TestExecutionListener` callbacks.
- Uses `@WithMockUser`, `@WithAnonymousUser`, `@WithUserDetails`, or custom security annotations.
- Does not need to boot an `ApplicationContext`.
- Does not need `@Autowired`, `@Transactional`, `@Sql`, or other utilities that depend on Spring Test's default listeners.

For example, a simple test class that only verifies that mock authentication is placed on `SecurityContextHolder`:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.annotation.SecurityTestExecutionListeners;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringExtension;

import static org.assertj.core.api.Assertions.assertThat;

@ExtendWith(SpringExtension.class)
@SecurityTestExecutionListeners
class SecurityOnlyTest {

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void securityListenerCreatesAuthentication() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        assertThat(authentication).isNotNull();
        assertThat(authentication.getName()).isEqualTo("lan");
        assertThat(authentication.getAuthorities())
                .extracting("authority")
                .contains("ROLE_READER");
    }
}
~~~

This example uses JUnit Jupiter. `@ExtendWith(SpringExtension.class)` activates Spring TestContext; `@SecurityTestExecutionListeners` configures the security listeners. There is no `@ContextConfiguration` or `@SpringBootTest` because the test does not require creating a Spring application context.

With JUnit 4, the idea is similar using the Spring runner:

~~~java
@RunWith(SpringRunner.class)
@SecurityTestExecutionListeners
public class SecurityOnlyJUnit4Test {
    @Test
    @WithMockUser(username = "lan")
    public void authenticationIsAvailable() {
        // Assert SecurityContextHolder.getContext().getAuthentication()
    }
}
~~~

Do not omit the Spring runner/extension and expect the annotation to run by itself. `@SecurityTestExecutionListeners` declares listener configuration; it does not turn a plain JUnit test into a Spring TestContext test.

## 3. Why Can This Annotation Break Tests That Need an ApplicationContext?

`@SecurityTestExecutionListeners` is defined with `inheritListeners = false` and declares only the security listeners. It does not mean "append security listeners to all default listeners". When Spring TestContext processes this configuration, the specified listener list replaces the default list for that test class.

Default listeners handle tasks such as:

- Preparing and injecting dependencies into the test instance.
- Setting up the request context in web tests.
- Managing test transactions.
- Processing `@Sql`.
- Managing the `ApplicationContext` lifecycle and other Spring Test features.

Therefore, the following example is a misuse when bean injection is needed:

~~~java
@SpringBootTest
@SecurityTestExecutionListeners
class ReportServiceIntegrationTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(username = "lan")
    void readsReport() {
        reportService.readReport();
    }
}
~~~

`@SecurityTestExecutionListeners` can exclude `DependencyInjectionTestExecutionListener` from the class's listener set, causing `@Autowired` not to be processed as expected. Depending on configuration, other Spring Test features may stop working as well.

If the test needs an `ApplicationContext`, use standard Spring Test configuration and keep the default listeners registered:

~~~java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = ReportTestConfig.class)
class ReportServiceIntegrationTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(username = "lan")
    void readsReport() {
        // Spring TestContext injects beans and the security listener processes the annotation.
    }
}
~~~

In Spring Boot applications, `@SpringBootTest`, `@WebMvcTest`, or `@WebFluxTest` already activate the corresponding test infrastructure. Normally there is no need to add `@SecurityTestExecutionListeners` to these test classes.

**Practical rule:** use `@SecurityTestExecutionListeners` for test classes that need only security listener support; keep the default listener configuration for tests involving contexts, DI, transactions, SQL, or web test infrastructure.

## 4. Distinguishing from @TestExecutionListeners

The two annotations look similar in name but serve different purposes:

| Annotation | Purpose | How it works |
| --- | --- | --- |
| `@SecurityTestExecutionListeners` | Enables only Spring Security Test's security listeners | Meta-annotated with `@TestExecutionListeners` and configures a dedicated listener list |
| `@TestExecutionListeners` | Customizes Spring TestContext's listener list | Can replace default listeners or merge custom listeners with defaults |

If a test class has its own listener (such as an audit or fixture-preparation listener) and still needs the default listeners, use `mergeMode = MERGE_WITH_DEFAULTS`:

~~~java
import org.springframework.test.context.TestExecutionListeners;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = ReportTestConfig.class)
@TestExecutionListeners(
    listeners = AuditTestExecutionListener.class,
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS
)
class ReportWithAuditListenerTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void customAndDefaultListenersAreAvailable() {
        reportService.readReport();
    }
}
~~~

In the example, `AuditTestExecutionListener` is an application-defined listener. `MERGE_WITH_DEFAULTS` instructs Spring TestContext to combine the declared listener with the discovered default list, which includes Spring Security Test's listeners when the corresponding dependency and setup are present.

If you set `mergeMode = REPLACE_DEFAULTS`, you intentionally replace the default list. When doing so, you become responsible for listing every required listener, including listeners for injection, transactions, context, and security. This is an advanced configuration; use it only with a clear reason and after verifying the entire test lifecycle.

Do not add `@SecurityTestExecutionListeners` while expecting `MERGE_WITH_DEFAULTS` to apply automatically: the specialized annotation already carries its own `@TestExecutionListeners` configuration. When you need to add application listeners, use `@TestExecutionListeners` with the appropriate merge mode.

## 5. When @SpringBootTest or @SpringJUnitConfig Is Already Used

For tests requiring Spring beans, you typically do not need the specialized annotation. Spring Security Test automatically integrates its listeners into the Spring TestContext infrastructure. Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ReportServiceSecurityTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(username = "lan", authorities = "report:read")
    void authenticatedReaderCanRead() {
        assertThat(reportService.readReport()).isNotBlank();
    }
}
~~~

This example assumes the application has a `ReportService` bean and a properly configured `readReport()` method. The listener creates authentication before the test method runs. Spring Boot test infrastructure still needs the default listeners to inject `ReportService` and manage the context.

If the test uses `@ContextConfiguration` or `@SpringJUnitConfig`, the same applies. Keep the default listeners unless you are intentionally replacing the entire TestContext infrastructure.

## 6. Impact on Servlet and MockMvc

`@SecurityTestExecutionListeners` does not configure `MockMvc`, does not create a `SecurityFilterChain`, and does not install filters on requests. It only registers the security test listeners. To test Servlet HTTP behavior, the application still needs a Spring MVC context and Spring Security integrated into `MockMvc`.

Spring Boot example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ReportHttpSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void readerCanReadReports() throws Exception {
        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "mai", roles = "GUEST")
    void guestCannotReadReports() throws Exception {
        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isForbidden());
    }
}
~~~

This snippet requires imports for `MockMvc`, `get`, `status`, `@AutoConfigureMockMvc`, and an application with a `/api/reports` endpoint requiring `ROLE_READER`. `@SpringBootTest` and `@AutoConfigureMockMvc` provide the web test infrastructure; do not add `@SecurityTestExecutionListeners` to this class.

When building `MockMvc` manually from a `WebApplicationContext`, use `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build()` to integrate the filter chain. If security filters are omitted, a successful request does not prove HTTP authentication/authorization rules ran.

Identities supplied by `@WithMockUser` are test data. They help verify authorization policies, but do not prove real verification of passwords, JWT signatures, OAuth2 authorization codes, or OIDC ID tokens. For mocked JWT/OAuth2/OIDC, use the appropriate request post-processors such as `jwt()`, `oauth2Login()`, or `oidcLogin()` when testing authorization. To verify real authentication processing, pass requests through the real authentication components.

## 7. Reactive: What Role Does the Second Listener Play?

In current Spring Security versions, `@SecurityTestExecutionListeners` registers `ReactorContextTestExecutionListener` alongside `WithSecurityContextTestExecutionListener`. The Reactive listener populates the test security context into `ReactiveSecurityContextHolder` for reactive method security tests.

Example of a test without an `ApplicationContext` that only checks Reactor Context:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.test.context.annotation.SecurityTestExecutionListeners;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringExtension;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@ExtendWith(SpringExtension.class)
@SecurityTestExecutionListeners
class ReactiveSecurityOnlyTest {

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void reactiveContextContainsAuthentication() {
        Mono<String> username = ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication().getName());

        StepVerifier.create(username)
                .expectNext("lan")
                .verifyComplete();
    }
}
~~~

Running this example requires compatible Reactor Core, Reactor Test, JUnit Jupiter, Spring Test, and Spring Security Test dependencies. The Reactive listener supplies context to the test pipeline; it does not configure a WebFlux server or `WebTestClient`.

For Reactive HTTP testing, use `WebTestClient` and the appropriate Spring Security WebFlux configuration. The `mockUser()` configurer supplies a user for a specific Reactive request:

~~~java
webTestClient.mutateWith(mockUser("lan").roles("READER"))
        .get().uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

In WebFlux tests with `@WebFluxTest` or `@SpringBootTest`, keep the default listeners so Spring initializes the context, injects beans, and configures web test support. Do not use `@SecurityTestExecutionListeners` as a substitute for that infrastructure.

If you are only testing reactive method security without needing a Spring application context, the specialized annotation can be a good choice because current versions include the Reactor listener. On older versions, verify the API/Javadoc and which listeners are actually registered.

## 8. Class Scope, Superclasses, and Inheritance

`@SecurityTestExecutionListeners` is a type-level annotation marked `@Inherited`. Consequently, think carefully about where you place it:

- Place it on a small, standalone test class that only needs security listeners.
- Avoid placing it on a shared base test class used by both context-free unit tests and integration tests requiring DI or transactions.
- When a subclass adds needs that depend on default Spring Test behavior, verify which listeners the subclass actually receives; do not assume the specialized annotation merely adds security listeners.
- If a project has multiple test groups with different infrastructure needs, separating test classes by scope is usually clearer than configuring listeners on one shared base class for all tests.

The `inheritListeners = false` attribute in the annotation's meta-configuration indicates that the listener list is intentionally scoped and is not meant to inherit additional custom listeners from superclasses. That is why caution is needed when placing the annotation on a test class hierarchy.

## 9. Decision Table

| Test context | Should you use `@SecurityTestExecutionListeners`? | Recommended configuration |
| --- | --- | --- |
| JUnit Jupiter + SpringExtension, only reading `SecurityContextHolder` from `@WithMockUser`, no beans needed | **Yes** | `@ExtendWith(SpringExtension.class)` + `@SecurityTestExecutionListeners` |
| Reactive method security test without needing an ApplicationContext | **Possible** | Ensure your version's annotation registers `ReactorContextTestExecutionListener` |
| `@SpringBootTest` with `@Autowired` services/repositories | **No** | Use Spring TestContext default listeners |
| `@WebMvcTest`/`@WebFluxTest` needing controllers, filters, WebTestClient | **No** | Keep test slice and default listeners |
| `@Transactional` or `@Sql` | **No** | Keep default transaction/SQL listeners |
| Custom listener present and default listeners still needed | **Do not use the specialized annotation** | `@TestExecutionListeners(mergeMode = MERGE_WITH_DEFAULTS)` |
| Intentionally replacing all default listeners | Only when you understand the full consequences | Explicitly list all needed listeners; verify DI, context, transactions, and security |
| HTTP requests sent to a real server over a network port | **Not solved by this annotation** | Send credentials/token/cookie in the request and test the server |

## 10. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `@Autowired` becomes `null` after adding `@SecurityTestExecutionListeners` | Default dependency injection listener was replaced | Remove the specialized annotation from integration tests; use default listeners |
| `@Transactional` stops rolling back as before | Transaction listener is no longer in the list | Use `MERGE_WITH_DEFAULTS` or configure the transaction listener properly |
| `@WithMockUser` has no effect | SpringExtension/runner is not running or security listener is not registered | Check Spring TestContext and the `spring-security-test` dependency |
| Reactive method security test has no principal | Missing `ReactorContextTestExecutionListener` or older annotation version does not register it | Check version-specific Javadoc; configure the Reactive listener appropriately |
| `MockMvc` request remains unprotected | Only test listeners were registered; security filters were not integrated | Use `springSecurity()` or appropriate Boot auto-configuration |
| `@TestExecutionListeners` drops security listeners | Custom list replaced the defaults | Use `MERGE_WITH_DEFAULTS` or explicitly include the needed listeners |
| Subclass test behaves differently from superclass | Type-level annotation and listener inheritance affect test scope | Inspect which class declares the annotation and the active listeners |

An important principle: **test listeners and security filters are two separate infrastructure layers**. `@SecurityTestExecutionListeners` does not replace `SecurityFilterChain`, does not install filters on `MockMvc`, and does not turn a simple unit test into a real HTTP test.

## 11. Practice Exercise

Create three separate test classes to compare scopes:

1. **Security-only:** use `@ExtendWith(SpringExtension.class)` and `@SecurityTestExecutionListeners`. Use `@WithMockUser` and verify `SecurityContextHolder` has the expected username/authority.
2. **Integration:** use `@SpringBootTest` with an `@Autowired` service protected by `@PreAuthorize`. Do not add `@SecurityTestExecutionListeners`; test an authorized user and a denied user.
3. **Custom listener:** declare an audit `TestExecutionListener`, use `MERGE_WITH_DEFAULTS`, and verify both the audit listener and security listener run.
4. **Reactive security-only:** use `@SecurityTestExecutionListeners` to verify `ReactiveSecurityContextHolder` inside a pipeline with `StepVerifier`.
5. **Web test:** use `MockMvc` and `WebTestClient` with real security configuration; distinguish results produced by the test listener supplying context from results produced by the filter chain processing requests.

After the exercise, make sure you can explain three things: which listeners the annotation registers, why it can drop default listeners, and why it does not replace HTTP security configuration. Those are the criteria for choosing the right scope.

## References

- [Spring Security — Testing Method Security and Security Test Setup](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security API — SecurityTestExecutionListeners](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/annotation/SecurityTestExecutionListeners.html)
- [Spring Framework — @TestExecutionListeners](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tel-config.html)
- [Spring Security API — WithSecurityContextTestExecutionListener](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithSecurityContextTestExecutionListener.html)
- [Spring Security API — ReactorContextTestExecutionListener](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/ReactorContextTestExecutionListener.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)

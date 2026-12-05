# Distinguishing Servlet vs. Reactive Static Imports

When writing Spring Security tests in Java, several calls look very similar yet belong to **two different API sets**. For Servlet/MVC applications, helpers like **user()**, **jwt()**, and **csrf()** are typically statically imported from **SecurityMockMvcRequestPostProcessors**. For Reactive/WebFlux applications, the corresponding helpers are typically **mockUser()**, **mockJwt()**, and **csrf()** from **SecurityMockServerConfigurers**.

If you choose the wrong import, your IDE may auto-import the class from the other stack; the code may fail to compile due to mismatched return types, or the test may be set up with the wrong client/filter chain. This lesson helps you identify **which class owns each static method**, understand request-type differences, and write tests aligned with the actual stack.

This lesson belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The module verifies authentication, authorization, and HTTP protection using **spring-security-test** on **Servlet** and **Reactive** applications, using **MockMvc**, **WebTestClient**, **@WithMockUser**, **SecurityContext**, mocked JWT/OAuth2/OIDC, along with allowed or denied test cases.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain static imports in Java and distinguish them from regular class imports.
2. Recall the exact packages containing Spring Security Test's Servlet helpers and Reactive helpers.
3. Distinguish **user()** from **mockUser()**, **jwt()** from **mockJwt()**, as well as the two **springSecurity()** methods that share the same name yet differ in class and configurer type.
4. Choose the right request builders, response matchers, and security configurers for **MockMvc** or **WebTestClient**.
5. Diagnose errors caused by IDE cross-stack auto-imports, missing dependencies, or test clients not integrated with the security chain.

## 2. What Is a Static Import?

Java static import lets you invoke a **static method** or **static field** directly by member name without prefixing the class name.

Without static import:

~~~java
MockMvc mvc = ...;

mvc.perform(
    MockMvcRequestBuilders.get("/api/reports")
        .with(SecurityMockMvcRequestPostProcessors.user("lan").roles("ADMIN"))
).andExpect(
    MockMvcResultMatchers.status().isOk()
);
~~~

With static import:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mvc.perform(get("/api/reports").with(user("lan").roles("ADMIN")))
   .andExpect(status().isOk());
~~~

Static import only shortens **how names are invoked**. It does not convert a Servlet request into a Reactive request, does not automatically add filters to a client, and does not change how the application authenticates. The method's return type still belongs to its original API.

### 2.1. Regular Import vs. Static Import

| Syntax | Used To | Example |
|---|---|---|
| **import org.springframework.test.web.servlet.MockMvc;** | Refer to the **MockMvc** class name in code | **MockMvc mvc;** |
| **import static ...SecurityMockMvcRequestPostProcessors.user;** | Call the static method **user()** directly | **.with(user("lan"))** |
| **import static ...SecurityMockServerConfigurers.mockUser;** | Call the static method **mockUser()** directly | **.mutateWith(mockUser())** |
| **import static ...SecurityMockMvcResultMatchers.authenticated;** | Call a static result matcher | **.andExpect(authenticated())** |

A static import must specify **the class containing the member**, not just the package. An IDE may suggest multiple methods with the same name; inspect the full import line to tell which stack the API belongs to.

## 3. Quick Reference Table: Servlet vs. Reactive

This is the most important table in this lesson:

| Intent | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Class containing request/security mutators | **org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors** | **org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers** |
| Create a mocked per-request user | **user("lan")** | **mockUser("lan")** |
| Create a mocked JWT | **jwt()** | **mockJwt()** |
| Create a mocked opaque token | **opaqueToken()** | **mockOpaqueToken()** |
| Create a mocked OAuth2 Login | **oauth2Login()** | **mockOAuth2Login()** |
| Create a mocked OIDC Login | **oidcLogin()** | **mockOidcLogin()** |
| Create a mocked OAuth2 authorized client | **oauth2Client()** | **mockOAuth2Client()** |
| Attach a CSRF token | **csrf()** | **csrf()** |
| Integrate Spring Security into the client | **SecurityMockMvcConfigurers.springSecurity()** | **SecurityMockServerConfigurers.springSecurity()** |
| HTTP test client | **MockMvc** | **WebTestClient** |
| Attach helper to request | **.with(user(...))** | **.mutateWith(mockUser(...))** |
| Send request | **mvc.perform(get(...))** | **client.get().uri(...).exchange()** |
| Assert status | **.andExpect(status().isOk())** | **.expectStatus().isOk()** |

**Common pitfall:** **csrf()** and **springSecurity()** have the same name in both stacks, yet they are declared in **two different classes** and return types tailored to two different clients. Servlet's **user()/jwt()** and Reactive's **mockUser()/mockJwt()** also have different method names.

## 4. Servlet: Static Imports for MockMvc

### 4.1. Classes to Remember

For Spring MVC/Servlet, common helpers come from:

~~~java
org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors
org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers
org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers
~~~

| Class | Typical Static Methods | Purpose |
|---|---|---|
| **SecurityMockMvcRequestPostProcessors** | **user()**, **anonymous()**, **authentication()**, **csrf()**, **jwt()**, **opaqueToken()**, **oauth2Login()**, **oidcLogin()**, **oauth2Client()** | Attach authentication, principal, token, or CSRF to a Servlet request |
| **SecurityMockMvcConfigurers** | **springSecurity()** | Integrate Spring Security with **MockMvc** when building the client from a web context |
| **SecurityMockMvcResultMatchers** | **authenticated()**, **unauthenticated()** | Verify authentication status in MockMvc results |

Example explicit static imports:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

The **get()**, **post()**, and **status()** lines do **not** come from Spring Security Test: they belong to Spring Framework MockMvc. Distinguishing their origin avoids accidentally importing a security helper for a request builder or vice versa.

### 4.2. User and CSRF Example with MockMvc

Assume endpoint **GET /api/admin/reports** requires **ROLE_ADMIN**, endpoint **POST /api/admin/reports** requires the same role, and CSRF is enabled. **mvc** is already initialized with the security filter chain:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AdminMvcSecurityTest {
    @Autowired
    private MockMvc mvc;

    @Test
    void userWithoutAdminRoleIsDenied() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("lan").roles("USER")))
           .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadAndWriteWithCsrf() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("minh").roles("ADMIN")))
           .andExpect(status().isOk());

        mvc.perform(post("/api/admin/reports")
                .with(user("minh").roles("ADMIN"))
                .with(csrf()))
           .andExpect(status().isCreated());
    }
}
~~~

Here **post()** must be statically imported from **org.springframework.test.web.servlet.request.MockMvcRequestBuilders**, the same class as **get()**. There is no request builder class named **SecurityMockMvcRequestBuilders** in this example; request builders belong to Spring Framework MockMvc.

**csrf()** returns a **RequestPostProcessor** to attach a token to the Servlet request. You can create an invalid token with **csrf().useInvalidToken()**, or place the token in a header with **csrf().asHeader()** if you want to verify how the application handles those token forms. Status **201** in the example depends on the controller; replace it with the actual status returned by your endpoint.

### 4.3. JWT Example with MockMvc

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void scopeIsRequired() throws Exception {
    mvc.perform(get("/api/export")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.export"))))
       .andExpect(status().isOk());
}
~~~

**jwt()** belongs to **SecurityMockMvcRequestPostProcessors**. It builds a mocked JWT authentication to test authorization; this test does not check signatures, issuer, audience, expiration, or JWK connectivity of a real token.

## 5. Reactive: Static Imports for WebTestClient

### 5.1. The Class Owning the Mutators

For Spring WebFlux, the primary class is:

~~~java
org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers
~~~

Typical static methods:

| Static Method | Purpose |
|---|---|
| **springSecurity()** | Integrate Spring Security into **WebTestClient.Builder** |
| **mockUser()**, **mockUser("lan")** | Attach a mocked user to **ServerWebExchange** |
| **mockJwt()** | Create a mocked JWT authentication |
| **mockOpaqueToken()** | Create a mocked opaque token authentication |
| **mockOAuth2Login()** | Create a mocked OAuth2 Login authentication |
| **mockOidcLogin()** | Create a mocked OIDC Login authentication |
| **mockOAuth2Client()** | Create a mocked OAuth2 authorized client in the session |
| **csrf()** | Attach a CSRF token to the Reactive exchange |

Common static imports:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
~~~

Here you do **not** import **SecurityMockMvcRequestPostProcessors**, even though some helper names look similar. These methods return mutators/configurers for **WebTestClient** and **ServerWebExchange**, not a **RequestPostProcessor** for **MockHttpServletRequest**.

### 5.2. User and JWT Example with WebTestClient

Assume **client** is configured with the application's **SecurityWebFilterChain**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveSecurityTest {
    @Autowired
    private WebTestClient client;

    @Test
    void ordinaryUserCannotReadAdminEndpoint() {
        client.mutateWith(mockUser("lan").roles("USER"))
              .get().uri("/api/admin/reports")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void jwtWithExportScopeCanExport() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.export")))
              .get().uri("/api/export")
              .exchange()
              .expectStatus().isOk();
    }
}
~~~

Unlike Servlet, **mockUser()**/**mockJwt()** are applied via **.mutateWith(...)** on the client, then the request is constructed with **.get()**/**.post()**, the URI is specified via **.uri(...)**, and execution occurs with **.exchange()**.

### 5.3. Configuring WebTestClient with the Security Chain

~~~java
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
~~~

**springSecurity()** here is statically imported from **SecurityMockServerConfigurers**. The method shares the same name as Servlet's, yet returns a **MockServerConfigurer** tailored for WebFlux. If using Boot auto-configuration to inject **WebTestClient**, verify that the test configuration actually includes the security chain; do not mechanically re-apply the configurer.

### 5.4. CSRF Example with WebTestClient

Reactive also has a static **csrf()** method, but it comes from **SecurityMockServerConfigurers** and is applied with **mutateWith()**:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

client.mutateWith(csrf())
      .post()
      .uri("/login")
      .exchange()
      .expectStatus().isOk();
~~~

This example illustrates attaching a valid token; the success status depends on the endpoint. Do not use Servlet's **.with(csrf())** with `WebTestClient`.

## 6. Same Names, Different Return Types

Several helper names are identical across both stacks. **Never assume identical names mean identical APIs**:

| Helper | Servlet Return Type / Affected Object | Reactive Return Type / Affected Object |
|---|---|---|
| **csrf()** | **CsrfRequestPostProcessor**, affects **MockHttpServletRequest** | **CsrfMutator**, affects **ServerWebExchange** |
| **springSecurity()** | **MockMvcConfigurer**, configures MockMvc | **MockServerConfigurer**, configures WebTestClient |
| **user(...) / mockUser(...)** | **RequestPostProcessor**, creates authentication for request | **UserExchangeMutator**, creates principal for exchange |
| **jwt() / mockJwt()** | **JwtRequestPostProcessor** | **JwtMutator** |
| **opaqueToken() / mockOpaqueToken()** | **OpaqueTokenRequestPostProcessor** | **OpaqueTokenMutator** |
| **oauth2Login() / mockOAuth2Login()** | **OAuth2LoginRequestPostProcessor** | **OAuth2LoginMutator** |
| **oidcLogin() / mockOidcLogin()** | **OidcLoginRequestPostProcessor** | **OidcLoginMutator** |

The difference is immediately observable at the call site:

- Servlet: **mvc.perform(request.with(user("lan")))**
- Reactive: **client.mutateWith(mockUser("lan")).get().uri("/...").exchange()**

These are two distinct request models. Servlet uses **MockHttpServletRequest** and **RequestPostProcessor**; Reactive uses **ServerWebExchange** and **WebTestClientConfigurer**/mutators. The IDE cannot automatically convert one type into the other simply by changing a static import.

## 7. Request Builders and Response Matchers Do Not Belong to Security Helpers

This is a common reason learners import the wrong package.

### 7.1. Servlet: Builders and Matchers from Spring Framework

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
~~~

The methods **get()**, **post()**, **status()**, and **content()** come from **Spring Framework MockMvc**. Security helpers such as **user()**, **csrf()**, and **jwt()** come from **Spring Security Test**.

Authentication can be verified with:

~~~java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;

mvc.perform(get("/api/profile").with(user("lan")))
   .andExpect(authenticated());
~~~

### 7.2. Reactive: Client and Expectations Are Instance APIs

With **WebTestClient**, there are normally no static imports for **get()** or **status()** like in MockMvc:

~~~java
client.get()
      .uri("/api/profile")
      .exchange()
      .expectStatus().isOk()
      .expectBody(String.class).isNotEmpty();
~~~

The methods **get()**, **uri()**, **exchange()**, **expectStatus()**, and **expectBody()** are instance methods on the client/result spec. Security helpers are statically imported from **SecurityMockServerConfigurers** and attached via **mutateWith(...)**.

## 8. Shared Annotation `@WithMockUser`, Not a Static Import

Another difference to remember: **@WithMockUser** is **not a static method**. It is a regular class import:

~~~java
import org.springframework.security.test.context.support.WithMockUser;
~~~

The annotation can be used in tests integrated with Spring TestContext for both stacks when the corresponding security test mechanism is active:

~~~java
@Test
@WithMockUser(username = "lan", roles = "ADMIN")
void authenticatedUserCanAccess() {
    // Security Test listener sets up SecurityContext for the test.
}
~~~

If you want to attach an identity per request, Servlet typically uses **user()**; Reactive uses **mockUser()**. Do not statically import the annotation or search for **WithMockUser.withMockUser()**.

## 9. Complete Example: Comparing the Two Import Sets

### 9.1. Servlet / MockMvc Import Set

~~~java
// Spring Security Test: request post-processors and MockMvc configurer
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;

// Spring Framework: request builders and response matchers
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

Usage in tests:

~~~java
mvc.perform(get("/api/reports").with(user("lan").roles("ANALYST")))
   .andExpect(status().isOk());

mvc.perform(post("/api/reports")
        .with(user("minh").roles("ADMIN"))
        .with(csrf()))
   .andExpect(status().isCreated());

mvc.perform(get("/api/export")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.export"))))
   .andExpect(status().isOk());
~~~

### 9.2. Reactive / WebTestClient Import Set

~~~java
// Spring Security Test: WebTestClient configurers/mutators
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

// Spring Framework: WebTestClient is a client instance
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;
~~~

Usage in tests:

~~~java
client.mutateWith(mockUser("lan").roles("ANALYST"))
      .get().uri("/api/reports")
      .exchange()
      .expectStatus().isOk();

client.mutateWith(mockUser("minh").roles("ADMIN"))
      .mutateWith(csrf())
      .post().uri("/api/reports")
      .exchange()
      .expectStatus().isCreated();

client.mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.export")))
      .get().uri("/api/export")
      .exchange()
      .expectStatus().isOk();
~~~

The examples assume the security chain has matching policies and the controller returns **201** on creation. With Reactive, the CSRF mutator is applied via **mutateWith(csrf())** on `WebTestClient`. Check the syntax for your Security version if working on an older line.

## 10. Common Import Errors and Fixes

| Error or Symptom | Common Cause | How to Fix |
|---|---|---|
| **user()** missing from imported class | Mistakenly imported **SecurityMockServerConfigurers** (Reactive) or wrong package | MVC uses **SecurityMockMvcRequestPostProcessors.user**; WebFlux uses **SecurityMockServerConfigurers.mockUser** |
| **mockUser()** does not exist | Imported the Servlet class or using an API from the wrong stack | Choose Reactive **SecurityMockServerConfigurers** and check version |
| **jwt()** fails to compile in WebFlux | Using the Servlet **jwt()** helper | Reactive uses **mockJwt()** |
| **mockJwt()** fails to compile in MVC | Using the Reactive helper | Servlet uses **jwt()** |
| **csrf()** has incompatible type for **.with(...)** | Picked the Reactive CSRF mutator for MockMvc | Use **SecurityMockMvcRequestPostProcessors.csrf()** |
| **springSecurity()** returns incompatible type for builder | Static import with the same name from the other stack's class | MVC: **SecurityMockMvcConfigurers**; WebFlux: **SecurityMockServerConfigurers** |
| **get()** fails to compile in MockMvc | Wrong request builder imported or missing static import | Use **MockMvcRequestBuilders.get** from Spring Framework |
| **status()** not found in WebTestClient | Trying to use a MockMvc matcher | Use the instance chain **.expectStatus().isOk()** |
| IDE auto-imports class from wrong package | Multiple similar classes/methods on the classpath | Delete the wrong import, type the right FQCN, or use explicit imports |
| Package **org.springframework.security.test...** not found | Missing **spring-security-test**/test starter or version mismatch | Check the test classpath and dependency management |

### 10.1. Verifying Imports in the IDE

When the IDE auto-adds an import:

1. Place the cursor on the method name **user**, **jwt**, **csrf**, or **springSecurity**.
2. Use *Go to Declaration* or *Quick Documentation*.
3. Read the **fully qualified class name** and return type.
4. Compare with the client stack: **MockMvc** or **WebTestClient**.
5. If the import is wrong, delete the import line and add the right class/method via controlled autocomplete.

Do not resolve errors with wildcard imports from both packages:

~~~java
// Discouraged: obscures where helpers come from
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*;
~~~

Using explicit imports lets reviewers immediately see which stack's API the test uses.

### 10.2. Checking Dependencies When a Package Does Not Exist

Maven:

~~~bash
./mvnw dependency:tree -Dscope=test
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
~~~

Ensure **spring-security-test** belongs to the same version line as Spring Security runtime. With Spring Boot, prefer letting the BOM manage it. Do not pin a different major version of Spring Security Test solely to get a method or class seen in a newer example.

## 11. Static Imports in Kotlin

The **static** keyword belongs to Java syntax. Kotlin imports top-level/static members using normal **import** syntax, for example:

~~~kotlin
import org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser
~~~

Then call **mockUser()** in Kotlin tests per the appropriate API. Do not copy Java's **import static ...** lines verbatim into **.kt** files.

## 12. Quick Selection Table by Question

| You Are Writing... | Look for Static Import... | Combine With... |
|---|---|---|
| Servlet, attach user to request | **SecurityMockMvcRequestPostProcessors.user** | **MockMvc.perform(...).with(...)** |
| Servlet, mock JWT | **SecurityMockMvcRequestPostProcessors.jwt** | **MockMvc** |
| Servlet, CSRF | **SecurityMockMvcRequestPostProcessors.csrf** | **MockMvc** |
| Servlet, wire security filter | **SecurityMockMvcConfigurers.springSecurity** | **MockMvcBuilders.webAppContextSetup** |
| Servlet, verify authenticated | **SecurityMockMvcResultMatchers.authenticated** | **MockMvc.andExpect(...)** |
| Reactive, attach user to exchange | **SecurityMockServerConfigurers.mockUser** | **WebTestClient.mutateWith(...)** |
| Reactive, mock JWT | **SecurityMockServerConfigurers.mockJwt** | **WebTestClient** |
| Reactive, CSRF | **SecurityMockServerConfigurers.csrf** | **WebTestClient** |
| Reactive, wire security chain | **SecurityMockServerConfigurers.springSecurity** | **WebTestClient.Builder.apply(...)** |

## 13. Practice Exercise

An application has three endpoints:

- **GET /api/reports**: requires role **ANALYST**.
- **POST /api/reports**: requires role **ADMIN** and CSRF when policy applies.
- **GET /api/export**: requires authority **SCOPE_reports.export**.

Write two independent test classes:

**Servlet / MockMvc Class**

1. Statically import **user()**, **jwt()**, and **csrf()** from **SecurityMockMvcRequestPostProcessors**.
2. Statically import **springSecurity()** from **SecurityMockMvcConfigurers**.
3. Statically import **get()**, **post()**, and **status()** from Spring Framework MockMvc.
4. Test a user lacking the role, a user with the right role, a POST request without/with CSRF, and a JWT lacking/having the scope.

**Reactive / WebTestClient Class**

1. Statically import **mockUser()**, **mockJwt()**, **csrf()**, and **springSecurity()** from **SecurityMockServerConfigurers**.
2. Initialize the client with **bindToApplicationContext(...).apply(springSecurity())** or equivalent auto-configuration.
3. Test role, scope, and CSRF according to the actual policy.
4. Review all imports, explain the return type of each helper, and explain why they cannot replace the helpers in the Servlet class.

**Passing criteria:** each test class compiles with appropriate dependencies, runs through the right security chain, and includes both allowed and denied cases; the learner can explain why **user()** differs from **mockUser()** even though both create a mocked principal.

## 14. Official References

- [Spring Security — Servlet MockMvc Request Post-Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html): **user()**, **csrf()**, **jwt()**, **opaqueToken()**, OAuth2/OIDC.
- [Spring Security — Servlet MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): **SecurityMockMvcConfigurers.springSecurity()**.
- [Spring Security — Reactive Test Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): **mockUser()**, annotations, and **mutateWith**.
- [Spring Security — Reactive Test CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): **csrf()** for **WebTestClient**.
- [Spring Security — Reactive Test Web Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): **SecurityMockServerConfigurers.springSecurity()**.
- [Javadoc — SecurityMockMvcRequestPostProcessors](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html): Servlet API and return types.
- [Javadoc — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html): Reactive API and mutator types.
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html) and [WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): request builders, clients, and response assertions.

> Before copying a static import, confirm **the application's stack**, **the client in use**, **the class owning the method**, and **the `spring-security-test` version**. These four pieces of information prevent cross-stack import mistakes between Servlet and Reactive.

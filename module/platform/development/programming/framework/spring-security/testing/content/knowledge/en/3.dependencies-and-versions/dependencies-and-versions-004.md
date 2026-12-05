# Choosing Documentation by Spring Boot, Spring Framework, and Spring Security

When writing security tests, learners often search for `@WithMockUser`, `MockMvc`, `WebTestClient`, or `jwt()` and copy the first example that appears. That approach easily goes wrong because Spring has **multiple distinct documentation sets**: Spring Boot governs how the application and test context are constructed; Spring Framework provides the HTTP/testing infrastructure; Spring Security defines authentication, authorization, filters, and the mocking utilities in `spring-security-test`. Each documentation set also has its own **version**.

This lesson belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The goal of the module is to verify real authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** and **Reactive**, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, as well as permitted and denied test cases.

This lesson focuses on the question: **which documentation set, at which version, should you open to solve the exact issue in your current test?** We will go from the project's actual versions to the right documentation paths and stack-appropriate examples.

## 1. Learning Outcomes

After studying this lesson, you will be able to:

1. Distinguish the documentation scopes of **Spring Boot**, **Spring Framework**, **Spring Security**, and **JUnit/Gradle/Maven**.
2. Identify the Spring Boot, Spring Framework, and Spring Security lines, as well as the **actual resolved versions in the test classpath**.
3. Select documentation by **Servlet/MVC** or **Reactive/WebFlux** and by authentication style (session, JWT Resource Server, OAuth2 Login, OIDC).
4. Cross-check API examples, packages, imports, and dependencies against the **matching version line**, especially when moving from Boot 3.x to Boot 4.x.
5. Evaluate the scope limits of a test example: does it check an authorization rule, an HTTP filter, token validation, or an entire login flow?

## 2. Three Spring Documentation Sets Solve Three Layers of Problems

First, identify **which component owns the API**. That is the fastest way to pick the right documentation.

| Documentation Set | What Does It Explain? | Keywords/APIs to Look Up Here | Usually Needed When |
|---|---|---|---|
| **Spring Boot Reference** | Starters, auto-configuration, test slices, creating `ApplicationContext`, and configuring `@SpringBootTest` | `spring-boot-starter-test`, `@WebMvcTest`, `@WebFluxTest`, `@AutoConfigureMockMvc`, `@AutoConfigureWebTestClient` | Setting up a Spring Boot test and determining which beans/filters are loaded |
| **Spring Framework Reference** | Spring TestContext, JUnit Jupiter extension, `MockMvc`, `WebTestClient`, ways to construct HTTP test clients | `SpringExtension`, `MockMvcBuilders`, `WebTestClient.bindToApplicationContext`, `WebApplicationContext` | Understanding the test context, request/response flow, or Servlet/Reactive simulation |
| **Spring Security Reference** | Authentication, authorization, filter chains, method security, CSRF, JWT/OAuth2/OIDC, and test helpers | `@WithMockUser`, `@WithSecurityContext`, `springSecurity()`, `user()`, `csrf()`, `jwt()`, `mockJwt()`, `oidcLogin()` | Creating mocked identities/authorities and verifying HTTP security |
| **API Javadoc** of each project | Exact method signatures, packages, parameters, and return types for a release | FQCN, overloaded methods, Javadoc `Since`/`Deprecated` | A documentation example fails to compile or an API changes upon version upgrade |
| **JUnit, Maven, Gradle Reference** | Test discovery/execution and dependency resolution | `@Test`, `useJUnitPlatform()`, Maven Surefire, dependency tree | Tests are not discovered or versions are mixed on the classpath |

Distinguishing examples:

- `@WithMockUser` belongs to **Spring Security Test**, so look in the *Testing* section of Spring Security.
- `MockMvc.perform(...).andExpect(...)` belongs to **Spring Framework Test**, so look in the *MockMvc* section of Spring Framework.
- `@AutoConfigureMockMvc` belongs to **Spring Boot Test**, so look in Boot's *Testing Spring Boot Applications* section.
- How `@Test` executes depends on **JUnit Jupiter**; how Gradle/Maven runs it belongs to the **build tool**.
- How `SecurityFilterChain` or `SecurityWebFilterChain` is applied belongs to **Spring Security runtime**, so read the corresponding Servlet or Reactive section.

Each question typically needs **one primary reference and one supporting reference**. For instance, "`@WithMockUser` has no effect in `MockMvc`" requires reading both the **Spring Security Test + MockMvc** integration guide and how Boot builds the **web test context**.

## 3. Choose by Your Project's Version, Not the "latest" Label

`docs.spring.io` pages without a specific version typically display the current documentation of the site's default line. If your project still runs on an older line, reading the current documentation can cause mismatches in **starters**, **annotation imports**, **API methods**, and **auto-configuration behavior**.

### 3.1. Identifying Version Families

| Project in Use | Corresponding Spring Framework | Corresponding Spring Security | Documentation Set to Prioritize |
|---|---|---|---|
| **Spring Boot 3.x** | **6.x** | **6.x** | Boot 3.x + Framework 6.x + Security 6.x |
| **Spring Boot 4.x** | **7.x** | **7.x** | Boot 4.x + Framework 7.x + Security 7.x |
| **Without Spring Boot** | Chosen by project | Chosen by project, must be compatible with Framework | Reference + Javadoc of each resolved version |

The table shows **major-level compatible lines**. Do not extrapolate backward that every Framework 6.x release works cleanly with every Security 6.x release: each concrete version must be verified via dependency management, release notes, and compatibility requirements.

Common pairings: Boot **3.5.x** pairs with the Framework **6.2.x** and Security **6.5.x** ecosystem; Boot **4.0.x** pairs with Framework **7.0.x** and Security **7.0.x**. **Actual patch versions should not be guessed from this table**; inspect the parent/BOM and dependency resolution in your build.

### 3.2. Decision Flow When Searching Documentation

```mermaid
flowchart TD
    A[Read project version and dependency tree] --> B{Using Spring Boot?}
    B -- Yes --> C[Open Spring Boot Reference for exact Boot line]
    B -- No --> D[Open Spring Framework + Spring Security matching actual BOM]
    C --> E[Identify MVC/Servlet vs. WebFlux/Reactive]
    D --> E
    E --> F{Which API is blocking you?}
    F -- Boot test annotation/starter --> G[Boot Testing + Javadoc]
    F -- TestContext, MockMvc, WebTestClient --> H[Framework Testing + Javadoc]
    F -- Authentication, CSRF, JWT, OAuth2 --> I[Security Servlet/Reactive + Javadoc]
    G --> J[Cross-check imports, versions, and real tests]
    H --> J
    I --> J
```

**Do not pick the first search result** if that page states Spring Security 7.x while your project classpath is on 6.x. Use the **version selector** on the documentation page and verify the heading/URL after switching versions.

## 4. Determining Exact Versions from Maven or Gradle

To pick the right documentation, distinguish three facts: the Boot version requested by the project; the Framework/Security versions managed by the BOM; and **the versions actually resolved on the test classpath**.

### 4.1. Maven

In `pom.xml`, the project may inherit from the Spring Boot parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
</parent>
```

This is an **illustrative example**, not a recommendation to use exact version `3.5.0`. If the project uses its own parent, it can import `spring-boot-dependencies` in `dependencyManagement` without a direct Boot parent.

To confirm the effective configuration, use:

```bash
# View the effective POM, including parent, dependencyManagement, and plugins
./mvnw help:effective-pom

# View dependencies in the test scope
./mvnw dependency:tree -Dscope=test

# Run the test suite
./mvnw test
```

On Windows, the wrapper is typically `.\mvnw.cmd`. In the output, look for `spring-security-core`, `spring-security-web`, `spring-security-config`, `spring-security-test`, `spring-test`, and OAuth2 modules if present.

If Maven manages `spring-security-test` properly, the selected version should be consistent with `spring-security-core/web/config` entering the test classpath. For plain framework projects without Boot, inspect the `spring-framework-bom` and `spring-security-bom` BOMs.

### 4.2. Gradle

In `build.gradle.kts`, plugins may declare the Spring Boot version:

```kotlin
plugins {
    id("org.springframework.boot") version "3.5.0"
    id("io.spring.dependency-management") version "1.1.7"
    java
}
```

These values are only **structural illustrations**, not a requirement that every project pick those exact versions. Another build might use Gradle `platform("org.springframework.boot:spring-boot-dependencies:...")`, a version catalog, or a convention plugin to control dependencies.

Inspect the effective classpath:

```bash
# Application runtime
./gradlew dependencies --configuration runtimeClasspath

# Test suite runtime
./gradlew dependencies --configuration testRuntimeClasspath

# Reason Gradle selected a library version
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-core --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-test --configuration testRuntimeClasspath
```

The `dependencyInsight` output shows which dependency requested which version, how constraints/BOMs were applied, and what version Gradle ultimately selected. **The `->` marker in dependency reports usually indicates a requested version was replaced by the resolved version**. Therefore, a dependency that appears declared as `6.x` in a build file may run as `7.x` if governed by another dependency constraint.

### 4.3. Version Sheet for Selecting Documentation

Before reading docs, jot down a quick summary:

```text
Application       : Spring Boot 3.5.x
Web stack         : Spring MVC / Servlet
Spring Framework  : spring-test 6.2.x (resolved)
Spring Security   : spring-security-test 6.5.x (resolved)
HTTP test client  : MockMvc
Security style    : HTTP Basic + roles, CSRF on state-changing requests
Documentation set : Boot 3.5 / Framework 6.2 / Security 6.5
```

The `x` placeholders represent patch versions that **must be filled in from the actual build**. For a Reactive environment, change the stack to `Spring WebFlux / Reactive`, the client to `WebTestClient`, and consult the **Reactive** section of Spring Security.

## 5. Picking the Exact Spring Documentation URLs

The URLs below point to **versioned documentation sets**, without implying you must always use those exact example versions.

### 5.1. Spring Boot Reference

| Application Line | Reference Document | What to Read |
|---|---|---|
| Boot 3.5 | [Spring Boot 3.5 — Testing](https://docs.spring.io/spring-boot/3.5/reference/testing/index.html) | `spring-boot-starter-test`, TestContext, and test utilities |
| Boot 3.5 | [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html) | `@SpringBootTest`, `@WebMvcTest`, `@AutoConfigureMockMvc`, mock/real server |
| Boot 4.0 | [Spring Boot 4.0 — Testing](https://docs.spring.io/spring-boot/4.0/reference/testing/index.html) | New test starters, stack-specific test modules |
| Boot 4.0 | [Spring Boot 4.0 — Build Systems](https://docs.spring.io/spring-boot/4.0/reference/using/build-systems.html) | Starters and dependency management |
| Any matching line | Spring Boot release notes / migration guide on the [Spring Boot documentation page](https://docs.spring.io/spring-boot/) | Starter changes, package names, removed APIs |

When a project is on Boot 3.3 or 3.4, **choose that exact Boot line via the version selector** instead of sticking to Boot 3.5 examples. If a specific section path from an older line was renamed, start from that line's home page and search by feature name.

### 5.2. Spring Framework Reference

| Framework Line | Document | What to Look For |
|---|---|---|
| Framework 6.2 | [Testing — Framework 6.2](https://docs.spring.io/spring-framework/reference/6.2/testing.html) | TestContext, JUnit Jupiter, `MockMvc`, `WebTestClient` |
| Framework 7.0 | [Testing — Framework 7.0](https://docs.spring.io/spring-framework/reference/7.0/testing.html) | Framework 7 testing APIs, including newer clients |
| Line used by project | [Spring Framework API](https://docs.spring.io/spring-framework/docs/) | Javadoc for `org.springframework.test.*`, `org.springframework.web.*` |

In the Framework Reference, distinguish **MockMvc** (simulating the MVC pipeline), **WebTestClient** (client API used for Reactive or attached to a server/test adapter), and other HTTP test clients introduced in newer Frameworks. The existence of a new client in Framework 7 docs **does not prove** a Framework 6 project has the same API.

### 5.3. Spring Security Reference

| Security Line | Document | Scope |
|---|---|---|
| Security 6.5 | [Servlet Test — MockMvc setup](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/setup.html) | Applying `springSecurity()` to `MockMvc` |
| Security 6.5 | [Servlet Test — Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/authentication.html) | `user()`, `@WithMockUser`, `SecurityContext` |
| Security 6.5 | [Method Security Test](https://docs.spring.io/spring-security/reference/6.5/servlet/test/method.html) | `@WithMockUser` on test methods |
| Security 7.0 | [Reactive Test — WebTestClient setup](https://docs.spring.io/spring-security/reference/7.0/reactive/test/web/setup.html) | `springSecurity()` with reactive client |
| Security 7.0 | [Reactive Test — Authentication](https://docs.spring.io/spring-security/reference/7.0/reactive/test/web/authentication.html) | `@WithMockUser` and `mockUser()` on WebFlux |
| Any matching line | [Spring Security Reference](https://docs.spring.io/spring-security/reference/) | Version selector, Servlet/Reactive sections, JWT, OAuth2, CSRF |

Security pages may display a banner such as **"latest stable version"** differing from the version you are viewing. That banner only points to a newer release, **not a command to upgrade all dependencies in your project**. If your classpath is still `6.5.x`, continue using the 6.5 docs to understand existing APIs.

## 6. Choosing Documentation by Real-World Scenario

An effective lookup strategy starts from **the concrete question** rather than the library name.

| Situation Encountered | Primary Documentation to Open | Additional Documentation When Needed |
|---|---|---|
| Unsure where to declare `spring-security-test` | Version-matched Boot Testing / Build Systems | Security Getting Started and Maven/Gradle docs |
| `@WithMockUser` does not grant authorities | Security Test → Method/Authentication | Framework TestContext if test listeners/context are not running |
| `MockMvc` always returns `200` on a protected endpoint | Security Servlet Test → MockMvc setup | Boot `@AutoConfigureMockMvc`, `@WebMvcTest` |
| `POST` returns `403` despite the right role | Security Servlet Test → CSRF | Runtime Security → CSRF, exception handling |
| `jwt()` has authorities yet test returns `403` | Security Servlet Test → OAuth2 / JWT | Runtime Resource Server → JwtAuthenticationConverter |
| `mockJwt()` has no effect in `WebTestClient` | Security Reactive Test → WebTestClient setup | Framework WebTestClient, Boot WebFlux test |
| `@WebMvcTest` does not load needed beans or filters | Boot Testing → Test Slices | Framework TestContext and Security filter configuration |
| OAuth2 Login/OIDC principal is missing claims | Security Servlet/Reactive Test → OAuth2 Login / OIDC | Security Runtime → OAuth2 Client/OIDC |
| Test API fails to compile after Boot upgrade | Boot migration and versioned Java API | Version-matched Spring Framework/Security Javadoc |
| Tests are not discovered by JUnit | JUnit Platform/Jupiter | Gradle Testing or Maven Surefire |

Note: **an HTTP status alone does not indicate the full cause**. In an application with form login, an anonymous request may receive a `302` redirect; with HTTP Basic/Bearer, it typically receives `401`; a logged-in principal lacking an authority or a request with an invalid CSRF token may receive `403`. To confirm the logic, read the **authorization/exception handling/CSRF** docs of Security runtime as well.

## 7. Example 1: Looking Up Docs to Test Spring MVC with MockMvc

Suppose a Boot 3.5.x, Spring MVC, and Spring Security application requires:

- `GET /api/reports`: requires `ROLE_ADMIN`.
- `POST /api/reports`: requires `ROLE_ADMIN` and a CSRF token if CSRF applies to that request.
- Security configuration matching the application's authentication entry point.

**Step 1 — Boot:** look up `@SpringBootTest`, `@AutoConfigureMockMvc`, and `@WebMvcTest` in [Testing Spring Boot Applications 3.5](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html). Here you need to know whether the test loads **the whole application** or **a web slice**; a web slice may omit beans or configurations you assumed were loaded.

**Step 2 — Framework:** look up `MockMvc` in Framework 6.2's Testing documentation: how requests travel through the Spring MVC test pipeline, how controllers are invoked, and how assertions inspect status/body.

**Step 3 — Security:** look up `@WithMockUser`, `csrf()`, and [MockMvc Security setup 6.5](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/setup.html). When building `MockMvc` manually from `WebApplicationContext`, `.apply(springSecurity())` may be required to bring the filter chain into the test.

The illustration below uses Boot **3.x** imports and assumes the real context contains `SecurityFilterChain`, the controller, and the policies above:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportAuthorizationTest {

    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(roles = "USER")
    void normalUserCannotRead() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanRead() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void writeRequiresCsrf() throws Exception {
        mvc.perform(post("/api/reports"))
           .andExpect(status().isForbidden());
        mvc.perform(post("/api/reports").with(csrf()))
           .andExpect(status().isCreated());
    }
}
```

`isCreated()` assumes the controller returns HTTP `201` when creating a resource. If application logic returns `200` or `204`, adjust the assertion accordingly. The missing-CSRF case is only meaningful when Security on that endpoint actually enforces CSRF checks; if a stateless API intentionally disables CSRF, that expectation does not fit.

**Check when copying code:** the `@AutoConfigureMockMvc` import belongs to Boot, `MockMvc` belongs to Framework, `@WithMockUser` and `csrf()` belong to Security, and `@Test` belongs to JUnit. Searching **only** the Spring Security API docs will not fix package errors on Boot annotations.

## 8. Example 2: Looking Up Docs to Test Spring WebFlux with WebTestClient

Suppose an application uses **WebFlux** and Resource Server endpoints require the `SCOPE_reports.read` authority. The lookup flow is:

1. **Version-matched Boot:** how to use `@WebFluxTest`, `@AutoConfigureWebTestClient`, or `@SpringBootTest` to set up the client and context.
2. **Version-matched Framework:** how to bind `WebTestClient` to an `ApplicationContext` using `bindToApplicationContext`, and assertions on `exchange()`.
3. **Security → Reactive Test:** how `mockJwt()` attaches authentication to a reactive request, as well as configuring `springSecurity()` on the client.
4. **Security → Reactive Resource Server:** how JWT scopes map to `GrantedAuthority`, and the role of `SecurityWebFilterChain` and `ReactiveJwtDecoder`.

When manually building a client against a context with a reactive security chain, configuration typically follows this pattern:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

Example test with a client bound to WebFlux Security:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

class ReportScopeTest {
    private WebTestClient client; // Initialized via context + springSecurity() as above.

    @Test
    void wrongScopeIsDenied() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_other")))
              .get().uri("/api/reports")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void rightScopeIsAllowed() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")))
              .get().uri("/api/reports")
              .exchange()
              .expectStatus().isOk();
    }
}
```

The snippet is an **illustrative test fragment**; `client` must be initialized before running, and the endpoint is assumed to have scope-based authorization configured. Boot auto-configuration can be used to supply the corresponding `WebTestClient`; when using Boot 4.x, check **annotation packages and the WebFlux test starter in Boot 4 docs**, rather than copying Boot 3.x imports.

**Important limitation:** `mockJwt()` mocks an already-authenticated identity; it does not test JWK, signature, `iss`, `aud`, or expiration through a real decoder. If the requirement is "are real tokens accepted?", look up **Resource Server JWT validation** and write a separate integration test with `Authorization: Bearer ...`.

## 9. Avoid Confusing Servlet with Reactive Just Because APIs Look Similar

Spring Security clearly separates two security execution stacks:

| Question | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Security chain | `SecurityFilterChain`, Servlet filters | `SecurityWebFilterChain`, WebFilters |
| Typical test request | `MockMvc` | `WebTestClient` |
| Manual test security wiring | `MockMvcBuilders...apply(springSecurity())` | `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` |
| Per-request user attachment | `user("linh")` in MockMvc `.with(...)` | `mockUser("linh")` in `mutateWith(...)` |
| Mock JWT attachment | `jwt()` in MockMvc `.with(...)` | `mockJwt()` in WebTestClient `mutateWith(...)` |
| SecurityContext | Tied to Servlet/`SecurityContextHolder` mechanism | Propagated via **Reactor Context** for Reactive pipelines |
| Where to look | **Servlet → Testing** | **Reactive → Testing** |

`WebTestClient` can also be used against Servlet applications via an adapter or by sending HTTP requests to a running server. Therefore, determine the stack from **the application and its security chain**, not solely from the client class imported by the test.

If both MVC and WebFlux are present in a Spring Boot application, the default configuration may prioritize **MVC**. Version-matched Boot documentation explains how the web application type is detected. Choose Reactive documentation only when the app truly runs Reactive.

## 10. Choosing JWT/OAuth2/OIDC Documentation by the Question Being Tested

In the Spring Security Reference, **Resource Server**, **OAuth2 Client/OAuth2 Login**, and **OIDC Login** differ in protocol and data model:

| Need | Look Up in Security Runtime | Look Up in Security Test | What Does the Mock Test Verify? |
|---|---|---|---|
| Resource Server endpoint accepting JWT | OAuth2 Resource Server → JWT | Servlet `jwt()` or Reactive `mockJwt()` | Authorization based on the supplied `JwtAuthenticationToken` / authorities |
| Resource Server endpoint accepting opaque token | OAuth2 Resource Server → Opaque Token | `opaqueToken()` / `mockOpaqueToken()` | Authorization based on mocked token authentication |
| Application using OAuth2 Login | OAuth2 Client → Login | `oauth2Login()` / `mockOAuth2Login()` | Authorization handling with a mocked logged-in principal |
| Application using OIDC Login | OAuth2 Login / OIDC | `oidcLogin()` / `mockOidcLogin()` | Authorities and claims of a mocked logged-in OIDC principal |
| Need to verify signature, issuer, audience, JWKS | JWT decoder/validation, Resource Server setup | Integration test with decoder/validator | Real tokens validated against authentication policy |

A good question for locating docs is: **"Do I want to test authorization decisions after an identity is already authenticated, or do I want to test the identity authentication step itself?"** For the first goal, Spring Security test helpers are usually sufficient. For the second goal, use the runtime documentation and write tests routing requests through the corresponding decoder/authentication provider.

When reading `@WithMockUser(roles = "ADMIN")` examples, remember that role `ADMIN` normally produces authority `ROLE_ADMIN`. If the policy uses `hasAuthority("ADMIN")` or scope `SCOPE_reports.read`, configure `authorities` directly with the exact string the security rule expects. Check the **Authorization** section of the same Security version for exact matching rules.

## 11. Reading Javadoc When the Guide Page Is Not Enough

The Reference guide shows **concepts and usage flows**; Javadoc shows **exact API declarations**. When sample code fails to compile, follow these steps in order:

1. Identify the **FQCN (fully qualified class name)** of the class/annotation in use, such as `org.springframework.security.test.context.support.WithMockUser`.
2. Find the artifact owning that class, e.g., `spring-security-test`; check the artifact's version on the test classpath.
3. Open **version-matched Javadoc** to verify method overloads, parameters, packages, `@Deprecated` APIs, or `Since` notes.
4. Compare imports in the Reference example with the actual imports suggested by your IDE.
5. If the class belongs to Boot auto-configuration, open **Boot Javadoc**, even when the test class is testing Spring Security.

For example, `Cannot resolve symbol AutoConfigureMockMvc` after upgrading Boot may result from **test modules or packages having moved**. Adding an older version of `spring-boot-test-autoconfigure` just to restore imports can create version conflicts. Look up the annotation in the version-matched Boot Testing/Javadoc and use the proper test starter.

Similarly, do not add `spring-security-test` 7.x to a Security 6.x app just because a newer Spring Security example has a method you are looking for. Check the migration guide and your application version's support level first.

## 12. When Upgrading Boot 3.x to 4.x, What Should You Read First?

A version upgrade can change **artifacts/starters**, **annotation packages**, **default behaviors**, **deprecated/removed APIs**, and **JDK version requirements**. Your documentation reading flow should be:

```mermaid
flowchart TD
    A[Current Boot version: 3.x] --> B[Boot 4.x Release Notes and Migration Guide]
    B --> C[Boot 4 Testing / Build Systems]
    C --> D[Framework 7 Testing + Security 7 Testing]
    D --> E[Cross-check starters and imports in code]
    E --> F[Resolved dependency tree]
    F --> G[Re-run authorization/CSRF/JWT tests]
```

### 12.1. Typical Differences

| Aspect | Boot 3.x Perspective | How to Verify on Boot 4.x |
|---|---|---|
| MVC starter | Typically `spring-boot-starter-web` | Look up the new `spring-boot-starter-webmvc` starter in Boot 4 Build Systems |
| MVC testing | `spring-boot-starter-test` combined with web dependency | Look up `spring-boot-starter-webmvc-test` |
| Security testing | Add `org.springframework.security:spring-security-test` | Look up starter `spring-boot-starter-security-test` |
| WebFlux testing | Boot + WebFlux + `spring-security-test` | Look up `spring-boot-starter-webflux-test` and Security test starter |
| Test annotations | Imports in Boot 3 package `org.springframework.boot.test.autoconfigure...` | Check Boot 4's dedicated test packages |
| Framework/Security | Framework 6 / Security 6 line | Framework 7 / Security 7 line; choose corresponding docs and Javadoc |
| Security rules | FilterChain/authority config in the project | Read Security's migration guide and verify actual rules |

Not every test has to change: many APIs like `@WithMockUser`, `csrf()`, and `jwt()` retain similar semantics across lines. However, **identical API names do not guarantee identical imports and surrounding configuration**.

### 12.2. Two Common Documentation Lookup Mistakes

**Case A — Example from Security 7.0 on a Security 6.5 project**

A developer copies new syntax and the compiler reports a missing method. The fix is to check the `spring-security-test` **6.5.x** Javadoc and find the supported equivalent API. If the feature exists only in 7.x, plan an upgrade of the entire stack per release/migration notes; do not fix it by pinning the test dependency alone.

**Case B — Boot 3.x example when the project has upgraded to Boot 4.0**

Classes may keep the same names while starters or packages have changed. The fix is to open **Boot 4.0 Testing** and **Boot 4.0 Javadoc** first to locate the class in the right module. Only then verify Security 7.0 integration with Framework 7.0.

## 13. Verifying the Reliability of Guides Found on the Web

Not every article about Spring Security Testing is wrong, but suitability depends on **context**. Before applying a snippet, evaluate these points:

| Sign in the Tutorial | Question to Ask |
|---|---|
| Uses `@RunWith(SpringRunner.class)` | Is this an old JUnit 4 article? Is the project already using JUnit Jupiter `@Test` and `SpringExtension`? |
| Uses `WebSecurityConfigurerAdapter` | Is this Security config from older lines, no longer suitable for the current project? |
| Configures only `MockMvcBuilders.standaloneSetup(...)` | Does the test actually wire the Spring Security filter chain? |
| Claims `@WithMockUser` alone verifies successful login | Does the annotation test real passwords/sessions/tokens? |
| Assumes every anonymous request returns `401` | Does the app use form login and return `302`? |
| Assumes every `POST` with a role succeeds | Is CSRF enabled for the endpoint? |
| Uses `jwt()` and concludes the JWT signature is valid | Does the test go through a decoder and validator? |
| Omits Boot/Security versions | Do the APIs and dependencies in the article match the project? |
| Shows only IDE screenshots without imports or build files | Can you identify which artifact/version owns the classes? |

**Source priority order:** (1) dependency resolution and configuration of **your own project**, (2) **version-matched Reference/Javadoc** from Spring, (3) release notes/migration guides for version changes, (4) external tutorials for ideas. When conflicts arise, use official version-matched documentation and test inside your project to arbitrate.

## 14. Practice: Building a "Documentation Map" for a Security Test Suite

Suppose the task is to write tests for a report management service with three endpoint types:

- `GET /api/reports` requires role `ANALYST`.
- `POST /api/reports` requires role `ADMIN` and enforces CSRF when applicable.
- `GET /api/export` on a Resource Server requires `SCOPE_reports.export`.

Fill in the table below from your project's build. Do not fill in `latest`:

| Item to Identify | Actual Value to Find | Documentation Set to Open |
|---|---|---|
| Spring Boot version | Actual parent, plugin, or BOM | Matching-line Boot Testing |
| Spring Framework version | `spring-test`, `spring-webmvc`, or `spring-webflux` | Matching-line Framework Testing |
| Spring Security version | `spring-security-core`, `spring-security-web`, `spring-security-test` | Matching-line Security Testing |
| Web application type | MVC/Servlet or WebFlux/Reactive | Boot web stack + Framework web testing |
| Security chain | `SecurityFilterChain` or `SecurityWebFilterChain` | Security Servlet or Reactive |
| Authentication | Basic/form login, JWT Resource Server, OAuth2/OIDC | Security runtime + Security Test for the same area |
| Test runner | JUnit Jupiter, Maven/Gradle | JUnit + build tool reference |

Then perform the following steps:

1. Find the right API to mock a principal with `ROLE_ANALYST` and a principal lacking permissions; write **allowed** and **denied** tests.
2. Look up CSRF under **Servlet/Reactive** matching the stack; write `POST` tests with and without CSRF if required by application policy.
3. Look up `jwt()` or `mockJwt()` matching the stack; write tests with and without `SCOPE_reports.export`.
4. Note beside each test the documentation used: *Boot Testing*, *Framework MockMvc/WebTestClient*, *Security Servlet/Reactive Test*, or *Security Resource Server*.
5. Finally, describe **what the test does not verify**, such as password login, JWT signatures, OAuth2 authorization code redirects, or protocols with an Identity Provider.

**Completion criteria:** the learner states the actual resolved dependency versions, selects documentation pages from the matching version line, uses appropriate imports/APIs, and proves tests execute through the corresponding security chain.

## 15. Versioned References

The links below are official entry points; switch to your project's actual version line using the selector on the documentation page.

### Spring Boot

- [Spring Boot 3.5 — Testing](https://docs.spring.io/spring-boot/3.5/reference/testing/index.html) and [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).
- [Spring Boot 4.0 — Testing](https://docs.spring.io/spring-boot/4.0/reference/testing/index.html) and [Build Systems](https://docs.spring.io/spring-boot/4.0/reference/using/build-systems.html).

### Spring Framework

- [Spring Framework 6.2 — Testing](https://docs.spring.io/spring-framework/reference/6.2/testing.html).
- [Spring Framework 7.0 — Testing](https://docs.spring.io/spring-framework/reference/7.0/testing.html).

### Spring Security

- [Spring Security 6.5 — MockMvc security setup](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/setup.html).
- [Spring Security 6.5 — Running a Test as a User](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/authentication.html).
- [Spring Security 7.0 — WebTestClient security setup](https://docs.spring.io/spring-security/reference/7.0/reactive/test/web/setup.html).
- [Spring Security 7.0 — Reactive authentication tests](https://docs.spring.io/spring-security/reference/7.0/reactive/test/web/authentication.html).
- [Spring Security Reference — current version and version selector](https://docs.spring.io/spring-security/reference/).

### Build Tools and JUnit

- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html).
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html).
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/).

> When answering "Which documentation is right?", base your decision on **the artifacts on the classpath**, **the actual version line**, **the MVC/Servlet or WebFlux/Reactive stack**, and **what needs to be tested**. These four facts determine which `spring-security-test` examples are eligible to apply.

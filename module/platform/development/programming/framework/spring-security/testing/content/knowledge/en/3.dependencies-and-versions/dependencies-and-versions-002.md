# Declaring Test Dependencies with Maven or Gradle

A Spring Security test usually starts in `pom.xml`, `build.gradle`, or `build.gradle.kts`: the dependencies must be sufficient to **run JUnit**, **create Spring's HTTP environment**, and **simulate Spring Security identities/authorities**. Declaring the wrong scope or mixing Spring versions easily leads to compilation errors, class loading failures, or tests that run without actually verifying the intended security chain.

This lesson belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The practical goal of this module is to verify authentication, authorization, and HTTP protection on **Servlet (Spring MVC)** and **Reactive (Spring WebFlux)** using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC utilities.

> **Guiding principle:** choose **the Spring Boot line in use**, determine whether the application is **MVC or WebFlux**, add the corresponding **application starter** and **test dependencies**, and then let dependency management align versions. The examples below are declaration snippets **within a Spring Boot project that already has an appropriate parent or plugin/BOM**; they are not complete standalone build files.

## 1. What Should You Be Able to Do After This Lesson?

- Add the right test dependencies for Spring Boot 3.x and 4.x applications using Maven or Gradle.
- Distinguish `implementation`/`compile` from `testImplementation`/`test`, as well as `testRuntimeOnly` when needed.
- Prepare the classpath for `@WithMockUser`, `MockMvc`, `WebTestClient`, `csrf()`, `jwt()`, `mockJwt()`, and OAuth2/OIDC scenarios.
- Run tests via JUnit Platform using Maven Surefire or the Gradle Test task.
- Inspect the dependency tree and identify missing libraries or incompatible versions.

## 2. From Test Goal to Maven Coordinates

Key dependencies to recognize:

| Purpose | Maven `groupId:artifactId` | Recommended Scope |
|---|---|---|
| MVC application with Spring Boot 3.x | `org.springframework.boot:spring-boot-starter-web` | Application runtime (`implementation`) |
| MVC application with Spring Boot 4.x | `org.springframework.boot:spring-boot-starter-webmvc` | Application runtime |
| WebFlux application | `org.springframework.boot:spring-boot-starter-webflux` | Application runtime |
| Standard Spring Security configuration and runtime | `org.springframework.boot:spring-boot-starter-security` | Application runtime |
| Common testing: Spring Test, JUnit Jupiter, AssertJ, Mockito… | `org.springframework.boot:spring-boot-starter-test` | Test |
| Spring Security test API (Boot 3.x) | `org.springframework.security:spring-security-test` | Test |
| Boot 4.x Security test starter | `org.springframework.boot:spring-boot-starter-security-test` | Test |
| Boot 4.x MVC test starter | `org.springframework.boot:spring-boot-starter-webmvc-test` | Test |
| Boot 4.x WebFlux test starter | `org.springframework.boot:spring-boot-starter-webflux-test` | Test |
| OAuth2 Resource Server in application | Boot 3.x: `spring-boot-starter-oauth2-resource-server`; Boot 4.x: `spring-boot-starter-security-oauth2-resource-server` | Application runtime if actually using Resource Server |
| OAuth2 Client/OIDC Login in application | Boot 3.x: `spring-boot-starter-oauth2-client`; Boot 4.x: `spring-boot-starter-security-oauth2-client` | Application runtime if actually using login/client |

**Why are both a web starter and a security starter needed?** The web starter provides HTTP handling infrastructure; the security starter brings in the application's security configuration. Test dependencies provide tools to drive and assert their behavior. Adding `spring-security-test` alone without configuring the application's security chain **does not** turn every test request into a protected request.

### 2.1. Recognizing `spring-test` and `spring-security-test`

`spring-test` belongs to Spring Framework and contains TestContext, `MockMvc`, and `WebTestClient`. `spring-security-test` belongs to Spring Security and contains `@WithMockUser`, `SecurityMockMvcRequestPostProcessors.user()`, `csrf()`, `jwt()`, as well as Reactive configurers/mutators such as `mockJwt()`. JUnit Platform/Jupiter executes tests and reports results; Mockito creates mocks for Java objects. They work together but **do not replace one another**.

In Spring Boot 3.x, the standard approach is `spring-boot-starter-test` **and** `spring-security-test`. Moving to Spring Boot 4.x, the Boot ecosystem introduces dedicated test starters, including `spring-boot-starter-security-test`, `spring-boot-starter-webmvc-test`, and `spring-boot-starter-webflux-test`.

## 3. Spring Boot 3.x with Maven

Consider a REST application built with **Spring MVC + Spring Security**, already configured with a Boot 3.x `spring-boot-starter-parent` (or importing the corresponding BOM and build plugin configuration). In `pom.xml`, add:

```xml
<dependencies>
    <!-- Run Spring MVC and the application's Servlet endpoints -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <!-- Filter chain, authentication and authorization configuration -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <!-- JUnit Jupiter, Spring TestContext, MockMvc, assertions, Mockito... -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- @WithMockUser, csrf(), jwt(), springSecurity()... -->
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

**Why omit `<version>` on each dependency?** `spring-boot-starter-parent` or the `spring-boot-dependencies` BOM manages compatible versions of Framework, Security, JUnit, and related modules. The Boot version should be pinned in one place; manually adding a `spring-test` or `spring-security-test` version from a different line can make the classpath inconsistent.

If the application is **Reactive**, replace the `spring-boot-starter-web` dependency with:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

Keep `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`. When you want to test `Mono`/`Flux` directly with `StepVerifier`, add the following dependency if not already on the classpath:

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

`WebTestClient` comes from Spring Test; Reactive user/token mocking comes from `spring-security-test`. `reactor-test` is for asserting Reactive signals, not a replacement for security helpers.

## 4. Spring Boot 3.x with Gradle

For a Gradle Groovy DSL project (`build.gradle`) already using the Spring Boot 3.x plugin and dependency management configuration:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'

    // Ensure JUnit Platform launcher is on the test runtime classpath if needed.
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

If using Gradle Kotlin DSL (`build.gradle.kts`), the same configuration is written as:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

For WebFlux, in either snippet above **replace** the web dependency with `spring-boot-starter-webflux`. If using `StepVerifier`, add `testImplementation 'io.projectreactor:reactor-test'` (Groovy) or `testImplementation("io.projectreactor:reactor-test")` (Kotlin).

**Do not place `spring-security-test` in `implementation` just to make test code compile.** Code that mocks principals, JWTs, or CSRF belongs only to the test source set; putting the library in `testImplementation` keeps the application artifact lean and cleanly separates production dependencies from test dependencies.

## 5. Spring Boot 4.x: Choosing Test Starters by Stack

Boot 4.x uses Spring Framework 7.x and Spring Security 7.x. Starters are organized more granularly, including dedicated test starters for each area. Therefore, you should not migrate a Boot 3.x configuration directly to 4.x without reviewing starter coordinates and packages containing test annotations.

### 5.1. Maven for Spring MVC + Security on Boot 4.x

In `pom.xml` of a project already using the Boot 4.x parent/BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webmvc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <!-- Common test infrastructure: Spring Boot Test, JUnit, assertions... -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <!-- MVC-specific testing: MockMvc, configuration annotations... -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webmvc-test</artifactId>
        <scope>test</scope>
    </dependency>
    <!-- Security-specific testing: @WithMockUser, csrf(), jwt()... -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Boot's `spring-boot-starter-security-test` does not mean `spring-security-test` has disappeared: that remains the core Spring Security-level library. The starter combines dependencies according to Boot's management mechanism.

With WebFlux, replace `spring-boot-starter-webmvc` and `spring-boot-starter-webmvc-test` with `spring-boot-starter-webflux` and `spring-boot-starter-webflux-test`. In an application using only one web stack, avoid adding both MVC and WebFlux starters as that may cause Boot to select an unexpected application type.

### 5.2. Gradle for Spring MVC + Security on Boot 4.x

Example `build.gradle.kts` for a project already using the Boot 4.x plugin and corresponding dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webmvc")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-starter-webmvc-test")
    testImplementation("org.springframework.boot:spring-boot-starter-security-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

Equivalent Groovy DSL version:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-webmvc-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-security-test'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

With WebFlux, replace exactly the two MVC dependencies with the pair `spring-boot-starter-webflux` and `spring-boot-starter-webflux-test`. If complex Resource Server or OAuth2 Client testing is needed, Boot 4 also provides corresponding specialized test starters; only add the groups that the application's features actually use.

### 5.3. Quick Migration Table from Boot 3.x to Boot 4.x

| Capability | Boot 3.x | Boot 4.x |
|---|---|---|
| Web MVC in application | `spring-boot-starter-web` | `spring-boot-starter-webmvc` |
| WebFlux in application | `spring-boot-starter-webflux` | `spring-boot-starter-webflux` |
| Framework/JUnit/general testing | `spring-boot-starter-test` | `spring-boot-starter-test` |
| Security testing | `org.springframework.security:spring-security-test` | `spring-boot-starter-security-test` |
| Stack-specific MVC testing | Mainly from `spring-boot-starter-test` and web configuration | `spring-boot-starter-webmvc-test` |
| Stack-specific WebFlux testing | Mainly from `spring-boot-starter-test` and web/reactive dependencies | `spring-boot-starter-webflux-test` |

When upgrading, check the **Java imports** of `@WebMvcTest`, `@WebFluxTest`, `@AutoConfigureMockMvc`, and `@AutoConfigureWebTestClient`: Boot 4 moves many test auto-configuration APIs into dedicated modules/packages. Class names may remain the same while import paths change.

## 6. JWT, OAuth2, and OIDC: Declaring Based on Actual Application Capabilities

`spring-security-test`/the Security test starter helps mock tokens or logged-in users. However, if you want the **real application** to run a Resource Server, OAuth2 Login, or OIDC, you must declare the security modules for that path.

### 6.1. Resource Server Validating Bearer JWTs

If a Boot 3.x application has endpoints protected by `oauth2ResourceServer(oauth2 -> oauth2.jwt(...))`, add the corresponding runtime dependency alongside those in section 3 or 4:

```xml
<!-- Spring Boot 3.x -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

In Boot 4.x, the runtime starter coordinates are named under the Security group:

```xml
<!-- Spring Boot 4.x -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security-oauth2-resource-server</artifactId>
</dependency>
```

Corresponding Gradle declarations:

```kotlin
// Boot 3.x
implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

// Boot 4.x: use this line instead of the one above
implementation("org.springframework.boot:spring-boot-starter-security-oauth2-resource-server")
```

There are two distinct testing directions:

- **Policy/authorization test:** use `jwt()` with `MockMvc` or `mockJwt()` with `WebTestClient` to supply a ready-made `JwtAuthenticationToken`; verify `SCOPE_...` authorities and permitted or denied statuses.
- **Token validation/integration test:** send an `Authorization: Bearer ...` header and pass through the decoder, validator, and JWKS/issuer configured for the test environment. Mock JWT helpers **do not** prove signatures, expiration, or audiences are checked properly.

### 6.2. OAuth2 Client / OIDC Login

If the real application acts as an OAuth2 Client or handles OIDC Login:

```groovy
// Boot 3.x
implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'

// Boot 4.x: replace the line above
implementation 'org.springframework.boot:spring-boot-starter-security-oauth2-client'
```

Then use helpers like Servlet `oauth2Login()`/`oidcLogin()` or Reactive `mockOAuth2Login()`/`mockOidcLogin()` from Spring Security Test to check the principal's permissions. That tests the logged-in state; authorization code exchange, ID token validation with the provider, and callback redirects require separate integration tests.

If the project **does not use** JWT, OAuth2, or OIDC, do not add these runtime starters just because tests use `@WithMockUser`.

## 7. When Not Using Spring Boot

A plain Spring Framework project must configure infrastructure and versions more explicitly. The Gradle Kotlin DSL example below shows only **the test dependency section**; it assumes the application already has Spring Context/WebMVC or WebFlux and Spring Security runtime dependencies, along with a BOM/dependency constraints for the chosen versions:

```kotlin
dependencies {
    testImplementation("org.springframework:spring-test")
    testImplementation("org.springframework.security:spring-security-test")

    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")

    // If testing Reactor Publishers with StepVerifier
    testImplementation("io.projectreactor:reactor-test")
}

tasks.test {
    useJUnitPlatform()
}
```

Maven equivalent (when versions are already managed via `dependencyManagement` or an appropriate parent):

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

For Maven without Boot, configure a `maven-surefire-plugin` version that supports JUnit Platform and ensure Spring Web compile/runtime dependencies are present. Do not assume a project is complete simply because the test dependency snippets above have no syntax errors.

## 8. Dependency Scopes: Where to Place Them and Why?

```mermaid
flowchart LR
    A[implementation / Maven compile] --> B[Running application]
    C[testImplementation / Maven test] --> D[Compile & run tests]
    E[testRuntimeOnly] --> D
    A --> D
    D --> F[JUnit + Spring Test + Spring Security Test]
    F --> G[MockMvc / WebTestClient]
    G --> H[Application security filter chain]
```

| Maven | Gradle | Meaning |
|---|---|---|
| Default (`compile`), or appropriate application scope | `implementation` | Libraries needed by the running application; usually visible to tests as well |
| `<scope>test</scope>` | `testImplementation` | Libraries used to compile and run tests, not packaged into the main runtime |
| No direct equivalent scope in the standard Maven model | `testRuntimeOnly` | Needed only when running tests, typically the JUnit Platform launcher |
| `<scope>runtime</scope>` | `runtimeOnly` | Needed only when running the application; not used to declare test helpers |

Distinguish between **test compile classpath** and **test runtime classpath**: missing APIs like `@WithMockUser` at compile time is usually due to an incorrect `testImplementation`; a `ClassNotFoundException` at runtime can occur when a class exists at compile time but is absent at runtime due to exclusions or version conflicts.

## 9. Smoke Tests After Declaring Dependencies

Seeing dependencies in the IDE is not enough. Write a small test to verify JUnit and Spring Security Test are actually in use.

### 9.1. MVC / Servlet — `@WithMockUser` and `MockMvc`

The following Java example applies to a **Boot 3.x** application with endpoint `GET /api/admin/reports` requiring role `ADMIN`, using HTTP Basic/Bearer so anonymous requests receive `401`. `@SpringBootTest` creates the application context; `@AutoConfigureMockMvc` provides `MockMvc` along with the filter chain present in the context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AdminReportSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousIsRejected() throws Exception {
        mvc.perform(get("/api/admin/reports"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "an", roles = "USER")
    void regularUserIsForbidden() throws Exception {
        mvc.perform(get("/api/admin/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "binh", roles = "ADMIN")
    void adminIsAllowed() throws Exception {
        mvc.perform(get("/api/admin/reports"))
           .andExpect(status().isOk());
    }
}
```

When moving to Boot 4.x, use the MVC test starter from section 5 and update the Boot annotation imports to match the package of the version in use. With form login, the anonymous test may receive **`302`** (redirect), so expected statuses must follow the real application configuration. `@WithMockUser` creates a `SecurityContext`; it does not test passwords or login protocols.

If building `MockMvc` manually with `MockMvcBuilders.webAppContextSetup(context)`, integrate Spring Security testing with `.apply(SecurityMockMvcConfigurers.springSecurity())` as appropriate; if using `standaloneSetup(controller)`, security filters do not appear automatically.

### 9.2. WebFlux / Reactive — `WebTestClient` and `mockJwt()`

Example of a WebFlux application with endpoint `GET /api/reports` requiring `SCOPE_reports.read`. When the client is bound to the context and Reactive security chain, you can verify:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@SpringBootTest
@AutoConfigureWebTestClient
class ReportScopeSecurityTest {

    @Autowired
    WebTestClient client;

    @Test
    void missingScopeIsForbidden() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_other")))
              .get().uri("/api/reports")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void validScopeIsAllowed() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")))
              .get().uri("/api/reports")
              .exchange()
              .expectStatus().isOk();
    }
}
```

This assumes Resource Server/Reactive security is configured and the context contains the policy requiring the scope. If configuring `WebTestClient` manually instead of using Boot auto-configuration, you typically need `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).configureClient().build()`. A mock JWT test only checks authorization decisions within the context, not real token verification.

## 10. Running Maven/Gradle and Reading Classpath Errors

### 10.1. Test Execution Commands

From the project root directory:

```bash
# Maven Wrapper, macOS/Linux
./mvnw test

# Gradle Wrapper, macOS/Linux
./gradlew test

# Run only a single test class in Maven
./mvnw -Dtest=AdminReportSecurityTest test

# Run only a single test class in Gradle
./gradlew test --tests "*AdminReportSecurityTest"
```

On Windows PowerShell/CMD, use `.\mvnw.cmd test` and `.\gradlew.bat test` (or `.\gradlew test` if the wrapper supports it in the current shell). Wrappers are a simple way to ensure every machine uses the project-specified Maven/Gradle version. When configuring Maven manually outside Boot, choose a Maven Surefire version that supports JUnit Platform; Gradle requires `useJUnitPlatform()` for Jupiter test suites.

### 10.2. Determining Actual Resolved Dependencies

```bash
# Maven: dependency tree for the test classpath
./mvnw dependency:tree -Dscope=test

# Gradle: components present when running tests
./gradlew dependencies --configuration testRuntimeClasspath

# Gradle: inspect why a library version was chosen
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath

./gradlew dependencyInsight --dependency spring-test --configuration testRuntimeClasspath
```

These commands help locate duplicate versions, excluded libraries, or omitted starters. With Maven, `help:effective-pom` also helps inspect the parent, dependency management, and plugins. With Gradle, also check the version catalog and any BOMs/platforms applied if versions are not visible directly in `build.gradle`.

### 10.3. Typical Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `package org.springframework.security.test... does not exist` | Spring Security Test is missing from the **test compile classpath** | Boot 3.x: `spring-security-test`; Boot 4.x: Security test starter; dependency scope |
| `package org.springframework.test.web.servlet... does not exist` | Missing `spring-test`/MVC test support | Test starter and MVC test starter matching the Boot line |
| Cannot find `@AutoConfigureMockMvc` after upgrade | Boot module/package organization changed | Update the webmvc test starter and corresponding Java imports |
| `No tests found` / JUnit does not discover tests | Missing Jupiter engine/launcher, wrong `@Test` used, JUnit Platform not enabled | `spring-boot-starter-test`, `useJUnitPlatform()`, Surefire, and `org.junit.jupiter.api.Test` import |
| `NoClassDefFoundError` or `NoSuchMethodError` | Mixed Framework/Security versions or missing runtime library | Dependency tree, BOM/parent, dependency exclusions |
| Anonymous receives `200` unexpectedly | Security chain is not participating in the test or policy permits the endpoint | Filter setup, security configuration loaded in the slice |
| Anonymous receives `302` instead of `401` | Form login/redirect configuration | Authentication entry point and actual HTTP response |
| `POST` receives `403` despite sufficient role | CSRF is still enabled or authority is incorrect | Write valid/invalid `csrf()` token cases and verify role mapping |
| `jwt()` test passes but real token is rejected | Mock bypasses JWT verification | Add tests using a real decoder/JWK/issuer/audience or dedicated test components |

## 11. Project Adoption Checklist

Before considering dependency configuration complete, ask yourself:

1. Is the project using **Spring Boot 3.x or 4.x**? If not using Boot, are compatible BOM/versions in place?
2. Does the application run **MVC/Servlet** or **WebFlux/Reactive**? Do the app/test starters match the same stack?
3. Do the security runtime libraries match the goal (`SecurityFilterChain`, `SecurityWebFilterChain`, Resource Server, or OAuth2 Client)?
4. Is `spring-security-test` or the Security test starter on the **test** classpath, and can JUnit Platform/Jupiter execute?
5. Does `MockMvc` or `WebTestClient` actually pass through the intended security filter chain rather than invoking handlers directly?
6. Does the test suite cover **sufficiently authorized**, **insufficiently authorized**, and **unauthenticated** users? For `POST` with CSRF, are both valid and invalid token cases present?
7. If using mock JWT/OIDC, is it clearly documented that the test does not verify signatures, issuer, audience, or interaction protocols with the identity provider?

**End-of-lesson exercise:** take an existing Spring Boot project; convert the test configuration from Maven to Gradle or vice versa, keeping one `@WithMockUser` test class and one `jwt()`/`mockJwt()` class if the application uses a Resource Server. Run the tests, compare the dependency trees, and explain why the dependencies must be in `test`/`testImplementation` rather than `implementation`.

## 12. Official References

- [Spring Boot 3.5 — Testing](https://docs.spring.io/spring-boot/3.5/reference/testing/index.html): `spring-boot-starter-test` and common testing infrastructure in the Boot 3.x line.
- [Spring Boot 4 — Testing](https://docs.spring.io/spring-boot/4.0/reference/testing/index.html): dedicated test modules in Boot 4.x.
- [Spring Boot 4 — Build Systems](https://docs.spring.io/spring-boot/4.0/reference/using/build-systems.html): dependency management and list of application/test starters.
- [Spring Security — Project Modules and Dependencies](https://docs.spring.io/spring-security/reference/modules.html): the `spring-security-test` module and related security modules.
- [Spring Security — Servlet Test Support](https://docs.spring.io/spring-security/reference/servlet/test/index.html): `@WithMockUser`, MockMvc security integration, CSRF, JWT.
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `WebTestClient`, `mockUser()`, `mockJwt()`.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html) and [Maven Surefire — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html): running and discovering JUnit tests.

> Examples use hypothetical endpoints and permission policies to illustrate dependency verification. When applying them, adjust to your application's specific endpoints, CSRF configuration, entry points, roles/scopes, and Boot version.

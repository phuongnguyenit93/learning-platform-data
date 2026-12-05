# Aligning Spring Boot, Spring Framework, and Spring Security Test Versions

A Spring Security application can run normally in development, yet after upgrading dependencies, the `MockMvc`/`WebTestClient` test suite starts throwing `NoSuchMethodError`, fails to locate annotations, or exhibits different 401/403 behavior than before. In some cases, tests compile cleanly but bypass security filters, producing "green" results that no longer prove the security policy.

In the **Migration and Upgrades** chapter of the `SPRING_SECURITY_TESTING` module, this lesson explains how to **align Spring Boot, Spring Framework, Spring Security, and `spring-security-test` artifact versions**, and then verify them with authentication, authorization, and real HTTP tests across both Servlet and Reactive stacks.

Core takeaway:

> **Do not pick four version numbers independently and hope they are compatible.** Choose a supported Spring Boot release line, use that line's dependency management/BOM, inspect the actual resolved dependency graph at both runtime and test scope, and rerun critical security policies.

Version numbers shown in this lesson are **placeholders or generational examples**, not a compatibility certification matrix for every release. Before upgrading production, always check the official release notes/migration guides for the exact target version, Java requirements, Gradle/Maven, and third-party libraries.

## 1. Why is version alignment a security requirement?

Spring Security does not operate in isolation. A request flows through multiple layers:

```mermaid
flowchart LR
    T["JUnit / Spring Security Test"]
    S["spring-test / Spring TestContext"]
    W["MockMvc or WebTestClient"]
    B["Spring Boot autoconfiguration"]
    C["Spring Security filter chain"]
    F["Spring Framework MVC / WebFlux"]
    A["Application controller/service"]
    T --> S
    T --> W
    W --> F
    B --> C
    C --> F
    F --> A
```

A single test can simultaneously use:

- `spring-security-test`: `@WithMockUser`, `SecurityMockMvcRequestPostProcessors.jwt()`, `oauth2Login()`, `SecurityMockServerConfigurers.mockJwt()`, and security test matchers and configurers.
- `spring-test`: TestContext, `MockMvc` support, `MockHttpServletRequest`, `WebTestClient` integration, and testing annotations.
- `spring-security-core`, `spring-security-web`, `spring-security-config`, and OAuth2 artifacts: production logic for context, filter chains, authentication, and authorization.
- `spring-webmvc` or `spring-webflux`: the application's actual web runtime.
- `spring-boot-test`, `spring-boot-test-autoconfigure`, `spring-boot-starter-test`: Spring Boot test context bootstrapping and auto-configuration.
- JUnit Jupiter, Mockito, Reactor Test, servlet container/test HTTP client: dependencies used per test type.

When the classpath mixes incompatible generations, tests may fail immediately during context startup. Worse, a configuration or API change can cause a test **to stop traversing the boundary the author thinks it is testing**.

For example, a controller returning 200 in a test annotated with `@AutoConfigureMockMvc(addFilters = false)` does not prove the URL is actually protected, even if the test itself passes after the upgrade.

## 2. Understanding version relationships: Boot selects an ecosystem

A Spring Boot release manages a compatible set of dependencies, including Spring Framework and Spring Security components. The `spring-security-test` artifact belongs to the **same Spring Security ecosystem** as the application's runtime security modules.

### 2.1. Do not force "the same version number" across all projects

| Component | How its version is normally decided | Risk when manually pinning |
| --- | --- | --- |
| Spring Boot plugin and starters | Choose a supported Boot release line | Starter/plugin/BOM inconsistency |
| Spring Boot dependency management/BOM | Ships with the chosen Boot version | Unexpected transitively resolved library versions |
| Spring Framework, including `spring-test` | Managed by Boot dependency management | `spring-test` generation differs from `spring-webmvc/webflux` |
| Spring Security runtime modules | Managed by Boot via appropriate dependency management | `spring-security-web`, `core`, `config`, OAuth2 generation mismatch |
| `spring-security-test` | Same Spring Security version line managed by Boot | Test configurers/annotations differ from runtime API |
| JUnit, Mockito, Reactor Test | Prefer Boot-supported versions | Test APIs differ from what Boot/test infrastructure expects |
| Java, Maven/Gradle | Per target Boot and plugin requirements | Build fails on compiler/plugin before reaching security tests |

"Aligned" means **using a combination supported by the release train**, not forcing every module to bear the same `x.y.z` number. Spring Boot, Framework, and Security are separate projects with their own release cycles and major versions.

Generational examples for orientation—not a compatibility matrix for every patch:

- Spring Boot 2.x traditionally runs on the Spring Framework 5.x/Spring Security 5.x generation and its corresponding Java/Servlet API baseline.
- Spring Boot 3.x moves to Spring Framework 6.x, Spring Security 6.x, and the Jakarta Servlet namespace (when using Servlet).
- For Spring Boot generations **beyond 3.x**, read the migration guide for the exact target version to determine Framework/Security baselines, Java baseline, test auto-configuration packages, and compatibility changes; do not mechanically copy imports or dependencies from Boot 3.x examples.

**Do not infer:** "Boot 3.2.0 means `spring-security-test` must be 3.2.0." Spring Security has its own release numbering. Check the actual version managed by the Boot BOM.

### 2.2. Why must spring-security-test match runtime Security?

`spring-security-test` is not a replacement for `spring-security-web`. It provides helpers for creating principals, request post-processors, and test matchers that work alongside runtime Security classes.

A `spring-security-test` version from a different generation can:

- Reference methods/constructors that changed in runtime Security.
- Expect test integration with `spring-test` or Servlet/Jakarta APIs from another generation.
- Add or remove overloads of `jwt()`, `oauth2Login()`, `oidcLogin()`, or Reactive configurers.
- Compile in one module yet throw `NoSuchMethodError` or `NoClassDefFoundError` at execution time.

Even when helpers work, **policy assertions still need to run**, because an upgrade can alter default entry points, matchers, exception behavior, or request handling depending on configuration.

## 3. Managing versions with the Spring Boot BOM in Gradle

In most Spring Boot applications, the simplest approach is to let Boot's plugin and dependency management determine versions for Spring Framework, Security, and testing dependencies.

The Gradle Groovy DSL example below is a **template requiring two matching plugin versions**. Do not copy placeholders verbatim into your build:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<BOOT_VERSION>'
    id 'io.spring.dependency-management' version '<COMPATIBLE_PLUGIN_VERSION>'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

When the Spring Boot Gradle plugin is used alongside `io.spring.dependency-management`, Spring Boot dependency management automatically configures the corresponding BOM. In the example, **do not specify explicit versions** for:

```text
org.springframework.security:spring-security-test
org.springframework.security:spring-security-core
org.springframework:spring-test
org.springframework:spring-webmvc
```

This allows Gradle to resolve them to managed versions rather than pulling an isolated release for test support.

**If you do not use the dependency-management plugin**, Gradle provides native BOM/platform support; import the Spring Boot BOM for the relevant configurations. Do not assume merely adding the Spring Boot plugin automatically manages all unversioned dependencies across every Gradle setup.

### 3.1. Gradle with native platform/BOM

For a project not using `io.spring.dependency-management`, the conceptual pattern is:

```groovy
dependencies {
    implementation platform(
        'org.springframework.boot:spring-boot-dependencies:<BOOT_VERSION>'
    )

    testImplementation platform(
        'org.springframework.boot:spring-boot-dependencies:<BOOT_VERSION>'
    )

    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Keep `<BOOT_VERSION>` identical to the selected Boot release version, replacing placeholders before running. Special source sets/configurations (`integrationTest`, `testFixtures`, `functionalTest`) may need explicit dependency management; inspect each classpath rather than assuming the BOM applies everywhere automatically.

**Do not simultaneously import multiple BOMs capable of managing the same Spring Security versions without understanding precedence.** For instance, importing a separate Spring Security BOM from another line to "get a new API" can cause `spring-security-test` and `spring-security-web` to drift apart. If a dependency group must be upgraded separately, evaluate full compatibility rather than bumping a single jar.

### 3.2. Inspecting the actual dependency graph

After changing versions, **do not just read `build.gradle`**. Inspect the resolved dependency output:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath

./gradlew dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency spring-security-test

./gradlew dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency spring-security-core

./gradlew dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency spring-test
```

On Windows, use `gradlew.bat` and line-continuation syntax appropriate for PowerShell/cmd (or put each command on one line). The trailing `\` characters in the example use Unix-style shell syntax.

When reading the output, check:

- The **selected** version after conflict resolution, not just the **requested** version.
- Why the version was selected: BOM/platform, constraint, direct version, forced dependency, or resolution strategy.
- Any third-party module unexpectedly pulling in `spring-security-core`/`spring-test`.
- Whether the same artifact resolves to different selected versions between `runtimeClasspath` and `testRuntimeClasspath`.
- Whether test fixtures or custom source sets have separate classpaths.

Having multiple requested versions in the graph is not necessarily an error if the resolver picks a consistent version. However, when the selected version falls outside the Boot-supported combination, identify the override source.

## 4. Managing versions with a Maven parent or BOM

With Maven, two patterns are common.

### 4.1. Using spring-boot-starter-parent

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>BOOT_VERSION</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>security-testing-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-security</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.security</groupId>
            <artifactId>spring-security-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

This is a **template**: replace `BOOT_VERSION` with a verified Spring Boot version and add compiler/plugin configurations as needed. If your organization uses a corporate parent, you may not inherit from the Spring Boot parent; in that case, import the BOM rather than setting individual dependency versions manually.

### 4.2. Importing the BOM in dependencyManagement

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>BOOT_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

When only importing the BOM, plugin/build settings normally provided by `spring-boot-starter-parent` **are not inherited automatically**. Configure compiler, Surefire/Failsafe, Java release, and other plugins to match the project's Boot/JUnit platform.

With Maven, inspect the effective POM and dependency tree:

```bash
./mvnw help:effective-pom

./mvnw dependency:tree -Dincludes=org.springframework.security
./mvnw dependency:tree -Dincludes=org.springframework:spring-test
./mvnw dependency:tree -Dincludes=org.springframework.boot

./mvnw test
```

The Maven Wrapper is `mvnw`/`mvnw.cmd` depending on OS. Some terminals treat `-Dincludes=...` as a string requiring quotes; adjust syntax for your shell.

**Same verification rule as Gradle:** do not judge solely from the declared POM; inspect the managed/resolved dependency versions and the test execution classpath.

## 5. A pre-upgrade dependency inventory table

Before changing the Boot version, create a table recording the current state. The goal is to identify **what the upgrade changed**, not merely whether it still compiles.

| Group | What to record | How to verify |
| --- | --- | --- |
| Boot | Plugin/parent/BOM version | Build script/effective POM |
| Framework | `spring-core`, `spring-context`, `spring-test`, `spring-webmvc` or `spring-webflux` | Dependency tree/runtime vs test |
| Security | `spring-security-core`, `web`, `config`, `test`, OAuth2 artifacts | Dependency insight/tree |
| Java/Jakarta | JDK toolchain, `jakarta.servlet.*` vs `javax.servlet.*` | Compiler + dependency graph |
| Test infrastructure | JUnit Jupiter, Mockito, Reactor Test, servlet mocks | Test classpath and smoke tests |
| Runtime boundary | Servlet or Reactive, embedded server | Boot startup + real application |
| Security contracts | URL matchers, session/CSRF policy, token validation | Regression test matrix |
| External compatibility | IdP, JDBC driver, Redis/session, JWKS, Testcontainers, proxy | Integration environment |

This table should be stored in the team's change request/upgrade checklist; it does not necessarily need to be generated as a new file. For the current STEP 4 NEW task, this lesson only describes the process and does not modify the project's build files.

### 5.1. Signs that the classpath has "drifted"

Common symptoms during an upgrade:

- `NoSuchMethodError`, `NoClassDefFoundError`, or `AbstractMethodError` at startup or when running MockMvc/WebTestClient.
- A test class compiles, yet annotations/configurers are no longer recognized under the old package.
- `ClassCastException` involving `Authentication` types, mock requests/responses, or servlet APIs.
- `ApplicationContext` fails to start due to missing beans, autoconfiguration, or mismatched `SecurityFilterChain`.
- Test HTTP status changes from 401 to redirect or vice versa because entry points/configuration changed.
- Tests "pass" because security filters were disabled or requests bypass the chain.

**Not every 401/403 failure comes from a version mismatch.** It may also be a security policy or configuration bug. Therefore separate dependency graph checks from behavior checks; do not solve every failure by forcing dependency versions.

## 6. Generational migration: Servlet namespaces and test imports

A major step in many Java projects is migrating to the Jakarta namespace when moving from Spring Boot 2.x/Spring Framework 5.x to Boot 3.x/Framework 6.x.

Legacy Servlet filter example:

```java
// Legacy Servlet API style:
import javax.servlet.FilterChain;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
```

In a Jakarta-based Servlet application:

```java
// Jakarta Servlet generation:
import jakarta.servlet.FilterChain;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
```

This affects:

- Custom `OncePerRequestFilter`/`GenericFilterBean` and `FilterChain`.
- `AuthenticationConverter` accepting servlet requests and custom security configs.
- Spring MVC controllers, interceptors, and `MockHttpServletRequest`/`MockHttpServletResponse` test setup.
- Third-party dependencies/libraries still referencing `javax.servlet.*`.
- Tomcat/Jetty/Undertow and servlet APIs matching the Boot/Framework release.

**Do not just search-and-replace imports**: verify third-party library support for Jakarta, Java baseline, and any changed interface method signatures. If test code still compiles against a separately pinned `javax.servlet.*` jar, that does not prove Jakarta Spring Security at runtime can consume those objects.

### 6.1. Reviewing changed configuration APIs

When moving across major Security releases, some DSL/configuration styles change. For example, legacy code may use adapter-based configuration or older DSL calls; modern code typically defines `SecurityFilterChain` beans and uses the lambda DSL.

Example of the current style across many Security 6.x releases:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/admin").hasRole("ADMIN")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().permitAll()
        )
        .httpBasic(basic -> {})
        .build();
}
```

This snippet illustrates bean- and lambda-based design; it does not specify all defaults or recommend copying it verbatim into every version. For a real API, consider CSRF, sessions, authentication entry points, and the application's OAuth2/resource server configuration.

When upgrading Security, also verify URL matcher behavior:

- Which endpoints match which chain?
- Does `hasRole("ADMIN")` expect `ROLE_ADMIN`?
- Does `hasAuthority("SCOPE_orders.read")` use the exact authority?
- Are custom filters attached in the right order, without being double-registered by both the Servlet container and the security chain?
- Has fallback `anyRequest()` accidentally become `permitAll()`?

A version upgrade is when policy drift can creep in. Negative deny tests must catch that drift.

## 7. Spring Security Test API and Spring TestContext after migration

Using `spring-security-test` from the right release line does not mean zero test methods or annotations will need updates. Some changes stem from **Spring Framework TestContext** or **Spring Boot test auto-configuration**, not solely from Spring Security Test.

### 7.1. Areas to re-verify

| Area | Examples | Migration questions |
| --- | --- | --- |
| Principal tests | `@WithMockUser`, `@WithUserDetails`, `@WithSecurityContext` | Do test listeners and context lifecycles still work properly? |
| Servlet MockMvc | `springSecurity()`, `user()`, `csrf()`, `httpBasic()`, `jwt()` | Is the filter chain integrated? |
| Reactive WebTestClient | `SecurityMockServerConfigurers.springSecurity()`, `mockUser()`, `mockJwt()` | Are WebFlux context and Reactive Security bound correctly? |
| OAuth2/OIDC | `oauth2Login()`, `oidcLogin()`, `mockOAuth2Client()` | Are fixtures/claims/authorized clients compatible with active APIs? |
| Spring TestContext | `@SpringBootTest`, `@WebMvcTest`, `@WebFluxTest`, mocking annotations | Have packages or bean override strategies changed? |
| HTTP responses | 401/403, `WWW-Authenticate`, redirects, CSRF cookies | Do configured behavior and assertions match the contract? |

**Example of bean overriding/mocking:** In newer Spring Framework generations with `@MockitoBean`, the typical package is `org.springframework.test.context.bean.override.mockito.MockitoBean`. Older Spring Boot versions used `@MockBean` from Boot test. When changing versions, consult release notes and the API present on the classpath rather than blindly rewriting imports from a guide for a different target version.

Using `@MockitoBean` to replace a dependency serves a different purpose from using `@WithMockUser` to supply request identity. Do not treat them as interchangeable mechanisms.

### 7.2. @WithMockUser smoke test with Servlet

A small test can verify that the security filter chain is attached and test context helpers are read:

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
class SecurityAfterUpgradeSmokeTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotAccessProtectedApi() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "alice")
    void mockUserCanAccessProtectedApi() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk());
    }
}
```

**Precondition:** `/api/me` must exist, be protected by `authenticated()`, and use an entry point returning 401 (such as an HTTP Basic API). With form login, anonymous requests may receive a 302 redirect, so assertions must match the configured behavior.

This test catches broken Spring Security Test/MockMvc wiring; it **does not** prove real password/provider/decoder verification. A separate integration test using real credentials is needed.

### 7.3. When building MockMvc manually

If the application builds `MockMvc` via `MockMvcBuilders.webAppContextSetup(...)`:

```java
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;

MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

This integrates the Spring Security filter chain with MockMvc and test support. During an upgrade, never replace it with `standaloneSetup(controller)` and keep 200 assertions as proof of URL security. `standaloneSetup` is meant for controller unit/slice tests that do not require full security integration.

### 7.4. Test auto-configuration packages can change across major lines

For example, imports such as `@AutoConfigureMockMvc`, `@WebMvcTest`, or `@WebFluxTest` may reside in different test support packages across major Spring Boot lines. If tests fail to compile after a major upgrade, consult the **Javadoc/migration guide of the exact target Boot version**—do not force an older `spring-boot-test-autoconfigure` jar onto the classpath to "restore" old imports.

Do not confuse a Boot test auto-configuration compile error with a missing `spring-security-test` dependency. The two groups have distinct ownership.

## 8. Verifying WebFlux/WebTestClient after version changes

A Spring WebFlux application requires the same consistency:

- `spring-webflux`, `spring-web`, `spring-core`, `spring-test` belong to the Boot-managed combination.
- `spring-security-web`, `spring-security-config`, `spring-security-test`, and OAuth2 artifacts are compatible.
- Reactor Core/Reactor Test match the release train.
- `WebTestClient` is configured for the right boundary (mock server vs live server).

In-memory Reactive test example:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
class ReactiveSecurityUpgradeSmokeTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void mockUserReachesProtectedReactiveHandler() {
        client.mutateWith(mockUser("alice"))
            .get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isOk();
    }
}
```

This is a **WebFlux** test, not a way to send `mockUser()` over TCP to a server. When configuring `bindToServer()` against a random port, requests must carry real HTTP credentials (Basic/Bearer/cookie); you cannot expect a client-side mock-principal configurer to be honored by the remote server.

### 8.1. Reactor Context differs from ThreadLocal

After upgrading, asynchronous tests can be affected by changes in executors/Reactive scheduling or context propagation configuration. On Servlet, `SecurityContextHolder` normally uses ThreadLocal; on WebFlux, `ReactiveSecurityContextHolder` reads the subscriber's Reactor Context.

A reactive service test can use:

```java
Mono<String> currentName =
    ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName());

StepVerifier.create(
        currentName.contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                UsernamePasswordAuthenticationToken.authenticated(
                    "alice", null, List.of()
                )
            )
        )
    )
    .expectNext("alice")
    .verifyComplete();
```

This illustrative code requires the appropriate Reactor Test, Spring Security, and Java collections imports. It verifies **publisher context propagation**, not HTTP login. After migration, keep both WebFlux request tests and service/reactive context tests if your architecture relies on asynchronous context.

## 9. OAuth2, JWT, OIDC, and opaque tokens: mind artifact boundaries

When a project uses OAuth2 Client or Resource Server, the number of Spring Security artifacts grows:

```text
spring-security-oauth2-client
spring-security-oauth2-core
spring-security-oauth2-jose
spring-security-oauth2-resource-server
spring-security-test
spring-security-config
spring-security-web
spring-security-core
```

Many artifacts are pulled in transitively via starters. Adding an explicit version to one artifact "to fix a test error" increases the risk of classpath drift. Keep them all under the same BOM/release train unless there is a verified reason to override.

### 9.1. Distinguishing test helpers from real protocol paths

| Test helper | What it simulates | What the helper itself does NOT run |
| --- | --- | --- |
| `with(jwt())` | `JwtAuthenticationToken` with test claims/authorities | `JwtDecoder` signature verification |
| `with(opaqueToken())` | Principal/authorities for opaque bearer | HTTP token introspection |
| `with(oauth2Login())` | Pre-logged-in `OAuth2User` in test | Browser redirect, state, authorization code exchange |
| `with(oidcLogin())` | Simulated `OidcUser` and ID token object | Real ID token signature, issuer/audience/nonce validation |
| `mockJwt()`, `mockOidcLogin()` | Reactive authentication fixture | Real Bearer decoder or OIDC callback |

After an upgrade, these helpers may keep returning 200 even if the production authentication pipeline changed. Therefore the suite needs tests where **real credentials/tokens pass through the filters**:

- Invalid Basic username/password must be rejected.
- Bearer JWT signed with the right test key is accepted; wrong signature/issuer/expiry is rejected.
- Inactive opaque token is rejected by the real introspector/HTTP stub.
- OAuth2/OIDC callback with invalid `state` is rejected; token exchange is observed via an HTTP stub.
- Authenticated user missing the required authority receives 403.

If an upgrade changes the login redirect URL, `WWW-Authenticate` header, or default entry point, investigate and update tests according to the **approved security contract**, rather than merely editing expected statuses to turn the suite green.

### 9.2. Token validators can change outcomes after an upgrade

JWT/OIDC validation depends on algorithms, JWK Set, issuer, audience (if configured), expiration, and clock skew. Tests must explicitly state the policy being proved. Do not assume upgrading `spring-security-test` checks JWT signatures in tests using `jwt()`; the helper still bypasses the decoder by building authentication directly.

For `@WithMockUser`, tests still do not verify password validation after migration. When upgrading BCrypt/AuthenticationProvider/Resource Server code, send real credentials in requests or write dedicated provider tests.

## 10. Layering regression tests to pinpoint failures

An upgrade process should have at least four test tiers, from fast to deep.

| Tier | Tools | Key regressions caught |
| --- | --- | --- |
| Unit/contract | JUnit, Mockito, StepVerifier | Auth converters, authorities mappers, validators, and reactive context |
| Servlet web | MockMvc + security filters | 200/401/403, CSRF, form login, security context, and URL matchers |
| Reactive web | WebTestClient mock server + springSecurity() | WebFilter chain, principal, scope/role, Reactor Context |
| Live HTTP/protocol | Random port + WebTestClient.bindToServer(), local IdP/stubs | HTTP headers/cookies, session persistence, JWT/JWK/introspection, and OAuth2 callbacks |

Not every project has both Servlet and Reactive stacks. If an application only uses Servlet, focus on that path; if it only uses WebFlux, do not attempt to use MockMvc as proof of the WebFilter chain.

### 10.1. A minimal acceptance matrix

| Policy | Allow case | Deny case | Expected evidence |
| --- | --- | --- | --- |
| API requiring login | Valid auth → 200 | Anonymous → 401/redirect | Security filters still execute |
| Admin endpoint | `ROLE_ADMIN` → 200 | `ROLE_USER` → 403 | Authority mapping did not drift |
| HTTP Basic | Right password → 200 | Wrong password → 401 | Real provider/encoder |
| CSRF in browser session | Valid token → processed | Missing/invalid token → 403 | CsrfFilter/WebFilter still active |
| JWT Bearer | Valid signed JWT → 200 | Bad signature/expired → 401 | Real decoder/validators |
| OAuth2 login | Valid callback/state → login | Wrong state → failure | Repository/filter still match |
| Post-login session | Post-login cookie/session → access granted | Old cookie after logout → access denied | Session strategy did not drift |
| Reactive context | Alice/Bob read properly per subscription | Missing context → no Alice leakage | Reactor context propagation |

**Each group proves only what passes through its boundary.** `@WithMockUser` is great for checking admin rules, but does not replace password tests. `with(jwt())` is useful for scopes, but does not replace decoder tests.

### 10.2. MockMvc test illustrating a rule did not open unintentionally

Example policy `GET /api/admin` restricted to `ROLE_ADMIN`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class UpgradeAuthorizationRegressionTest {

    @Autowired
    MockMvc mvc;

    @Test
    void adminCanAccess() throws Exception {
        mvc.perform(get("/api/admin")
                .with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk());
    }

    @Test
    void normalUserIsForbidden() throws Exception {
        mvc.perform(get("/api/admin")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }
}
```

The precondition is that a controller maps `/api/admin` and the active filter chain enforces `hasRole("ADMIN")`. The test must be configured **not to skip security filters**. If the rule accidentally becomes `permitAll()` after an upgrade, the negative test fails, warning you earlier than a standalone "admin 200" test.

## 11. Step-by-step executable upgrade workflow

### Step 1 — Lock the baseline before changing versions

Record:

- Current Spring Boot version and verified target version.
- JVM/Gradle/Maven, Servlet/Jakarta or WebFlux ecosystem.
- Dependency graphs for `runtimeClasspath` and `testRuntimeClasspath`.
- Critical authentication/authorization/CSRF/OAuth2/session tests currently passing.
- Skipped tests or external services that cannot run locally.
- Existing version overrides (plugins, BOMs, direct versions, forced transitive dependencies).

If the baseline is already red, do not blame the upgrade without knowing the failures pre-existed.

### Step 2 — Choose a release line and read migration guides

Identify:

- A supported Spring Boot release and Java toolchain requirement.
- Spring Framework/Spring Security release lines managed by that Boot version.
- Changes in configuration DSL, deprecations/removals, Jakarta/Servlet, and matcher APIs.
- Spring Boot test auto-configuration packages and Spring TestContext annotations.
- Compatibility of JDBC, Redis/session, HTTP clients, Testcontainers, and OAuth2/JWT/JWK dependencies.
- Build tool and CI image support levels.

**Do not pair a new Boot major version with `spring-security-test` from an older major version just to keep a familiar helper.** When test APIs change, update code and assertions to match the new contract.

### Step 3 — Update BOM/parent/plugin first, remove unnecessary pins

Synchronize the dependency management source. Prefer changing one central version point (Boot parent/plugin/BOM) and letting dependency management choose Spring versions.

For any remaining direct overrides, document:

- Why is the override needed?
- Is it compatible with the target release train?
- Who owns removing the override?
- Are there tests verifying the affected behavior?

Do not patch direct dependencies across 10 modules with 10 separate versions just "to make it compile."

### Step 4 — Inspect the dependency graph, then compile tests

Gradle:

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --configuration testRuntimeClasspath --dependency spring-security-test
./gradlew dependencyInsight --configuration testRuntimeClasspath --dependency spring-security-web
./gradlew dependencyInsight --configuration testRuntimeClasspath --dependency spring-test

./gradlew testClasses
```

Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.security
./mvnw dependency:tree -Dincludes=org.springframework
./mvnw test-compile
```

If the `spring-test` version comes from a different Spring Framework generation than runtime, or `spring-security-test` is incompatible with Security core/web/config, fix dependency management **before** debugging individual test exceptions.

### Step 5 — Run suites by boundary

Run sequentially:

1. Context-free unit/contract tests.
2. MockMvc/Spring Security Servlet integration.
3. WebFlux/WebTestClient integration (if applicable).
4. Live HTTP tests and local token/introspection/IdP stubs.
5. External/browser suites when environments are provisioned and required by contract.

Record each executed suite, duration, test counts, and results. A PR running only `@WithMockUser` tests must not claim "full OAuth2/JWT integration passed."

### Step 6 — Compare behavior changes by policy, not just status codes

If `GET /api/me` switches from 401 to 302, investigate the new entry point/config. If a JWT with an invalid signature suddenly passes, that is a severe regression. If a POST missing CSRF returns 200, check whether the CSRF filter still runs. If an OIDC callback test with a bad state suddenly succeeds, halt the upgrade until the cause is understood.

When new behavior is approved, update assertions with an explanation. Never edit tests merely to make them "green" when security acceptance criteria have not changed.

### Step 7 — Standardize CI and rollback plan

CI must:

- Use Java/Gradle/Maven compatible with the target release.
- Run a sufficiently broad security regression suite before merge.
- Run HTTP/protocol tests according to organizational priority.
- Preserve failure reports when jobs fail without hiding necessary stack traces.
- Never log raw passwords, Bearer tokens, session IDs, or client secrets.
- Support reverting to the prior dependency graph if a critical issue is discovered.

"Successfully bumping the version" is only the input to acceptance, not the definition of done.

## 12. Troubleshooting common post-upgrade errors

### 12.1. NoSuchMethodError in spring-security-test

**Symptom:** tests compile, yet calling helpers/configurers at runtime throws `NoSuchMethodError`.

**Resolution:**

1. Check what version of `spring-security-test` resolved on `testRuntimeClasspath`.
2. Compare against `spring-security-core/web/config` and OAuth2 artifacts.
3. Check `spring-test` and Framework runtime versions.
4. Look for direct overrides, a mismatched BOM, transitively forced versions, or stale dependency locks.
5. Align via BOM and rerun the smallest test.

Do not add an old Security jar to the test classpath just to satisfy a missing method, as doing so can introduce other failures in the filter chain.

### 12.2. Annotation or package not found

**Symptom:** compile errors on `@AutoConfigureMockMvc`, `@WebMvcTest`, `@MockitoBean`, or TestContext imports.

**Resolution:** determine whether the annotation belongs to Spring Boot Test, Spring Framework Test, or Spring Security Test; consult the API/migration documentation of the **target version** and update imports/dependencies accordingly. Do not blame `spring-security-test` when the annotation actually belongs to `spring-test`.

### 12.3. Mockito/JUnit incompatibility

**Symptom:** test context fails to start due to mocking engine, JUnit extension, Byte Buddy, Java version, or plugins.

**Resolution:** prefer the Boot-managed Mockito/JUnit combination; inspect organization-pinned dependencies; verify JDK toolchain/CI runner. A mocking error does not mean `SecurityFilterChain` is broken. Until tests can run, no conclusion can be drawn about security policies.

### 12.4. Unexpected 401/403/302 changes

**Symptom:** a request that previously returned 401 now redirects; or an endpoint missing CSRF returns 403.

**Resolution:** inspect the exact filter chain, entry point, `Accept` header, authorization matcher, session/CSRF config, and authentication state. Write assertions with explicit preconditions, for example:

- Anonymous on Basic/Bearer API → 401 per contract.
- Unauthenticated browser → may 302 to login.
- Authenticated lacking role → 403.
- POST missing CSRF → 403 when CSRF protection is enabled.

Do not conclude "dependency bug" from a status difference alone.

### 12.5. MockMvc does not apply security filters

**Symptom:** all tests return 200 even though policy requires authentication.

**Resolution:** check `@AutoConfigureMockMvc(addFilters = false)`, `standaloneSetup(...)`, request matchers, and `springSecurity()` setup when constructing MockMvc manually. After an upgrade, keep negative anonymous tests to confirm the protective barrier truly exists.

### 12.6. WebTestClient does not see mockUser or security context

**Symptom:** a Reactive test uses `mockUser()`, yet the handler still sees anonymous or returns 401.

**Resolution:** verify you are using WebFlux mock-server with `.apply(springSecurity())` or proper auto-config. If using `bindToServer()` against a live server, client-side mock principals **are not transmitted over HTTP**. Send real Basic/Bearer/cookies when testing over the network.

### 12.7. Failures occurring only in CI

**Symptom:** passes locally, fails in CI.

**Resolution:** compare Java versions, Gradle/Maven wrappers, dependency caches/lockfiles, OS, locale/time zone, parallelism, env vars, test ports, HTTP stubs, and containers. JWT expiry, OAuth2 state/session, asynchronous/reactive context, and random ports are common sources of flakiness. Do not endlessly rerun to hide failures; isolate the unisolated boundary.

## 13. CI gate for version and policy consistency

An upgrade pipeline should enforce **two complementary checks**:

1. **Classpath consistency gate:** build/test dependencies resolve via the BOM, no uncontrolled overrides exist, tests compile.
2. **Security behavior gate:** critical policies hold across filter chains and HTTP/protocol boundaries.

Minimal Gradle pipeline example (reference):

```yaml
name: Security upgrade regression

on:
  pull_request:

permissions:
  contents: read

jobs:
  security-regression:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Compile security tests
        run: ./gradlew --no-daemon testClasses

      - name: Unit and web security regression
        run: ./gradlew --no-daemon test

      - name: Collect reports even on test failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: security-regression-reports
          path: |
            **/build/test-results/**
            **/build/reports/tests/**
          if-no-files-found: warn
```

This is an **illustrative** workflow that must have its JDK, action versions, and tasks tailored to the project. Pin third-party actions to reviewed commit SHAs in production CI, grant least privilege, and protect test secrets. If you have `httpIntegrationTest` or critical OAuth2/browser suites, run them as well per CI policy; the sample above **does not** automatically cover tests outside the `test` task.

### 13.1. What should an upgrade report contain?

| Item | Sample content |
| --- | --- |
| Release target | Boot release and actual Framework/Security versions resolved by BOM |
| Build tooling | JDK, Gradle/Maven wrapper, JUnit/Mockito versions |
| Overrides | List of explicit pins/other BOMs and rationale |
| Security configuration delta | DSL changes, matchers, filter ordering, CSRF, OAuth2 settings |
| Executed tests | Unit, MockMvc, WebTestClient, HTTP, external; pass/fail/skip counts |
| Behavior delta | Which URL/response/authorization contracts changed and approved reasons |
| Risks/deferred tests | IdP/browser/proxy tests not yet runnable in environment |
| Rollback | Pre-upgrade reference commit/BOM lock and rollback criteria |

A report saying only "build is green" fails to show whether tests used the right Security runtime versions or whether deny policies remain enforced.

## 14. Exercise: detecting and fixing a hypothetical version mismatch

Suppose you inherit a Spring Boot project whose build contains a declaration like:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-security'

    // Example of an override to investigate, not recommended configuration:
    testImplementation 'org.springframework.security:spring-security-test:SECURITY_VERSION_OLD'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

The Boot upgrade updated the Security runtime, yet the `spring-security-test` version remains pinned to an older line.

Follow this order:

1. **Do not guess the right version merely from the Boot name.** Inspect the dependency graph for `runtimeClasspath` and `testRuntimeClasspath`.
2. Determine which versions `spring-security-core`, `web`, `config`, and `test` resolve to.
3. Unless a verified reason requires an override, **remove the explicit version** on `spring-security-test` so the BOM selects it.
4. Also check `spring-test`, `spring-webmvc/webflux`, JUnit, Mockito, and Reactor Test; do not stop at a single jar.
5. Compile tests and run `@WithMockUser`/MockMvc or corresponding WebTestClient smoke tests.
6. Run credential/token validation tests to confirm real filters/providers/decoders are active.
7. Run negative anonymous/insufficient-authority, invalid JWT, CSRF, and OAuth2 callback cases if applicable.
8. Document import/API changes made and post-upgrade CI evidence.

### Knowledge-check questions

- Why is "the same major version" between `spring-security-test` and `spring-security-core` insufficient to guarantee every API works?  
  → Because minor/patch alignment within the release train, Framework/TestContext, Boot auto-config, and transitives also matter.
- Why does a green `@WithMockUser` test not prove passwords are checked after an upgrade?  
  → It supplies a pre-built authentication for the test, bypassing password verification.
- Why does a test using `with(jwt())` not prove `JwtDecoder` remains compatible with keys/JWK/issuer?  
  → The helper supplies a synthetic authentication; the decoder never processes a real compact JWT.
- Why should `NoSuchMethodError` prompt checking runtime/test classpaths before changing business code?  
  → It typically indicates missing or mismatched binary APIs in the dependency graph.
- Why must negative authorization tests be included during an upgrade?  
  → A rule that accidentally becomes `permitAll()` can still let a positive 200 test pass.

**Completion criteria:** Learners can explain how a Spring Boot version determines a compatible set of Framework/Security dependencies, configure the BOM/parent properly in Gradle or Maven, verify `spring-security-test` is not pinned out of sync with runtime, and run a regression suite sufficient to prove **authentication, authorization, CSRF, sessions, and JWT/OAuth2/OIDC** still obey policy. An upgrade is considered successful only when **both the dependency graph and behavior across security boundaries are verified**, not merely when source code compiles.

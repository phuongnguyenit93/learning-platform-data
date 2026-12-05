# Choosing the Right Spring Security Line for Spring Framework and Spring Boot

> **Chapter:** Configuration and Versions  
> **Scope:** SPRING_SECURITY_HTTP_PROTECTION — HTTP and browser protection layers in Spring Security for Servlet and Reactive, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session.  
> **Version reference date:** 2026-11-26. Version numbers and support lifecycles may change; when creating or upgrading a project, always re-check the documentation for your specific Spring Boot version.

## 1. Why is choosing the right version stack a security decision?

Spring Security does not operate independently from the rest of the web application. An HTTP request passes through multiple layers:

```text
Browser / client
    |
    v
Reverse proxy / TLS / forwarded headers
    |
    v
Servlet container (Tomcat, Jetty) or Reactive server (Reactor Netty)
    |
    v
Spring Framework (Web MVC / WebFlux)
    |
    v
Spring Security (filter chain / web filter chain)
    |-- CSRF, CORS
    |-- Security headers, CSP, HSTS
    |-- HTTP firewall / request matching
    |-- Authentication, authorization, session
    v
Controller / handler / business logic
```

A syntactically valid CSRF or HTTP firewall configuration can still miss its goal if the Spring libraries are incompatible. For example, differences in URL matching behavior across Spring Security lines can cause a protection rule not to apply to a request the developer assumed was protected. Upgrading can also change configuration APIs, Java requirements, Jakarta Servlet versions, and session management mechanisms.

**Most important rule:** if the application uses **Spring Boot**, **choose the Spring Boot line first**, and let Boot's dependency management select the corresponding Spring Framework and Spring Security lines. Only override the Spring Security version when you have a specific reason and have verified the resulting combination.

### Distinguishing the three components

| Component | Role in HTTP protection | Who usually manages the version? |
| --- | --- | --- |
| **Spring Boot** | Provides starters, auto-configuration, library versions tested together, and web server configuration | `spring-boot-starter-parent`, `spring-boot-dependencies` BOM, or the Spring Boot Gradle plugin |
| **Spring Framework** | Provides Servlet/MVC or WebFlux, request mapping, HTTP API, bean infrastructure, and web server integration | Usually managed by Spring Boot |
| **Spring Security** | Provides the security filter chain, CSRF protection, CORS integration, headers, firewall, authentication, authorization, and session | Usually managed by Spring Boot; without Boot, use the Spring Security BOM |

A version has the form `MAJOR.MINOR.PATCH`. **Major** can change APIs/behavior; **minor** adds features; **patch** is where bug fixes and security patches land. Do not treat successful compilation or startup as proof that every protection layer works properly.

## 2. Version matrix for decision-making

The table below lists the **version lines managed by Spring Boot for each generation**, not a claim that any arbitrary combination within a row can be changed independently:

| Spring Boot | Spring Framework | Spring Security | Minimum Java | How to interpret |
| --- | --- | --- | --- | --- |
| **2.7.x** | 5.3.x | 5.7.x default (5.8.x can be used to prepare migration) | 8 | Legacy `javax.servlet` line; for maintenance/migration |
| **3.0.x** | 6.0.x | 6.0.x | 17 | Transition step to `jakarta.servlet` |
| **3.1.x** | 6.0.x | 6.1.x | 17 | Early Boot 3 generation |
| **3.2.x** | 6.1.x | 6.2.x | 17 | Boot 3 and Framework 6.1 line |
| **3.3.x** | 6.1.x | 6.3.x | 17 | Boot 3 line before Framework 6.2 |
| **3.4.x** | 6.2.x | 6.4.x | 17 | Older Boot 3 line |
| **3.5.x** | 6.2.x | 6.5.x | 17 | Final line of Security 6.x, serving as a stepping stone to 7.x |
| **4.0.x** | 7.0.x | 7.0.x | 17 | Transition step to Framework 7/Security 7 |
| **4.1.x** | 7.0.x | 7.1.x | 17 | Continuation of the Boot 4 generation |
| **4.2.x** | 7.1.x | 7.2.x | 17 | New line released on 2026-11-19 |

In the table, `x` denotes patch releases within the same line; it does **not** mean you should use the first patch. Pick the latest patch still supported by the vendor and check the actual BOM managed by the **running Boot version**.

Published examples:

- **Spring Boot 4.2.0** ships with **Spring Framework 7.1.0** and **Spring Security 7.2.0**. Spring Boot 4.2 requires **Java 17 or later**.
- **Spring Boot 4.1.0** shipped with Framework **7.0.8** and Security **7.1.0** at release.
- **Spring Boot 4.0** moved to Framework **7.0** and Security **7.0**.
- **Spring Boot 3.5** belongs to the Framework **6.2** and Security **6.5** generation; **Spring Security 6.5 is the final line of the 6.x generation**.
- **Spring Boot 2.7.18** manages Spring Security **5.7.11**; Security **5.8** is a stepping stone to prepare for migrating to Security 6, not the version selected by default by Boot 2.7.18.

**Support lifecycle is a separate criterion from whether it runs.** According to Spring's announcement, Boot **3.5.16 (2026-06-25)** is the final OSS release of the 3.5.x line. Therefore, an existing system on 3.5 can use this line as an **intermediate step during migration**, while new projects that need community patches should prefer a still-supported Boot 4 line. For long-term operations, consult the [Spring Support Policy](https://spring.io/support-policy) and the end-of-support announcement for that **exact line**; if you use commercial support, the patching schedule may differ.

### Combinations you should not manually mix

| Combination | Problem |
| --- | --- |
| Boot 2.7 + Security 6.x/7.x | Legacy Java EE `javax.*` vs. Jakarta `jakarta.*` and major framework changes |
| Boot 3.x + Security 7.x | Security 7 belongs to the Framework 7 generation and has compatibility changes; it must not be treated as a safe "single-dependency" upgrade |
| Boot 4.0 + Framework 6.2 | Does not meet the Framework 7 baseline required by Boot 4 |
| Spring Security modules 6.5.x and 7.2.x mixed in the same application | Risk of `NoSuchMethodError`, `NoClassDefFoundError`, or subtle runtime bugs |
| Boot 4.2 + JDK 11 | Boot 4.2 requires Java 17 minimum |

If `spring-security-web` is at version 7.2 while `spring-security-config` is still at 7.1, fix the **dependency management rules**—do not patch around it by adding individual JARs piecemeal.

## 3. Process for choosing versions for new and existing projects

### New projects

1. **Choose a currently supported Spring Boot GA release**; at the time of writing, Boot 4.2.0 is a suitable example.
2. **Check the JDK, build tool, servlet container, and non-Spring starters**. For Boot 4.2, the documentation requires at least Java 17, Spring Framework 7.1, and Servlet 6.1 for Servlet deployments; verify supporting libraries such as Spring Cloud, Spring Session, SDKs, and drivers.
3. **Use the starter matching your HTTP model**: Spring MVC/Servlet uses `spring-boot-starter-webmvc`; WebFlux/Reactive uses `spring-boot-starter-webflux`. Both can use `spring-boot-starter-security`, though the security configuration code differs.
4. **Let Boot manage the versions** of Spring libraries, adding only the Security modules you actually need: OAuth2 Client, Resource Server, SAML2, etc.
5. **Test real requests and security policies** before deployment: unauthenticated requests, CSRF, CORS preflight, headers, firewall, session, and HTTPS proxy.

### Existing projects

First document:

- Running Boot version, compile-time and runtime Java versions, and JAR/WAR packaging format.
- The **resolved** versions of `spring-core`, `spring-web`, `spring-security-config`, `spring-security-web`, and `spring-security-test`.
- Whether the application uses **Servlet** (`SecurityFilterChain`) or **Reactive** (`SecurityWebFilterChain`), whether it has multiple filter chains, and whether it uses OAuth2/SAML/LDAP/centralized sessions.
- Differences between the application root path, forwarded headers, servlet path, and path matchers; the list of publicly accessible URLs.
- Protection layers that must be preserved: CSRF for cookie-based operations, CORS allowlist, CSP/headers, HSTS over HTTPS, session controls, and HTTP firewall.

Only then choose the corresponding migration path. You cannot conclude a configuration is preserved just because major numbers match.

## 4. Setting up dependencies properly with Spring Boot

### 4.1. Maven: let Spring Boot select the entire library set

Example of a Servlet Spring MVC project using **Spring Boot 4.2.0**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>http-protection-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-security</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-security-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Do not add `<version>7.2.0</version>` to individual `spring-security-*` artifacts: Boot 4.2.0's BOM already manages that version. Starting with Boot 4, `spring-boot-starter-webmvc` is the starter for Spring MVC; the older `spring-boot-starter-web` still exists in 4.2 but has been marked deprecated.

### 4.2. Gradle: the same principle applies

For a project configured with the Spring Boot Gradle plugin and dependency management, the corresponding `dependencies` block is:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-webmvc-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-security-test'
}
```

If using Gradle with a native BOM platform instead of the dependency-management plugin, import `org.springframework.boot:spring-boot-dependencies` for the exact Boot version before declaring dependencies without versions. Do not add two competing management mechanisms without checking the resolution result.

### 4.3. When can you override a Spring Security patch version?

One valid scenario is when a **security patch has been released in the same major/minor line, but the Spring Boot version your project uses does not yet manage that patch**. In Maven based on `spring-boot-starter-parent`, Spring Security supports using a property:

```xml
<properties>
    <!-- Illustration: only change after verifying compatibility and the dependency tree -->
    <spring-security.version>7.1.3</spring-security.version>
</properties>
```

The example above illustrates how to configure the property; it is **not** a recommendation to pin `7.1.3` for Boot 4.2. When using the Gradle Spring dependency-management plugin, the equivalent property can be declared as:

```groovy
ext['spring-security.version'] = '7.1.3'
```

Rules when overriding:

1. Only choose a version released by Spring for a **compatible line**, and prefer updating the Boot patch version before overriding.
2. Ensure all `org.springframework.security` modules belong to the same line and patch; check compatibility with the Framework version managed by the BOM.
3. Verify that the CVE patch is relevant to the configuration in use (SAML, OAuth2, request cache, etc.).
4. Record the reason and a date to remove the override once the Boot BOM catches up, avoiding long-lived stale pins.

**Do not upgrade Boot 3.5 from Security 6.5 to 7.2 via a property override**: that is a generational compatibility change requiring a full Boot/Framework upgrade along the official path.

## 5. Without Spring Boot: managing BOMs consistently yourself

If deploying a manual Spring Framework application (without Boot), you must manage compatible lines yourself. Maven example with **Security 7.2.0 / Framework 7.1.0**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-framework-bom</artifactId>
            <version>7.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.security</groupId>
            <artifactId>spring-security-bom</artifactId>
            <version>7.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-config</artifactId>
    </dependency>
</dependencies>
```

`spring-security-bom` keeps Spring Security module versions synchronized; `spring-framework-bom` keeps Spring Framework modules synchronized. This configuration does **not** yet replace the MVC/WebFlux, runtime server, logging, and test dependencies that a real application needs; importing BOMs alone does not enable web protection either.

## 6. Choosing the right configuration API for Servlet and Reactive

**Version compatibility** does not automatically mean **the right stack API**. Spring MVC uses servlet filters; WebFlux uses reactive web filters. The two configurations below target modern Spring Security lines (Security 6.5/7.x) and illustrate the principle of keeping the required protection layers intact.

### 6.1. Servlet / Spring MVC: `SecurityFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .cors(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

- `authorizeHttpRequests` selects rules per endpoint; public paths must be reviewed, especially when there are multiple `SecurityFilterChain` beans or servlet paths.
- `csrf(Customizer.withDefaults())` preserves the default policy; if the application uses sessions/cookies and sends POST/PUT/PATCH/DELETE from a browser, requests need a CSRF token. Do not disable CSRF just to make a POST test return 200.
- `cors(Customizer.withDefaults())` enables CORS integration using a configured source (such as `CorsConfigurationSource`). It **does not generate an allowed-origins list on its own**; an appropriate policy must be configured.
- `headers(...contentSecurityPolicy(...))` illustrates adding a CSP. Spring Security does not automatically generate a CSP sufficient for every application. The sample policy may need controlled relaxation for scripts, CSS, CDNs, and real application needs.

### 6.2. Reactive / WebFlux: `SecurityWebFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .cors(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("default-src 'self'; object-src 'none'")
                )
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

This is a **separate** example for WebFlux applications; do not add both Servlet and Reactive configuration beans side by side in a single application expecting both to control every request. If both Spring MVC and WebFlux are on the classpath, check the **web application type** that Spring Boot actually selects.

| Need | Servlet / MVC | Reactive / WebFlux |
| --- | --- | --- |
| Security filter | `SecurityFilterChain` / `HttpSecurity` | `SecurityWebFilterChain` / `ServerHttpSecurity` |
| URL rules | `authorizeHttpRequests` and `requestMatchers` | `authorizeExchange` and `pathMatchers` |
| CSRF/CORS/headers config | Servlet security DSL | Reactive security DSL |
| Request testing | `MockMvc` + `spring-security-test` | `WebTestClient` + reactive security test |
| Request protection component | Servlet `HttpFirewall` | Reactive `ServerWebExchangeFirewall` |

When changing Security lines, read the migration guide **for the right Servlet or Reactive stack**. Do not assume a change to Servlet `RequestMatcher` applies identically to WebFlux.

## 7. Changes to check when upgrading from Security 5 to 6 and from 6 to 7

### 7.1. From Boot 2.7 / Security 5.x to Boot 3.x / Security 6.x

- **Java:** Boot 3 requires Java 17 or later and is no longer compatible with Java 8/11 runtimes.
- **Namespace:** migrate from `javax.servlet.*` to `jakarta.servlet.*`, including custom filters and related libraries.
- **Security configuration:** move to `SecurityFilterChain` beans and Lambda DSL; remove approaches based on `WebSecurityConfigurerAdapter`, which was removed in Security 6.
- **Request matching:** inspect matcher APIs and servlet paths, filter chain ordering, static resources, and publicly permitted endpoints.
- **Browser testing:** verify CSRF, login/logout redirects, cookies, sessions, and response headers after switching to the Jakarta stack.

Recommended path in Spring documentation: bring the application to the **latest Boot 2.7**, optionally prepare with **Security 5.8**, then upgrade to **Boot 3 / Security 6**; upgrade supporting libraries for Java/Jakarta before testing.

### 7.2. From Boot 3.5 / Security 6.5 to Boot 4 / Security 7

Spring Security recommends using **Security 6.5** to prepare for breaking changes before moving to 7.0. Notable points:

- **Lambda DSL is mandatory in Security 7**; the old `http.authorizeHttpRequests().and().formLogin()` style is no longer compatible syntax.
- **Request matching / HTTP firewall:** review path matching and behavior for unusual URLs; test encoded paths, servlet paths, and multiple filter chains.
- **Jakarta ecosystem and web servers:** Boot 4 uses Framework 7 and Servlet 6.1/Jakarta EE 11 in current Servlet configurations; inspect deployment containers, filters, and related libraries.
- **Jackson 3:** Boot 4 and Security 7 use the Jackson 3 ecosystem; specifically verify session/remember-me/OAuth2 and components that serialize Security objects. The Security 7 migration guide notes the change from `SecurityJackson2Modules` to `SecurityJacksonModules`.
- **Spring Security modules:** Spring Authorization Server is integrated into Spring Security 7; review dependencies and configuration if the project previously used the standalone module.
- **HTTP protection must not be skipped during refactoring:** re-verify CSP, CORS, HSTS, CSRF, default headers, logout, session, and firewall. Removing a single deprecated API can alter the behavior of the entire security chain.

For large applications, a controlled migration route is typically:

```text
Boot 2.7 / Security 5.7
       |
       v
Security 5.8 (compatibility preparation, if needed)
       |
       v
Boot 3.x / Security 6.x
       |
       v
Boot 3.5 / Security 6.5 (7.0 preparation step)
       |
       v
Boot 4.0 / Security 7.0
       |
       v
Boot 4.2 / Security 7.2 (example target, updated to latest patch)
```

These are **migration checkpoints**, not a requirement to ship every intermediate version to production. Boot 3.5 has reached end of OSS support, so if it is used during the upgrade, account for transition timeline, patches, and support policy.

## 8. Checking actual versions: read the dependency graph, don't guess from `pom.xml`

A project can declare Boot 4.2 yet run with older libraries because of a parent, another BOM, `dependencyManagement`, a Gradle resolution strategy, or a dependency with an explicit version.

**Maven:**

```bash
./mvnw dependency:tree -Dincludes=org.springframework,org.springframework.security
./mvnw help:effective-pom
```

**Gradle:**

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-core --configuration runtimeClasspath
```

On Windows, you can invoke the wrappers with `mvnw.cmd` and `gradlew.bat`. If there is no wrapper, use an installed `mvn` or `gradle`.

When reading the output, verify at least:

| Artifact | What to verify |
| --- | --- |
| `org.springframework.boot:spring-boot` | Does it match the chosen Boot line? |
| `org.springframework:spring-core`, `spring-web`, `spring-webflux` | Are they in the same Framework generation/line managed by Boot? |
| `org.springframework.security:spring-security-config` | Is it in the same line as the other Security modules? |
| `org.springframework.security:spring-security-web`, `spring-security-core` | Is any pinned to an old patch or mixing majors? |
| `org.springframework.security:spring-security-test` | Is it compatible with runtime Security so tests verify real behavior? |
| `org.springframework.security:spring-security-oauth2-*` (if used) | Does it align with the BOM and the right stack? |

Check both `runtimeClasspath` and `testRuntimeClasspath`, because code may compile while tests fail later due to mismatched versions.

## 9. HTTP protection must be re-tested after changing lines

The matrix below helps determine whether an upgrade preserves the **protection goals**:

| Scenario | Test | Signs to investigate |
| --- | --- | --- |
| Unauthenticated private URL | GET `/account` while logged out | Returns 200 and exposes data instead of redirecting to login / 401 |
| Access control | USER calls an ADMIN URL | Returns 200 instead of 403; matcher did not run as expected |
| CSRF | POST with session cookie without CSRF token, then send with valid token | Both succeed, or a valid token always returns 403 |
| CORS | Send preflight `OPTIONS` with allowed and disallowed origins/headers | Unknown origin is allowed or valid preflight is blocked |
| CSP / security headers | Inspect headers on HTML page | Missing required policy or policy blocks legitimate scripts |
| HSTS | Inspect `Strict-Transport-Security` on **HTTPS** response | Missing header due to proxy/TLS or wrong expectation when testing HTTP |
| HTTP firewall | Requests with abnormal URL encoding, path traversal, delimiters | Dangerous request passes through or is unexpectedly rejected |
| Session | Login, user switch, logout, session expiration | Session fixation, cookie missing attributes, or logout fails to invalidate session |

**Servlet CSRF test example with MockMvc:**

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// For a /submit endpoint requiring CSRF and an authenticated user:
mockMvc.perform(post("/submit"))
       .andExpect(status().isForbidden());

mockMvc.perform(post("/submit").with(csrf()))
       .andExpect(status().is2xxSuccessful());
```

The expected status in the example depends on the endpoint existing and the user having the required permissions; in a real application, provide appropriate authentication fixtures and handlers. When a request is unauthenticated, it may receive a redirect to the login page or 401 instead of 403, depending on the entry point configuration. For WebFlux, use `WebTestClient` and `SecurityMockServerConfigurers.csrf()` for equivalent checks.

Do not conflate **CORS** with **CSRF**: CORS governs which origins JavaScript may read from or interact with under browser policy; CSRF prevents another website from abusing a user's cookie/session to send state-changing requests. Also do not conflate **CSP** with default headers: Spring Security **does not set a default CSP** tailored to every application, so the policy must be defined by the development team.

### When behind a reverse proxy or load balancer

In production, a proxy may terminate TLS and forward plain HTTP to the application. This affects whether Spring treats requests as secure (HTTPS), how redirects are generated, cookie attributes, and HSTS. When upgrading Boot/Framework, verify the `Forwarded`/`X-Forwarded-*` handling strategy, the list of trusted proxies, and responses **through the public endpoint**. Do not rely solely on responses obtained by calling the internal backend port.

## 10. Common issues and how to diagnose them

### Case A — `NoSuchMethodError` after upgrading a Security dependency

**Symptom:** the application compiles, but fails at startup or during request handling inside Spring classes.

**Suspect:** `spring-security-web`, `spring-security-config`, and `spring-core` belong to different lines.

**Resolution:** check `dependency:tree` or `dependencyInsight`; remove unnecessary version pins; let the Boot BOM manage versions again; only pick a verified version override and run smoke tests.

### Case B — POST returns 403 after enabling Security

**Symptom:** GET still works, but POST is rejected even though the user has permission.

**Suspect:** missing CSRF token, expired session, request routed through a proxy with the wrong origin, or authorization policy.

**Resolution:** distinguish `InvalidCsrfTokenException`/`MissingCsrfTokenException` from authorization errors; test POST with a token using `spring-security-test`; review cookies and sessions. Never disable CSRF globally just to make 403 go away.

### Case C — CORS preflight returns 401/403

**Symptom:** the browser reports a CORS error before sending the actual request.

**Suspect:** `CorsConfigurationSource` does not match the origin/method/header, or CORS handling is not integrated into the security chain.

**Resolution:** test `OPTIONS` with `Origin` and `Access-Control-Request-Method`, inspect response headers and filter order; only allow origins/credentials appropriate for the client.

### Case D — Sensitive URL unexpectedly accessible after migration

**Symptom:** a URL with extra slashes, encoded path segments, or an unusual servlet path bypasses the expected rule.

**Suspect:** changes in how `RequestMatcher` is built, multiple chains with different precedence, firewall customization, or proxy rewrite.

**Resolution:** codify URLs that must be denied as tests, inspect `securityMatcher` and `requestMatchers`, the `SecurityFilterChain` list, and URLs as seen after the proxy; do not relax the firewall just to bypass errors without understanding the root cause.

### Case E — Missing HSTS/CSP after upgrade

**Symptom:** production header inspection shows missing `Strict-Transport-Security` or `Content-Security-Policy`.

**Suspect:** HSTS is only sent over valid HTTPS; the proxy is not forwarding HTTPS state; CSP is not configured or the policy is not attached to the matching security chain.

**Resolution:** inspect responses at the public HTTPS endpoint, configure trusted forwarded headers and header writers; test each chain separately. For CSP, you can roll out `Content-Security-Policy-Report-Only` before enforcing to discover required resources.

## 11. Version selection checklist before merge or deployment

- [ ] Choose a supported Boot GA release and confirm the **Framework/Security lines managed by the BOM**.
- [ ] JDK, build tool, Servlet container, or Reactive server meet requirements.
- [ ] No mixing of Spring Security versions across different major/minor lines; Security and Framework modules resolve consistently.
- [ ] Use the matching starter along with `SecurityFilterChain` or `SecurityWebFilterChain`.
- [ ] If overriding a patch, have a specific CVE/reason, verify the dependency graph, and plan when to remove the override.
- [ ] Apply the migration guide for the right path (5→6 or 6→7); address deprecated APIs and old namespaces.
- [ ] Test anonymous/authorized access, CSRF, CORS, headers/CSP, HTTPS/HSTS, firewall, and session/logout with real requests or integration tests.
- [ ] Verify proxy configuration and policies on production responses, not only locally.

## 12. Scenario exercises

**Scenario 1.** An application uses Boot 3.5, Security 6.5, and Java 17; the team wants to use Security 7.2 for a new feature. Should they just add `<spring-security.version>7.2.0</spring-security.version>`?

**Hint:** No. Security 7.2 belongs to the Framework 7 generation; prepare changes in Security 6.5, move to a compatible Boot 4 line (Boot 4.2 manages Security 7.2), and then verify APIs, Jackson, the servlet stack, and HTTP protection layers.

**Scenario 2.** A new project uses Spring Boot 4.2.0 and has three dependencies—`spring-security-core`, `spring-security-web`, and `spring-security-config`—explicitly pinned to version 7.0.0.

**Hint:** Remove those manual versions unless there is a special reason; use `spring-boot-starter-security` so Boot manages Security 7.2.0 as shipped with Boot 4.2.0. Inspect the dependency graph afterward.

**Scenario 3.** After upgrading Spring Security, a POST endpoint on WebFlux returns 403; the project is testing with `MockMvc` and looking for the `HttpSecurity` class.

**Hint:** Re-verify the web stack; WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `WebTestClient`. Check CSRF token/authorization with reactive test support; do not infer from Servlet configuration results.

## Official references

1. [Spring Boot 4.2.0 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2.0-Release-Notes) — Framework 7.1.0 / Security 7.2.0 pairing.
2. [Spring Boot 4.1 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.1-Release-Notes) and [Spring Boot 4.0 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Release-Notes) — Boot 4 generational transition.
3. [Spring Boot System Requirements](https://docs.spring.io/spring-boot/reference/system-requirements.html) — Java, Spring Framework, build tools, and Servlet containers for current releases.
4. [Spring Boot Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html) and [Managed Dependency Coordinates](https://docs.spring.io/spring-boot/reference/appendix/dependency-versions/coordinates.html) — BOMs and specific dependency versions.
5. [Getting Spring Security](https://docs.spring.io/spring-security/reference/getting-spring-security.html) — starters, BOM, versioning, and overrides.
6. [Migrating to Spring Security 7.0](https://docs.spring.io/spring-security/reference/migration/) and [Preparing for 7.0 from Security 6.5](https://docs.spring.io/spring-security/reference/6.5/migration-7/index.html) — upgrade guides.
7. [Spring Boot 3.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide) — Java 17/Jakarta/Security 5.8→6 path.
8. [Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html), [Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html), [Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — protection behavior and APIs for each stack.
9. [Spring Boot 3.5.16 — End of OSS Support](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now/) and [Spring Support Policy](https://spring.io/support-policy) — support lifecycle.

**Self-check:** learners should be able to explain why **Boot 4.2 / Framework 7.1 / Security 7.2** is a valid set, how to verify resolved versions, why Security 7 must not be combined with Boot 3, and how to prove CSRF/CORS/CSP/HSTS/firewall/session still work after upgrading.

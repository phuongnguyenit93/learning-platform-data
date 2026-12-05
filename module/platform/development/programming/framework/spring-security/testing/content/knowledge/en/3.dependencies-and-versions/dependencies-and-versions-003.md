# Keeping the Spring Security Test Version Aligned with Runtime

In a Spring project, security testing is only trustworthy when **the test library** and **the Spring Security modules the application actually runs on** are compatible with each other. For example, an application running `spring-security-web` and `spring-security-core` from the 6.x line should not accidentally pull `spring-security-test` 7.x onto the test classpath. While some errors appear immediately at compile time, others only surface at test runtime or cause the test suite not to reflect the application's actual configuration.

This lesson belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The module guides you through verifying real authentication, authorization, and HTTP protection using `spring-security-test` on both **Servlet (Spring MVC)** and **Reactive (Spring WebFlux)**: `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied cases. For those tests to be meaningful, you must first control the versions that Maven or Gradle actually resolves.

## 1. Objectives and Core Principles

After this lesson, you will be able to:

1. Distinguish the **declared version** in a build file from the **final resolved version** on the classpath.
2. Understand the relationship between `spring-security-test`, `spring-security-core`, `spring-security-web`, `spring-security-config`, the OAuth2 modules, `spring-test`, and Spring Framework.
3. Use the **Spring Boot BOM** or **Spring Security BOM** to manage a consistent set of versions in Maven/Gradle.
4. Read the dependency tree, detect mixed versions, and fix the source of conflict rather than masking the error with an arbitrary `<version>`.
5. Verify after fixing that Servlet/Reactive authorization tests still execute through the intended security chain.

**Working rule:** use **the same resolved Spring Security version** for `spring-security-test` and the corresponding Security runtime modules, unless there is a compatibility reason confirmed by official documentation. In a Spring Boot project, the simplest approach is to **let Boot manage the versions of all Spring modules**, then verify the classpath after building.

## 2. Understanding the Two Classpaths Before Checking Versions

A Spring MVC project may need `spring-security-web` to filter requests, `spring-security-config` to declare policies, and `spring-security-core` to represent `Authentication` and `GrantedAuthority`. If supporting a JWT Resource Server or OIDC, the application may also use `spring-security-oauth2-resource-server`, `spring-security-oauth2-jose`, or `spring-security-oauth2-client`.

Meanwhile, tests additionally use `spring-security-test` (for example: `@WithMockUser`, `SecurityMockMvcRequestPostProcessors.jwt()`, `SecurityMockServerConfigurers.mockJwt()`). The test library must interact with **the runtime's security types and APIs**.

```mermaid
flowchart TD
    A[Spring Boot or Spring Framework Build] --> B[Dependency management: BOM / constraints]
    B --> C[Runtime classpath]
    B --> D[Test runtime classpath]
    C --> E[spring-security-core / web / config]
    C --> F[OAuth2 / JOSE if used by application]
    D --> G[spring-test / JUnit Jupiter]
    D --> H[spring-security-test]
    E --> D
    F --> D
    H --> I[MockMvc / WebTestClient + security test helpers]
    G --> I
    I --> J[Verify HTTP + authentication + authorization]
```

**What must match:** Maven's `test` classpath and Gradle's `testRuntimeClasspath` typically contain both the application's runtime dependencies **and** the test libraries. Therefore, looking solely at the `testImplementation` line in a build file is not enough to know which version you are testing with.

| Component | Purpose | Compatibility Condition to Remember |
|---|---|---|
| `spring-security-core` | `Authentication`, `SecurityContext`, authorities, and core security logic | Synchronized with other Security modules |
| `spring-security-web` and `spring-security-config` | Filter chain, authorization configuration, and HTTP protection | Do not mix major/minor versions arbitrarily with `core` |
| `spring-security-test` | Mock principal/token/CSRF, integration with `MockMvc` and `WebTestClient` | Choose the same version as the Security runtime suite |
| `spring-security-oauth2-*` | Resource Server, OAuth2 Client, JOSE, OIDC depending on features | Should belong to the same Security line/version |
| `spring-test` | Spring TestContext, `MockMvc`, `WebTestClient` | Must be compatible with the Spring Framework used by the application |
| JUnit Jupiter / JUnit Platform | Test discovery and execution | Must have compatible API/engine/launcher and build plugins |

## 3. Version Lines: What Is Compatible with What?

The following lines are **ecosystem identification rules**, not a fixed list of patch versions:

| Application Platform | Spring Framework | Spring Security Runtime / Test | Recommendation |
|---|---|---|---|
| **Spring Boot 3.x** | **6.x** line | **6.x** line | Let the Boot 3.x BOM align `spring-test` and `spring-security-*` |
| **Spring Boot 4.x** | **7.x** line | **7.x** line | Let the Boot 4.x BOM align them and use stack-specific test starters |
| **Plain Spring Framework** | Line chosen by the project team | Line compatible with Framework | Intentionally manage both Framework BOM **and** Security BOM, and inspect the dependency tree |

**Do not look only at the major number.** Two Security modules both on 6.x but from different minor/patch versions might still run, yet unintentional version mixing increases the risk of binary incompatibility or behavioral differences. It is best to keep all `org.springframework.security:spring-security-*` artifacts on **the exact same version** managed by the BOM. When a patch divergence is required for a special reason, document the reason clearly and retest all security flows relying on that API.

**Do not assume a "same major means guaranteed to work" rule.** For example, Boot 3.x with Framework 6.x and a Security 7.x library may encounter missing APIs or require a newer Framework; the solution is to use a version set supported by the project/vendor, not to force `spring-security-test` alone to the newest release.

### 3.1. Declared Version vs. Resolved Version

Suppose `build.gradle.kts` has the line:

```kotlin
testImplementation("org.springframework.security:spring-security-test")
```

This line does **not** by itself tell you whether tests will run with Security 6.x or 7.x. The version may come from the `spring-boot-dependencies` BOM, a Gradle platform, a convention plugin, or dependency constraints.

Conversely, a project might declare:

```kotlin
testImplementation("org.springframework.security:spring-security-test:7.0.0")
```

The line above **forces/pins a version solely for the test dependency** under the current resolution configuration; if the application still uses Security 6.x, the build risks mixing two lines. In Gradle, dependency conflict resolution can also pick a different version than the one written on a single dependency, so **you must inspect the final resolved result**, rather than inferring it solely from the build file.

## 4. The Safe Approach in Spring Boot 3.x

### 4.1. Maven: Let the Spring Boot Parent or BOM Manage Versions

Example of an MVC application with Spring Security tested using `MockMvc`, when the project already sets an appropriate Boot 3.x parent:

```xml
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
```

Here **no separate `<version>` is declared** for `spring-security-test`. Boot manages Security runtime and test under a consistent version group. To use Reactive, the application replaces `spring-boot-starter-web` with `spring-boot-starter-webflux` while keeping the same Security alignment principle.

Distinguish between two Maven management styles:

- **With `spring-boot-starter-parent`:** inherits Boot's dependency management and plugin management; usually no version is needed for libraries managed by Boot.
- **Without parent, importing only `spring-boot-dependencies` BOM:** still receives dependency version management, but **does not automatically inherit all plugin configurations** like the parent; if changing a framework version, do not assume a custom property defined in the POM will automatically override every value in the imported BOM.

### 4.2. Gradle: Using BOM/Plugin to Manage the Same Dependency Set

Example `build.gradle` in a project already using the Boot 3.x plugin and corresponding dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

If the project uses **Gradle native platform** instead of the dependency-management plugin, you can declare `platform("org.springframework.boot:spring-boot-dependencies:<boot-version>")` in the appropriate configurations. Use only one consistent management approach and verify that it applies to **tests** as well, avoiding one BOM for the application and another set of constraints for tests.

## 5. Spring Boot 4.x: New Test Starters, Same Alignment Principle

Boot 4.x moves to Framework 7.x/Security 7.x and introduces technology-specific test starters. Maven example on an **MVC** application:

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

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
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
```

With **WebFlux**, use `spring-boot-starter-webflux` and `spring-boot-starter-webflux-test` instead of the MVC starter pair. `spring-boot-starter-security-test` is **Boot's starter**; the underlying Spring Security library remains `org.springframework.security:spring-security-test`.

The same configuration in Gradle Kotlin DSL (`build.gradle.kts`), assuming the Boot 4.x plugin and BOM are applied:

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

**Avoid carrying over a pinned `spring-security-test:6.x` version from Boot 3.x.** When upgrading Boot, remove unnecessary overrides, switch to the test starters matching the Boot 4.x line, and let dependency management select the versions. Boot test annotations may have moved packages/modules; if imports fail to compile, check the corresponding API for that Boot version rather than solving it by pulling an old test starter onto the classpath.

## 6. Spring Security Without Boot: Use BOMs for Both Runtime and Test

If configuring Spring Framework yourself, you need to manage versions for **at least two library families**: `org.springframework` and `org.springframework.security`. Spring Security provides **`spring-security-bom`** to synchronize Security modules; Spring Framework provides **`spring-framework-bom`** to synchronize `spring-test`, `spring-web`, `spring-context`, and Framework modules.

### 6.1. Maven with dependencyManagement

The following POM structure illustrates choosing **two compatible versions**; replace the `6.x.y` placeholders with **actual concrete versions** in the same supported line before running a build:

```xml
<properties>
    <spring-framework.version>6.x.y</spring-framework.version>
    <spring-security.version>6.x.y</spring-security.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-framework-bom</artifactId>
            <version>${spring-framework.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.security</groupId>
            <artifactId>spring-security-bom</artifactId>
            <version>${spring-security.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- Spring Web/Security runtime modules used by the application -->
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-config</artifactId>
    </dependency>

    <!-- Test-only dependencies -->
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
</dependencies>
```

If using Framework/Security 7.x, choose a **compatible 7.x BOM pair**; do not upgrade only the Security BOM to 7.x while keeping the Framework BOM at 6.x. Non-Boot Spring Framework projects also need appropriate web/context runtime dependencies and separate JUnit Jupiter/runner configuration; the example above focuses on version management and is **not a complete POM**.

### 6.2. Gradle with platform

In Gradle, Maven BOM support can be used via `platform(...)`:

```kotlin
val frameworkVersion = "6.x.y" // Replace with concrete Framework version
val securityVersion = "6.x.y"  // Replace with compatible Security version

dependencies {
    implementation(platform("org.springframework:spring-framework-bom:$frameworkVersion"))
    implementation(platform("org.springframework.security:spring-security-bom:$securityVersion"))

    implementation("org.springframework.security:spring-security-web")
    implementation("org.springframework.security:spring-security-config")

    testImplementation("org.springframework:spring-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

The example illustrates the Gradle Java plugin, where test configurations inherit runtime dependencies appropriately. If using complex convention plugins, Java platforms/constraints, or dedicated test modules, verify that the BOM reaches the required **test configurations**. With `enforcedPlatform`, carefully weigh the impact of forcing versions on other dependencies, especially in reusable libraries; do not use it as a default fix for every conflict.

## 7. Recognizing Version Mismatches in Practice

### 7.1. Four Typical Scenarios

| Observation in Dependency Tree | Risk | Action |
|---|---|---|
| `spring-security-test:7.x`, `spring-security-core:6.x`, `spring-security-web:6.x` | Different major versions; API/bytecode incompatible | Align using the BOM matching runtime |
| `spring-security-test:6.5.a`, `spring-security-core:6.5.b`, `spring-security-config:6.5.b` | Different patch versions; may run, but accidental drift is undesirable | Remove the version pin and use the same Security version |
| `spring-test:7.x`, Spring Framework `6.x` application | Spring TestContext/WebMvc API conflict | Revert to a compatible Framework BOM |
| `spring-security-oauth2-resource-server:6.4.x` with `spring-security-test/core/web:6.5.x` | OAuth2 API/behavior differs from the rest of the tested suite | Check all `org.springframework.security` modules, not just `spring-security-test` |

The strings `6.5.a`, `6.5.b`, and `7.x` in the table are **illustrative notation**, not specific release versions.

### 7.2. Symptoms When Running Tests

- **Compilation errors** such as `cannot find symbol`, missing methods, or `SecurityMockMvcRequestPostProcessors` not found: check test dependencies and API versions.
- **Startup/runtime errors** such as `NoSuchMethodError`, `NoClassDefFoundError`, `ClassCastException`: always worth checking dependency resolution, module exclusions, or version-pinned libraries. This is not absolute proof that the cause is version mismatch; read the class/method names in the stack trace.
- **Context fails to start** after upgrading Boot/Security: check Framework and Security versions, auto-configuration changes, and removed APIs.
- **`@WithMockUser` does not make the request succeed** or a `jwt()` test fails: first confirm the test uses the right security chain and right policy; configuration/authority bugs can be completely independent of versions.
- **Unexpected `401`, `403`, `302`**: inspect the security entry point, CSRF, and actual authorities; do not change versions based solely on status codes.

## 8. Inspecting Maven: Viewing Resolved Versions

From the project directory containing `pom.xml`, run:

```bash
# Inspect dependencies including test scope
./mvnw dependency:tree -Dscope=test

# View parent / dependency management / plugins after Maven merges POMs
./mvnw help:effective-pom

# Run tests
./mvnw test
```

On Windows, you can use `.\mvnw.cmd test` and the corresponding Maven goals.

In the `dependency:tree` output, focus on these artifacts:

```text
org.springframework.security:spring-security-core
org.springframework.security:spring-security-web
org.springframework.security:spring-security-config
org.springframework.security:spring-security-test
org.springframework.security:spring-security-oauth2-resource-server
org.springframework.security:spring-security-oauth2-jose
org.springframework:spring-test
org.springframework:spring-web
org.springframework:spring-context
```

Verification goals:

1. **`spring-security-test` is present in `test` scope** when tests use Security Test APIs.
2. All `spring-security-*` artifacts resolve to **the same version** per the project's chosen BOM.
3. All `org.springframework:*` artifacts belong to **the same Framework line** used by Boot/runtime.
4. No unintended direct/transitive dependency overrides remain in the effective POM.

Maven may print `omitted for conflict` or `omitted for duplicate` depending on plugin version and verbosity; if multiple versions are proposed and only one is selected, follow the dependency path to trace the declaration source. Do not mistake every node shown in the tree for JARs loaded simultaneously.

### 8.1. If the Maven Project Uses Multiple Modules

Check **the module containing the actual test sources**, because a child module may have its own `dependencyManagement`, direct dependencies, or exclusions differing from the parent. A multi-module project can build from root successfully while a test module still carries a different Security version. When needed, run `dependency:tree` and `test` on the targeted module via `-pl` or inside the module directory.

## 9. Inspecting Gradle: runtimeClasspath and testRuntimeClasspath

```bash
# Versions the application will use at runtime
./gradlew dependencies --configuration runtimeClasspath

# Versions tests will actually see
./gradlew dependencies --configuration testRuntimeClasspath

# Why Gradle chose a specific Security version
./gradlew dependencyInsight --dependency spring-security-core --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath

# Check the Spring Framework version used by tests
./gradlew dependencyInsight --dependency spring-test --configuration testRuntimeClasspath

# Run tests
./gradlew test
```

In Gradle, `->` in a dependency report usually indicates **the requested version was promoted to the selected version**, for example when a dependency requests an older version while conflict resolution/BOM causes Gradle to choose a newer version. `dependencyInsight` shows the paths, constraints, or rules leading to that selection. Check both `runtimeClasspath` **and** `testRuntimeClasspath`; the two configurations can differ when tests add version pins or test fixtures.

**Hypothetical** example:

```text
runtimeClasspath:
  org.springframework.security:spring-security-core:6.5.x

testRuntimeClasspath:
  org.springframework.security:spring-security-test:7.0.x
  org.springframework.security:spring-security-core:6.5.x -> 7.0.x
```

This example shows how tests can **alter the selected version** compared to the application runtime. A test running against a different set of JARs than production can give a false sense of security. From there, remove the skewing declaration, apply the BOM properly across configurations, and re-verify.

**Note:** do not type placeholder strings like `6.5.x` or `7.0.x` into build files. They are used solely to illustrate the path of version resolution.

## 10. Workflow for Resolving Conflicts

A repeatable workflow can be used for both Maven and Gradle:

```mermaid
flowchart TD
    A[Test fails / dependency tree version mismatch] --> B[Identify expected Boot/Framework/Security runtime]
    B --> C[List actual versions on runtime and test classpath]
    C --> D{Any version pin / override / different BOM?}
    D -- Yes --> E[Remove redundant pins or synchronize dependency management]
    D -- No --> F[Check transitive dependencies, exclusions, and module config]
    E --> G[Re-resolve dependencies, inspect tree]
    F --> G
    G --> H{Core/Web/Config/Test/OAuth2 aligned?}
    H -- No --> C
    H -- Yes --> I[Run Servlet/Reactive tests and verify security chain]
```

**Prioritize fixes in order:**

1. Identify the current Boot version (or supported Spring Framework/Security pair for non-Boot projects).
2. Remove unnecessary individual version declarations, especially on `spring-security-test`, `spring-security-core`, `spring-security-web`, and `spring-test`.
3. Centralize dependency management in one place: Boot BOM/parent, or intentional Framework and Security BOMs.
4. Re-check **resolved versions** in every module and every test configuration.
5. Run the tests and read stack traces if errors remain; verify HTTP security behavior rather than waiting only for compilation to succeed.

If you need to upgrade Spring Security for a security patch: **prefer upgrading Spring Boot to a release that already includes the patch** whenever possible. If a temporary override is unavoidable, check compatibility notices, apply the change uniformly across all related Security modules, consider Framework version requirements, and then run the full security test suite. Never pin only `spring-security-test` simply because it appears prominently in logs.

## 11. Verification Tests After Aligning Versions

Consistent versions are necessary but not sufficient: you must verify that tests actually pass through the Security filter chain.

### 11.1. Servlet — `MockMvc` with `@WithMockUser`

The example below assumes a Boot 3.x application already has a `SecurityFilterChain`, endpoint `GET /api/admin/reports` requires `ROLE_ADMIN`, and the controller returns `200` when permitted. For Boot 4.x, use the appropriate test starter and update Boot annotation packages:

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
class ReportSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(roles = "USER")
    void deniedForRegularUser() throws Exception {
        mvc.perform(get("/api/admin/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void allowedForAdmin() throws Exception {
        mvc.perform(get("/api/admin/reports"))
           .andExpect(status().isOk());
    }
}
```

An **anonymous** case should also be added to prove the resource is inaccessible when unauthenticated. The status may be `401` with HTTP Basic/Bearer or `302` with form login; that is determined by the runtime security configuration. If constructing `MockMvc` manually from a context, apply `springSecurity()` integration to attach the filter chain and `SecurityContext` to the request.

### 11.2. Servlet JWT — Checking Scope-Based Authorization

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

// Add to a test class that has MockMvc wired with SecurityFilterChain.
@Test
void missingScopeIsForbidden() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_other"))))
       .andExpect(status().isForbidden());
}
```

This is an illustrative method placed in a test class that already has `MockMvc` and the imports for `@Test`, `SimpleGrantedAuthority`, `get`, and `status` from earlier; when adding it to an application, include the corresponding imports.

Here `jwt()` mocks a `JwtAuthenticationToken`; the test does not prove the token was properly signed or decoded. To verify the real Resource Server path, write a separate test with a Bearer header and the corresponding decoder/validator.

### 11.3. Reactive — `WebTestClient` with `mockJwt()`

On WebFlux, `SecurityContext` is attached to the Reactor Context. Once a test has a `WebTestClient` bound to the **Reactive security chain** (for example using `bindToApplicationContext(context).apply(springSecurity())`), you can verify:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

// Assumes client and endpoint /api/reports are already configured.
@Test
void reportNeedsScope() {
    client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")))
          .get().uri("/api/reports")
          .exchange()
          .expectStatus().isOk();
}
```

This test verifies scope mapping and authorization once authentication has been simulated. For mocked OAuth2/OIDC logins, `oauth2Login()`, `oidcLogin()`, `mockOAuth2Login()`, and `mockOidcLogin()` also depend on `spring-security-test` APIs; therefore keep the test library synchronized with the Security OAuth2 runtime, especially after version upgrades.

## 12. Checklist Before Finishing an Upgrade

| Question | Passing Criterion |
|---|---|
| Is the project on Boot 3.x, Boot 4.x, or plain Spring Framework? | Clear single source of version management |
| Which line are `spring-security-core/web/config/test` on? | Same resolved version, or a verified exception |
| Which line are active `spring-security-oauth2-*` modules on? | Not omitted from the alignment process |
| Which Framework line are `spring-test` and `spring-web` on? | Compatible with Framework runtime/Boot |
| Does Maven/Gradle manage both the application classpath and test classpath? | Readable `dependency:tree` or `dependencyInsight` proving final versions |
| Do Servlet tests have the filter chain and WebFlux tests have the reactive security chain? | Permitted and denied cases reflecting real policy |
| Are mocked JWT/OIDC tests used within their proper scope? | Not confusing mock authentication with real signature/token flow testing |

**Practice exercise:** on a sample Boot 3.x project, record the actual resolved versions of `spring-security-core`, `spring-security-web`, `spring-security-test`, and `spring-test`. Next, inspect the output of `dependencyInsight` (Gradle) or `dependency:tree` (Maven), check for any version overrides, and confirm authorization tests still pass after aligning versions under the same BOM. Repeat the process on a WebFlux or Boot 4.x project to observe differences in test starters while keeping the same alignment principle.

## 13. Official References

- [Spring Boot — Build Systems and Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html): Boot provides tested dependency sets and corresponding BOMs for Maven/Gradle.
- [Spring Security — Getting Spring Security](https://docs.spring.io/spring-security/reference/getting-spring-security.html): how to choose modules, align via the Security BOM when not using Boot, and notes on Spring Framework.
- [Spring Security — Project Modules and Dependencies](https://docs.spring.io/spring-security/reference/modules.html): list of runtime modules and `spring-security-test`.
- [Spring Security — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): `MockMvc`, `@WithMockUser`, `jwt()`, `csrf()`.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `WebTestClient`, `mockUser()`, `mockJwt()`.
- [Spring Boot 4 — Build Systems](https://docs.spring.io/spring-boot/4.0/reference/using/build-systems.html): area-specific test starters in Boot 4.x.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) and [Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspecting the actual resolved versions in a build.

> When diagnosing a security test failure, **separate two questions**: "Are the modules on the classpath compatible?" and "Does the test execute the intended security chain and policy?" Answering both makes test results reliable.

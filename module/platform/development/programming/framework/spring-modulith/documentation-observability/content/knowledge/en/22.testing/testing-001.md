# Testing the Module Actuator Endpoint

In a Spring Boot application using Spring Modulith, the `modulith` Actuator endpoint exposes the application module structure recognized by the application. After deployment, operators can call `GET /actuator/modulith` to inspect module names, base packages, and dependencies. However, the endpoint is only useful when it is properly registered, exposed, and secured; its JSON structure must also be stable enough for operational tooling to read.

This lesson guides you through testing the module actuator endpoint at the HTTP integration test level. We will start a real Spring ApplicationContext, send requests using MockMvc or WebTestClient, inspect the module structure JSON, verify dependency directions, test the case where the endpoint is not exposed, and test authorization. At the end of the lesson, we distinguish endpoint testing from architectural rule verification and per-module business logic testing.

This lesson belongs to the **Testing** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` course. The course uses Spring Modulith to generate documentation of application module boundaries and observe interactions between parts of a Spring Boot application through the module graph, Actuator, event metrics, tracing, and context propagation. The goal here is to ensure the operator endpoint reflects the module model of the running application build while not accidentally exposing the endpoint to unauthorized users.

After this lesson, you will be able to:

- Prepare dependencies and configuration to test the `modulith` endpoint.
- Use `@SpringBootTest` and MockMvc to verify the HTTP contract.
- Verify module names, `basePackage`, dependency `target`, and dependency types in JSON.
- Confirm that the Actuator root advertises the `modulith` link.
- Test behavior when the endpoint is not exposed or is blocked by security.
- Choose MockMvc, WebTestClient, or a real server test based on the application type.
- Distinguish endpoint testing from `ApplicationModules.verify()` and `@ApplicationModuleTest`.
- Add the necessary checks to CI without locking tests to every JSON implementation detail.

> **Example scope:** Spring Boot 3.5.x and Spring Modulith 1.4.x, JUnit 5, Spring Boot Test, MockMvc, and Spring Security Test when needed. The endpoint ID is `modulith`, and the default URL is `/actuator/modulith`. If the application changes the management base path, context path, or management port, update the URL in your tests according to the actual configuration.

## 1. What Does Endpoint Testing Verify?

The module actuator endpoint is responsible for exposing `ApplicationModules` metadata as JSON. Endpoint testing should verify at least four layers:

1. **Registration:** Spring Modulith actuator support is on the runtime classpath and the endpoint is registered.
2. **Exposure:** the endpoint is exposed over HTTP according to Actuator configuration.
3. **Contract:** the response contains the modules and dependencies expected by the application.
4. **Access control:** only authorized identities can read the module structure.

For example, consider an application with `order`, `inventory`, `payment`, and `notification` modules. An endpoint test can confirm that `order` exists, its root package is correct, and `order`'s dependency points to `inventory`.

```mermaid
flowchart TD
    A["Start Spring ApplicationContext"] --> B["Register Modulith actuator endpoint"]
    B --> C["Expose via Actuator web"]
    C --> D["Send GET /actuator/modulith"]
    D --> E{"HTTP status"}
    E -->|200| F["Verify JSON module contract"]
    E -->|401/403| G["Verify authentication/authorization"]
    E -->|404| H["Check dependency, exposure, and URL"]
    F --> I["Compare modules/dependencies with expectations"]
```

A good endpoint test does not need to assert the entire JSON response. Check the parts of the contract that operators or automation actually rely on: module keys, base packages, and key dependencies. Unrelated fields may be extended by Spring Modulith in future versions.

## 2. Preparing Dependencies and Test Configuration

If the application only needs the module actuator, the runtime dependencies typically include:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-actuator</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If the application already uses `spring-modulith-starter-insight`, this starter provides actuator integration along with Spring Modulith observability components; you do not need to add `spring-modulith-actuator` again just to register the same endpoint.

If you need to test security using `@WithMockUser` or `user(...)`, add:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Versions should be managed by compatible Spring Boot and Spring Modulith BOMs. Do not force a separate version of the actuator module from a different release line than the rest of the Spring Modulith artifacts.

### Exposure Configuration for Tests

In production, expose only the necessary endpoints. For tests, you can set properties directly on the test class:

```java
@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health,modulith"
})
```

This configuration makes the endpoint available in the test context. If the application has a custom `management.endpoints.web.base-path`, the test must call that exact base path. There is no need to modify production `application.yml` just to serve a test.

## 3. Understanding the JSON Contract to Verify

The endpoint returns a JSON object whose top-level keys are the technical names of the application modules. An entry may contain `displayName`, `basePackage`, `parent`, `nested`, and `dependencies`.

Abbreviated example response:

```json
{
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "order": {
    "displayName": "Order",
    "basePackage": "com.example.shop.order",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      },
      {
        "target": "payment",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payment": {
    "displayName": "Payment",
    "basePackage": "com.example.shop.payment",
    "dependencies": []
  }
}
```

Suitable assertions include:

| JSON path | What to verify |
| --- | --- |
| `$.order` | Whether the `order` module is detected |
| `$.order.basePackage` | Whether the root package matches the designed layout |
| `$.order.displayName` | Whether the display name is correct if used in operator tooling |
| `$.order.dependencies[*].target` | Modules that `order` depends on |
| `$.order.dependencies[*].types` | Exposed dependency types |
| `$._links.modulith.href` | Whether the Actuator root advertises the endpoint |

**Dependency direction must be understood correctly:** `dependencies` lives inside the entry of the current module; `target` is the module that this entry depends on. For example, `order.dependencies` having target `inventory` means `order` depends on `inventory`.

Do not test by comparing the entire response against a long JSON string. That approach easily breaks tests when key ordering, additional fields, or formatting change while the core contract remains valid.

## 4. Basic Integration Testing with MockMvc

For Spring MVC/Servlet applications, `@SpringBootTest` combined with `@AutoConfigureMockMvc` starts the ApplicationContext and provides MockMvc without opening a real HTTP port.

Place the test in the `src/test/java` source set, in a package where the project's `@SpringBootApplication` class can be discovered.

```java
package com.example.shop;

import static org.hamcrest.Matchers.hasItem;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health,modulith"
})
@AutoConfigureMockMvc
class ModulithEndpointIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesModuleStructureAsJson() throws Exception {
        mockMvc.perform(get("/actuator/modulith"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.order").exists())
            .andExpect(jsonPath("$.order.basePackage")
                .value("com.example.shop.order"))
            .andExpect(jsonPath("$.inventory").exists());
    }

    @Test
    void exposesExpectedDependencyFromOrderToInventory() throws Exception {
        mockMvc.perform(get("/actuator/modulith"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.order.dependencies[*].target",
                hasItem("inventory")));
    }
}
```

This test confirms that the endpoint returns HTTP 200, the JSON contains the `order` and `inventory` modules, the root package of `order` is correct, and the dependency target `inventory` is exposed.

Replace `com.example.shop.order` and the module names according to your actual package structure. If the application does not have a direct dependency from `order` to `inventory`, verify a dependency that was designed and exists in your project's module model; do not add a fake dependency just to make the test pass.

### For WebFlux Applications

If the application uses WebFlux, you can use `WebTestClient` instead of MockMvc. With a mock web environment, Spring Boot can configure the client to call the endpoint without opening a real port:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health,modulith"
})
@AutoConfigureWebTestClient
class ModulithEndpointWebFluxTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void exposesModuleStructure() {
        webTestClient.get()
            .uri("/actuator/modulith")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.order").exists()
            .jsonPath("$.order.basePackage")
                .isEqualTo("com.example.shop.order");
    }
}
```

Choose the client according to your actual web stack. MockMvc is for Servlet/Spring MVC; WebTestClient suits WebFlux and can also be used against a real server. If both MVC and WebFlux are on the classpath, Spring Boot may choose MVC by default; configure `spring.main.web-application-type=reactive` in the test if the application needs to test the reactive stack.

### Should You Assert Content-Type?

You can check that the response has a JSON media type matching the Spring Boot/Actuator version in use. Actuator may use a vendor media type such as `application/vnd.spring-boot.actuator.v3+json`, so avoid assuming every version returns the exact string `application/json`. The `jsonPath` assertions above already verify that the response can be parsed as JSON.

## 5. Checking the Actuator Root Discovery Link

In addition to calling the endpoint directly, you can verify that the Actuator root advertises the `modulith` link. This is useful when operator tools discover endpoints from the root instead of hard-coding paths.

```java
@Test
void actuatorRootAdvertisesModulithEndpoint() throws Exception {
    mockMvc.perform(get("/actuator"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.modulith.href")
            .value(org.hamcrest.Matchers.endsWith("/actuator/modulith")));
}
```

The actual link depends on `management.endpoints.web.base-path`, context path, management port, reverse proxy, and discovery configuration. If the project uses a custom base path, the assertion should use the corresponding URL or check the required path suffix rather than hard-coding the entire host.

If Actuator root discovery is disabled or restricted, testing the link may not be appropriate even though the direct endpoint still works. In that case, testing `GET /actuator/modulith` directly is the primary contract.

## 6. Testing When the Endpoint Is Not Exposed

A negative test ensures the endpoint does not appear when configuration disallows it. Use a separate test class/context so properties from the test that exposes the endpoint do not interfere with the result.

```java
package com.example.shop;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health"
})
@AutoConfigureMockMvc
class ModulithEndpointNotExposedTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void doesNotExposeModulithWhenNotIncluded() throws Exception {
        mockMvc.perform(get("/actuator/modulith"))
            .andExpect(status().isNotFound());
    }
}
```

This test assumes the actuator endpoint is registered but not exposed over the web, and that security does not turn the request into a 401/403 before checking mappings. If the application has custom security or a custom management base path, adjust the expected status and URL to match actual behavior.

**Do not confuse these two situations:**

- Missing `spring-modulith-actuator` or Insight starter: the endpoint may not be registered at all.
- Having the dependency but omitting `modulith` from `management.endpoints.web.exposure.include`: the endpoint is not published over HTTP.

Both can cause the request to return 404, but the cause and fix are different.

## 7. Testing Authorization with Spring Security

Exposure does not replace authorization. If the application uses Spring Security, the module structure endpoint may be restricted to operations roles only.

Example security configuration illustrating protection for the actuator endpoint:

```java
import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class ActuatorSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher(EndpointRequest.to("modulith"))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasRole("OPS"))
            .httpBasic(withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .httpBasic(withDefaults())
            .build();
    }
}
```

This is an example of two filter chains: the first dedicated to the `modulith` endpoint, and the second handling the rest of the application. If the project already has security chains, integrate the matcher and role into the existing configuration rather than adding a duplicate chain or altering the application's access rules.

Testing with Spring Security Test:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health,modulith"
})
@AutoConfigureMockMvc
class ModulithEndpointSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(roles = "OPS")
    void allowsOperationsRole() throws Exception {
        mockMvc.perform(get("/actuator/modulith"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "USER")
    void deniesRegularUser() throws Exception {
        mockMvc.perform(get("/actuator/modulith"))
            .andExpect(status().isForbidden());
    }
}
```

Without authentication, the response is typically 401; an authenticated user lacking the required role typically receives 403. If the test uses HTTP Basic instead of `@WithMockUser`, you can use `httpBasic("ops", "password")` with a configured test user. Do not put production credentials in tests.

Spring Boot security auto-configuration behaves specifically when Spring Security is present and there is no custom `SecurityFilterChain`. Once an application defines its own chain, Boot no longer applies all default actuator protection automatically; tests must run against the real security configuration to catch an accidentally opened endpoint.

## 8. When Management Port or Base Path Is Separate

If the application uses the same server port, MockMvc is usually sufficient to verify the HTTP contract. If the management server runs on a separate port (`management.server.port`), MockMvc does not test the separate network path and listener of the management server.

In that case, use a real server test:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "management.server.port=0",
        "management.endpoints.web.exposure.include=health,modulith"
    }
)
class ModulithManagementPortTest {

    @LocalManagementPort
    int managementPort;

    @Autowired
    TestRestTemplate restTemplate;

    @Test
    void servesModulithEndpointOnManagementPort() {
        ResponseEntity<String> response = restTemplate.getForEntity(
            "http://localhost:" + managementPort + "/actuator/modulith",
            String.class
        );

        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(response.getBody()).contains("\"order\"");
    }
}
```

This illustrative test may need authentication configuration if the endpoint is secured. For production applications using a dedicated management port, also verify network policies/firewalls or admin ingress with an appropriate deployment test.

If only `management.endpoints.web.base-path` is changed, update the URI in MockMvc/HTTP clients to the new base path. If `server.servlet.context-path` is set, prepend the context path to the endpoint URI on the application server; a separate management server may route differently depending on configuration.

## 9. Endpoint Testing Differs from Module Architecture Testing

An endpoint test confirms that the endpoint is registered, exposed, and returns the expected module metadata. It **does not prove** that all dependencies are valid according to architectural rules.

To verify module structure, use `ApplicationModules.verify()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityVerificationTest {

    @Test
    void verifiesApplicationModuleRules() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

Place this test in the architecture/CI test suite. It checks the dependency and structural rules supported by Spring Modulith. Endpoint testing and architecture verification serve different goals:

| Test type | What is verified | Where it should run |
| --- | --- | --- |
| Endpoint integration test | HTTP status, endpoint exposure, JSON contract | Application integration tests |
| Architecture verification | Dependency/module rules | CI/build |
| Module integration test | Behavior of a module in isolation or with dependencies | Module test package |
| Deployment smoke test | Endpoint is actually reachable after deployment | Deployment/staging pipeline |

Do not use an endpoint JSON snapshot in place of `ApplicationModules.verify()`. A new dependency can appear in the JSON while the endpoint still returns 200; only architecture verification determines whether that dependency violates configured rules.

## 10. When to Use @ApplicationModuleTest

Spring Modulith provides `@ApplicationModuleTest` to bootstrap an application module standalone or alongside its direct/all dependent modules. This annotation is suited for testing a module's services and behavior.

Example:

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleIntegrationTest {

    @Test
    void startsOrderModuleInIsolation() {
        // Verify components and behavior belonging to the order module.
    }
}
```

Common bootstrap modes:

- `STANDALONE`: bootstraps only the current module.
- `DIRECT_DEPENDENCIES`: bootstraps the current module along with direct dependencies.
- `ALL_DEPENDENCIES`: bootstraps the entire dependency tree.

`@ApplicationModuleTest` is not the default choice for testing `GET /actuator/modulith`, because the endpoint requires actuator auto-configuration and the application's full module model. Use `@SpringBootTest` for the endpoint contract; use `@ApplicationModuleTest` for behavior inside each module.

To use this annotation, add `spring-modulith-starter-test` with `test` scope and manage its version via the Spring Modulith BOM:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

If a module test needs a Spring bean from another module, you can select an appropriate bootstrap mode or mock the dependency with `@MockitoBean`. Do not widen the context to the entire application just because a module test is missing a bean without considering the level of coupling.

## 11. Assertions to Include and Details Not to Hard-Code

A pragmatic endpoint test should verify:

- Successful HTTP status.
- Important modules are present in the response.
- Module `basePackage` has not changed unexpectedly.
- Key dependency targets are present.
- Key dependency types are present if tooling relies on those types.
- Actuator root advertises the link if operators use discovery.
- Authorized roles are permitted, unauthorized roles are denied.

Avoid assertions that make tests brittle:

- Verbatim comparison of the entire JSON payload.
- Assuming module key order or dependency array order never changes if order is not part of the contract.
- Checking every module in a single endpoint test if the module model is large and changes frequently.
- Asserting exact absolute URLs containing random hostnames/ports.
- Hard-coding `application/json` assertions if Actuator returns a vendor JSON media type.
- Mocking `ApplicationModules` in the main test if the goal is to verify that the endpoint reflects the real application model.

You can split tests by responsibility: one test checking the endpoint and basic JSON, one checking key dependencies, one testing security, and one negative exposure test. This separation helps failure messages pinpoint the misconfigured layer.

## 12. Troubleshooting Failing Endpoint Tests

| Symptom | Common cause | What to check |
| --- | --- | --- |
| `404 Not Found` | Missing actuator dependency, endpoint not registered, or not exposed | Check runtime classpath and `management.endpoints.web.exposure.include` |
| `401 Unauthorized` | Endpoint requires authentication | Configure test user or HTTP Basic test credentials |
| `403 Forbidden` | User lacks required role or CSRF/security matcher misconfigured | Check roles, filter chain, and request matcher |
| `200 OK` but JSON has no modules | Main application/package detection or wrong test artifact | Check package root and module detection |
| Module exists but `basePackage` differs | Package was refactored or test runs a different app config | Confirm expected package and primary application class |
| Dependency target missing | Dependency not detected by Spring Modulith or wrong test expectation | Check module model, bean references, and event listeners |
| MockMvc does not see management endpoint | Management server runs on a separate port | Use `RANDOM_PORT` and `@LocalManagementPort` |
| Test passes locally but CI returns 404 | Different profile, dependency scope, or CI config | Check test runtime classpath and active profiles |
| Actuator root missing link | Endpoint not exposed or discovery restricted | Check root response and endpoint exposure |
| JSONPath assertion fails | Wrong module key, path, or version JSON schema | Print response body on failure and inspect actual JSON |
| Security test always returns 401 | Test user not applied or another security chain matches first | Check `@WithMockUser`, `@Order`, and matchers |
| Security test always returns 200 | Endpoint is not covered by the intended filter chain | Check `EndpointRequest.to("modulith")` and chain ordering |

### Quick Diagnostic Flow

```mermaid
flowchart TD
    A["Endpoint test fails"] --> B{"What is the HTTP status?"}
    B -->|404| C["Check dependency, endpoint ID, exposure, and URL"]
    B -->|401/403| D["Check authentication, roles, and SecurityFilterChain"]
    B -->|200| E{"Does JSON contain expected modules?"}
    E -->|No| F["Check package root, module detection, and test config"]
    E -->|Yes| G{"Are dependencies correct?"}
    G -->|No| H["Check target, dependency type, and architecture expectations"]
    G -->|Yes| I["Endpoint contract test passes"]
```

When a test fails, inspect the status and response body first. Do not change the endpoint ID or alter expected JSON just to make the test green before verifying the actual module model.

## 13. Lab: Testing the Module Actuator in CI

**Scenario:** A Spring Modulith application has `order`, `inventory`, `payment`, and `notification`. Operators need to read `/actuator/modulith` after deployment to compare module structure across releases.

Steps:

1. Add `spring-boot-starter-actuator`, `spring-modulith-actuator`, and `spring-boot-starter-test`; if using the Insight starter, do not add a duplicate actuator artifact.
2. Configure test properties to expose `health,modulith`.
3. Write a `@SpringBootTest` + `@AutoConfigureMockMvc` test verifying `GET /actuator/modulith` returns 200.
4. Use JSONPath to check the `order` and `inventory` modules and the `basePackage` of `order`.
5. Check that `order.dependencies[*].target` includes `inventory` if that is a dependency in the intended architecture.
6. Verify that `GET /actuator` advertises `_links.modulith.href` if operator tooling uses discovery.
7. Write a separate test to confirm the endpoint is not exposed when only `health` is included.
8. If the endpoint has security, verify that the `OPS` role is permitted and the `USER` role is denied.
9. If the management server uses a separate port, write a real server test with a random port and `@LocalManagementPort`.
10. Run `ApplicationModules.verify()` separately in CI to verify dependency rules.
11. Use `@ApplicationModuleTest` to test business behavior inside the `order` or `notification` module.
12. Add both the endpoint and architecture tests to the pipeline; after staging deployment, run a smoke test calling the endpoint with an authorized operations identity.

**Completion criteria:** Tests verify that the endpoint is registered and properly exposed, the JSON reflects key modules and dependencies, security behaves according to policy, and CI runs architecture verification independently of the HTTP endpoint tests.

## References

- [Spring Modulith 1.4 — Application Module Actuator](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html): actuator endpoint exposing module structure.
- [Spring Modulith — ApplicationModulesEndpoint API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/actuator/ApplicationModulesEndpoint.html): endpoint ID `modulith` and JSON metadata.
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html): `@ApplicationModuleTest`, bootstrap modes, and `Scenario`.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `@SpringBootTest`, MockMvc, WebTestClient, and real server tests.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): exposure, endpoint discovery, and security.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): `@WithMockUser` and test support for servlet security.

**Takeaway:** Use `@SpringBootTest` with MockMvc to test the `modulith` endpoint and its JSON contract; use separate tests for exposure and security; use `ApplicationModules.verify()` for architectural rules and `@ApplicationModuleTest` for per-module behavior.

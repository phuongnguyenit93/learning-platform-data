# Testing the Module Graph JSON

## 1. Why Test the Module Graph JSON?

In a Spring Boot application using **Spring Modulith**, the module graph describes the application modules and the dependency relationships between them. For example, the **orders** module may call a public component of **inventory**, while **notifications** may listen to a domain event published by **orders**. As the application evolves, packages get moved, new modules are added, or a direct call is replaced by an event, causing the graph to change.

Spring Modulith provides an Actuator endpoint that outputs the module structure as JSON at **GET /actuator/modulith**. This JSON can be consumed by operational tools, dashboards, or architecture verification pipelines. Testing the endpoint helps detect early when a module is missing, a dependency target is wrong, metadata changes unexpectedly, or Actuator configuration no longer exposes the endpoint.

This lesson **"Testing the Module Graph JSON"** belongs to the **Testing** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module uses Spring Modulith to generate documentation of application module boundaries and observe interactions across parts of a Spring Boot application. Accordingly, this lesson focuses on verifying the JSON contract of the module graph and relating the results to build-time architectural checks.

After this lesson, you will be able to:

- Explain how the module graph JSON is produced and exposed through Actuator.
- Read the structure of module metadata, packages, nested modules, and dependencies.
- Write HTTP endpoint tests using Spring Boot Test and MockMvc.
- Use Jackson JsonNode to verify modules and dependencies without depending on JSON ordering.
- Verify that every dependency target points to a module present in the graph.
- Distinguish JSON endpoint testing from architectural rule verification with ApplicationModules.verify().
- Configure the endpoint in tests and protect architectural information in production.
- Integrate graph tests into CI to detect unexpected structural changes.

## 2. Where Is the Module Graph JSON Exposed?

Spring Modulith provides a module Actuator endpoint with the ID **modulith**. To enable the endpoint, the application needs Spring Boot Actuator and Spring Modulith Actuator support. You can declare the two runtime dependencies directly:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
}
~~~

If the project already uses the **Spring Modulith Insight starter**, that starter already includes Actuator and observability support; you do not need to declare the separate Actuator module unless required by the project's dependency configuration.

After the application starts, the Actuator root can advertise a link to the modulith resource:

~~~http
GET /actuator
~~~

Relevant portion of the response:

~~~json
{
  "_links": {
    "self": {
      "href": "http://localhost:8080/actuator",
      "templated": false
    },
    "modulith": {
      "href": "http://localhost:8080/actuator/modulith",
      "templated": false
    }
  }
}
~~~

Retrieve the module graph with the request:

~~~http
GET /actuator/modulith
Accept: application/json
~~~

The endpoint returns a JSON object. Each root property is the technical name of an application module. This name is also the value referenced in dependency targets.

## 3. Understanding the JSON Structure of the Module Graph

According to the Spring Modulith endpoint structure, the main fields include:

| JSON path | Meaning |
| --- | --- |
| $.{moduleName} | Object describing an application module, where moduleName is its technical name. |
| $.{moduleName}.displayName | Display name of the module. |
| $.{moduleName}.basePackage | Base package of the module. |
| $.{moduleName}.parent | Parent module name if this is a nested module; optional field. |
| $.{moduleName}.nested | List of nested modules if any; optional field. |
| $.{moduleName}.dependencies[] | List of outgoing dependencies of the module. |
| $.{moduleName}.dependencies[].target | Technical name of the depended-upon module. |
| $.{moduleName}.dependencies[].types[] | Dependency types pointing to the target module. |

Documented dependency types include:

- **DEFAULT:** regular type/reference-level dependency.
- **USES_COMPONENT:** dependency through a Spring bean/component.
- **EVENT_LISTENER:** dependency arising because the module listens to an event from another module.

A module can have multiple dependencies on the same target, and a dependency can carry multiple types. Therefore, do not assume a target has only one relationship type.

### 3.1. Simple JSON Example

Suppose the application has an orders module and an inventory module. The orders module uses a component exposed by inventory:

~~~json
{
  "orders": {
    "basePackage": "com.acme.shop.orders",
    "displayName": "Orders",
    "dependencies": [
      {
        "target": "inventory",
        "types": [
          "USES_COMPONENT"
        ]
      }
    ]
  },
  "inventory": {
    "basePackage": "com.acme.shop.inventory",
    "displayName": "Inventory",
    "dependencies": []
  }
}
~~~

How to read it:

- Root keys orders and inventory are the technical names of the two modules.
- basePackage indicates the root package used to detect the module.
- displayName is the human-friendly name for display.
- orders.dependencies has one dependency pointing to inventory.
- Dependency type USES_COMPONENT indicates the relationship was detected through a component.

### 3.2. Example with an Event Listener

Suppose notifications listens to an event published by orders. The module graph represents a dependency from the listening module to the module owning the event:

~~~json
{
  "orders": {
    "basePackage": "com.acme.shop.orders",
    "displayName": "Orders",
    "dependencies": []
  },
  "notifications": {
    "basePackage": "com.acme.shop.notifications",
    "displayName": "Notifications",
    "dependencies": [
      {
        "target": "orders",
        "types": [
          "EVENT_LISTENER"
        ]
      }
    ]
  }
}
~~~

It is important to read dependencies in the direction from the module declaring the dependency to its target. When testing, verify this edge direction against the intended architecture rather than inferring it backward from the event name.

### 3.3. Nested Modules

If the application uses nested application modules, the JSON may include parent and nested:

~~~json
{
  "orders": {
    "basePackage": "com.acme.shop.orders",
    "displayName": "Orders",
    "nested": [
      "orders.internal"
    ],
    "dependencies": []
  },
  "orders.internal": {
    "basePackage": "com.acme.shop.orders.internal",
    "displayName": "Internal order processing",
    "parent": "orders",
    "dependencies": []
  }
}
~~~

parent and nested are optional metadata. Tests for applications that do not use nested modules should not require these fields to appear. If nested modules are part of the application's architectural contract, test parent/nested explicitly according to the desired structure.

## 4. Distinguishing Three Testing Layers

When working with the module graph, identify what the test is protecting:

| Test type | What does it verify? | How to implement |
| --- | --- | --- |
| JSON endpoint contract | Does the endpoint return JSON with the expected structure and required metadata? | MockMvc or HTTP integration test |
| Graph consistency | Do dependency targets exist, are types valid, and are edges oriented correctly? | Traverse JSON with Jackson or JSONPath |
| Architecture verification | Are there cycles, internal package accesses, or dependencies violating rules? | ApplicationModules.verify() |

These three layers complement one another:

- Endpoint JSON contract protects the interface consumed by other tools.
- Graph consistency verifies the internal coherence of the response.
- Architecture verification checks the source code structure against Spring Modulith rules.

An endpoint returning HTTP 200 JSON does not prove the module architecture matches design intent. Conversely, ApplicationModules.verify() succeeding does not prove the Actuator endpoint is exposed and returning the right JSON.

## 5. Preparing Dependencies and Configuration for Tests

Gradle example for an application using Spring MVC:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Versions should be managed by compatible Spring Boot and Spring Modulith BOMs. If the application already includes the Insight starter, you do not need to re-add components already provided by the starter.

In the test profile, expose the modulith endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,modulith
~~~

Spring Boot does not expose every Actuator endpoint over HTTP by default. Adding the dependency only registers the endpoint; exposure configuration determines whether the endpoint appears on the web.

You can place this property in application-test.yml or in the test annotation:

~~~java
@TestPropertySource(properties =
    "management.endpoints.web.exposure.include=health,modulith")
~~~

Do not change production security configuration just to make testing the endpoint easier. If the application uses Spring Security, tests must send appropriate authentication credentials or use test-specific security configuration.

## 6. Testing the Endpoint with MockMvc and Jackson

With Spring Boot Test, you can start the ApplicationContext and use MockMvc to call the endpoint within the same test context. Jackson JsonNode helps inspect the JSON structure without depending on property order.

The example below assumes the application has an orders module depending on an inventory module via a Spring component:

~~~java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.ArrayList;
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class ModulithJsonEndpointTests {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void exposesModuleGraphAsJson() throws Exception {
        MvcResult result = mockMvc.perform(get("/actuator/modulith"))
            .andExpect(status().isOk())
            .andReturn();

        assertThat(result.getResponse().getContentType())
            .contains("json");

        JsonNode graph = objectMapper.readTree(
            result.getResponse().getContentAsString()
        );

        assertThat(graph.isObject()).isTrue();
        assertThat(graph.has("orders")).isTrue();
        assertThat(graph.has("inventory")).isTrue();

        JsonNode orders = graph.path("orders");

        assertThat(orders.path("displayName").asText())
            .isEqualTo("Orders");

        assertThat(orders.path("basePackage").asText())
            .isEqualTo("com.acme.shop.orders");

        assertThat(orders.path("dependencies").isArray())
            .isTrue();

        JsonNode inventoryDependency = null;

        for (JsonNode dependency : orders.path("dependencies")) {
            if ("inventory".equals(dependency.path("target").asText())) {
                inventoryDependency = dependency;
                break;
            }
        }

        assertThat(inventoryDependency).isNotNull();

        List<String> types = new ArrayList<>();
        inventoryDependency.path("types")
            .forEach(type -> types.add(type.asText()));

        assertThat(types).contains("USES_COMPONENT");
    }
}
~~~

The test above verifies:
1. The endpoint can be called and returns HTTP 200.
2. The response has a JSON content type.
3. The graph contains the orders and inventory modules.
4. Metadata for orders matches the expected package and display name.
5. The dependency from orders to inventory exists.
6. The dependency types include USES_COMPONENT.

Package and module names in the example must be replaced with your application's real structure. Do not copy the example values verbatim into a project and expect the test to run if the module graph does not have matching modules.

## 7. Testing Link Discovery at the Actuator Root

Beyond the JSON endpoint itself, you can confirm that the Actuator root advertises the modulith link. This helps catch cases where the endpoint exists in the application but is not properly exposed:

~~~java
@Test
void actuatorRootAdvertisesModulithEndpoint() throws Exception {
    MvcResult result = mockMvc.perform(get("/actuator"))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode root = objectMapper.readTree(
        result.getResponse().getContentAsString()
    );

    assertThat(root.path("_links").has("modulith")).isTrue();

    String href = root.path("_links")
        .path("modulith")
        .path("href")
        .asText();

    assertThat(href).endsWith("/actuator/modulith");
}
~~~

This test verifies endpoint discovery through the Actuator hypermedia response. If the application customizes base path, context path, or management port, adjust the assertion to match the actual URL or simply check that the link relation exists.

## 8. Verifying That Every Dependency Target Exists

A useful general check is to traverse the entire graph and verify that every dependency target points to a module declared at the root.

~~~java
@Test
void everyDependencyTargetReferencesAnExistingModule() throws Exception {
    MvcResult result = mockMvc.perform(get("/actuator/modulith"))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode graph = objectMapper.readTree(
        result.getResponse().getContentAsString()
    );

    var modules = graph.fields();

    while (modules.hasNext()) {
        var entry = modules.next();
        String moduleName = entry.getKey();
        JsonNode module = entry.getValue();
        JsonNode dependencies = module.path("dependencies");

        assertThat(dependencies.isArray())
            .as("dependencies of module " + moduleName)
            .isTrue();

        for (JsonNode dependency : dependencies) {
            String target = dependency.path("target").asText();

            assertThat(target).isNotBlank();
            assertThat(graph.has(target))
                .as("target " + target + " referenced by " + moduleName)
                .isTrue();

            assertThat(dependency.path("types").isArray())
                .isTrue();

            List<String> types = new ArrayList<>();
            dependency.path("types")
                .forEach(type -> types.add(type.asText()));

            assertThat(types).isNotEmpty();
        }
    }
}
~~~

This test does not hard-code every edge of the graph. It protects the basic consistency of the JSON response: every dependency must have a target and the target must exist in the graph. It is useful when an application frequently adds new modules.

If you need to protect a critical relationship, you should still keep specific tests such as orders depending on inventory. A generic test cannot know which relationships are valid according to business requirements.

## 9. Verifying Dependency Types

Dependency types indicate the nature of an edge in the module graph. You can verify that the types belong to the set documented by Spring Modulith:

~~~java
@Test
void dependencyTypesUseSupportedValues() throws Exception {
    MvcResult result = mockMvc.perform(get("/actuator/modulith"))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode graph = objectMapper.readTree(
        result.getResponse().getContentAsString()
    );

    List<String> allowedTypes = List.of(
        "DEFAULT",
        "USES_COMPONENT",
        "EVENT_LISTENER"
    );

    graph.fields().forEachRemaining(entry -> {
        JsonNode dependencies = entry.getValue().path("dependencies");

        dependencies.forEach(dependency ->
            dependency.path("types").forEach(type ->
                assertThat(allowedTypes).contains(type.asText())
            )
        );
    });
}
~~~

This test checks the enum values of dependency types. If you upgrade Spring Modulith and a new version adds a type, the test will flag the contract change for the team to review proactively. If the goal is to allow new enum values without immediate test edits, you can drop the allowlist assertion and simply verify that types is a non-empty array.

## 10. Do Not Depend on JSON Ordering

JSON objects should not be tested by property position. Module order at the root or dependency order inside arrays can vary depending on module discovery or how the serializer builds the response.

You should:

- Use JsonNode.path("orders") or JSONPath by module name.
- Find dependencies by target value rather than assuming the first dependency is inventory.
- Check types as a set of values instead of comparing verbatim JSON strings.
- Assert parent/nested only when the application actually uses nested modules.
- Avoid snapshotting the entire JSON if changing a displayName or adding a valid module would break the test unnecessarily.

Snapshots can be useful when the JSON is a versioned public contract, though they require deliberate review whenever the module graph changes. For internal testing, meaningful field-level assertions are usually easier to maintain.

## 11. Verifying Architecture with ApplicationModules.verify()

The JSON endpoint reflects the graph exposed by the application. To verify architectural rules at build time, use the ApplicationModules API:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleStructureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The verify() method performs the default architectural checks, including:

- No dependency cycles at the application module level.
- Other modules only access exposed API packages, not internal packages of closed modules.
- If allowedDependencies are declared, dependencies must adhere to the allowed list.
- Additional checks may apply depending on dependencies and VerificationOptions.

This is an architecture test running against the codebase; it does not call the Actuator endpoint and does not test JSON serialization. Both types of tests should be kept if the application uses the module graph JSON as an interface for runtime tools.

## 12. Handling Failing Test Scenarios

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| GET /actuator/modulith returns 404 | Missing Spring Modulith Actuator dependency or endpoint not exposed | Check dependencies and management.endpoints.web.exposure.include |
| Actuator root lacks modulith link | Endpoint not registered or not exposed over web | Check Actuator discovery response and endpoint config |
| GET returns 401/403 | Spring Security blocks the management endpoint | Send authentication credentials in the test and review management policy |
| JSON lacks expected module | Wrong base package, module not detected, or test boots a different application class | Check application root package and module detection |
| basePackage changed | Package refactoring or module boundary changed | Review architectural change and update expectation if intentional |
| dependencies is empty | Module has no detected dependencies or test expects the wrong direction | Check code references, bean dependencies, and event listeners |
| Target missing from root | Response violates contract or graph has unexpected data | Print response on test failure and verify module metadata |
| Dependency type differs from expected | Relationship changed from bean reference to event listener or vice versa | Review architecture and generated dependency type |
| MockMvc cannot reach endpoint on separate management port | Management server runs on a different port/context than the mock web context | Use RANDOM_PORT and HTTP client test against the management port |
| Test passes but architecture is still wrong | Only endpoint response was tested, not source architecture rules | Add ApplicationModules.verify() |

When a test fails, read the actual JSON response and check Actuator configuration before changing assertions. Do not relax assertions just to make tests pass if dependency changes have not been reviewed.

## 13. Securing the Endpoint and Architectural Data

The module graph JSON can reveal:
- Module names and internal package names.
- Component boundaries and dependency relationships.
- Which modules use components or listen to events from other modules.
- Nested module structure.

This information is helpful for operations, but does not necessarily belong on the public Internet. In production:

- Expose the modulith endpoint only on the necessary management interface/admin network.
- Apply authentication and authorization to Actuator endpoints.
- If using a separate management port, configure appropriate firewall/network policies.
- Do not rely on obscure URLs to protect the endpoint.
- Grant module graph read access only to tools and users that need it.
- Use a test profile to expose the endpoint for testing without widening production exposure.

Tests should verify that the endpoint is reachable in the test context. Production security policies should be tested separately against the application's actual configuration.

## 14. Integrating Module Graph Tests into CI

A CI pipeline can run in the following order:

1. Compile and run unit tests.
2. Run ApplicationModules.verify() to check code boundaries.
3. Start the Spring Boot test context and test GET /actuator/modulith.
4. Verify required modules, dependency targets, and dependency types.
5. Save the JSON response on test failure to aid change review.
6. Review module graph diffs when a pull request changes packages or dependencies.
7. Accept graph changes only when they reflect the intended architecture and have been reviewed by module owners.

You can maintain a small set of expectations for core modules. It is not necessary to hard-code the entire graph if modules are added frequently; general invariant tests reduce maintenance cost.

A dependency change can be valid, for example when the notifications module begins listening to an OrderPlaced event. However, if a module unexpectedly accesses an internal package of another module, ApplicationModules.verify() should catch the violation at the build step.

## 15. Module Graph JSON Testing Checklist

| Item | Passing condition |
| --- | --- |
| Dependency | Actuator and Spring Modulith Actuator support or Insight starter present |
| Exposure | Test profile exposes the modulith endpoint |
| HTTP response | GET /actuator/modulith returns 2xx |
| Content type | Response is recognized as JSON |
| Root object | Each property corresponds to a module technical name |
| Module metadata | displayName and basePackage match expectations |
| Dependency array | Each module has dependencies as an array |
| Dependency target | Target points to a module present in the root graph |
| Dependency types | Types is an array containing appropriate types |
| Nested modules | parent/nested checked if used by the application |
| JSON ordering | Tests do not depend on property or dependency ordering |
| Architecture | ApplicationModules.verify() runs separately in build/test |
| Security | Endpoint is restricted to the appropriate management interface |
| CI | Graph contract is verified and changes are reviewed |

## 16. Takeaway

**GET /actuator/modulith provides JSON describing application modules and outgoing dependencies.** Root keys are module technical names; metadata includes displayName, basePackage, and optional nested fields; each dependency has a target and types such as DEFAULT, USES_COMPONENT, or EVENT_LISTENER.

Use MockMvc and Jackson to verify the HTTP contract, required modules, critical dependencies, and consistency of all targets. Avoid comparing entire JSON payloads by order or requiring optional fields to appear when the application does not use nested modules.

Combine endpoint testing with ApplicationModules.verify() to protect both the JSON interface and source code architectural rules. Putting both layers of checks into CI detects module graph changes early and ensures those changes are reviewed before deployment.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Application Module Actuator, the /actuator/modulith path, and module graph JSON structure.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): ApplicationModules.verify(), dependency cycles, API package access, and allowed dependencies.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): test support for application modules and test bootstrapping.
- [Spring Boot — Actuator API](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure, web endpoints, and management configuration.
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): Spring Boot test support, application context, and MockMvc integration.
- [Jackson — Tree Model](https://github.com/FasterXML/jackson-databind): parsing JSON into JsonNode to verify response structure.

> **Version note:** JSON fields and dependency types in this lesson are based on current Spring Modulith documentation. Cross-check the documentation for the version managed by your project's BOM when upgrading. If the application uses a separate management port or custom security, replace MockMvc with an HTTP integration test suited to the actual topology.

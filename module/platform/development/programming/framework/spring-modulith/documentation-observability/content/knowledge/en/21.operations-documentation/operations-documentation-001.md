# Documenting the modulith endpoint for operators

When operating a Spring Boot application using Spring Modulith, the on-call engineer needs to know which application modules the application is split into and how those modules depend on one another. When a release changes module boundaries, this information helps the operations team verify against the intended architecture, investigate integration failures, and route issues to the right module owner team.

Spring Modulith provides an **Actuator endpoint named `modulith`** to expose the application module structure as JSON. Operators can call this endpoint after deployment to inspect module names, base packages, parent/child modules, and the dependencies detected by Spring Modulith.

This lesson belongs to the **Operations Documentation** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` course. The course uses Spring Modulith to generate documentation for application module boundaries and observe interactions between parts of a Spring Boot application through module graphs, Actuator, event metrics, tracing, and context propagation. This lesson focuses on how to enable, access, read, and use the `modulith` endpoint in operational workflows; it also clarifies what information the endpoint provides, what it does not provide, and how it must be secured.

After this lesson, you will be able to:

- Explain the purpose of the `GET /actuator/modulith` endpoint.
- Choose the appropriate dependency to enable the Application Module Actuator.
- Configure endpoint exposure via Spring Boot Actuator.
- Read JSON fields for modules, packages, dependency targets, and dependency types.
- Use the output to perform quick architecture checks on a deployment.
- Distinguish the module structure endpoint from module traces, event metrics, and architecture verification.
- Troubleshoot 404, 401/403 errors, missing modules in JSON, or results that do not match the expected architecture.
- Secure the endpoint because internal structural data can be sensitive to the organization.

> **Version scope:** examples are based on Spring Boot 3.5.x and Spring Modulith 1.4.x. In current Spring Modulith versions, the endpoint ID is `modulith`, so the default URL is `/actuator/modulith`. Some older Spring Modulith versions used the endpoint ID `applicationmodules`; check the documentation for your exact version if operating a legacy system. If `management.endpoints.web.base-path`, context path, or management port is changed, the actual URL also changes.

## 1. What need does the modulith endpoint solve?

Spring Modulith analyzes the package structure and metadata of the application to identify application modules and the dependencies between them. The `modulith` endpoint exposes that model via Spring Boot Actuator so operational tooling can read it without accessing source code or running architecture tests on a developer machine.

For example, an e-commerce application has these modules:

```text
com.example.shop
├── order
├── inventory
├── payment
└── notification
```

Operators may need to answer questions such as:

- Does the running instance detect all four modules?
- Does the `order` module have dependencies on `inventory` and `payment` as expected in the architecture?
- Does the `notification` module depend on the event-publishing module `order`?
- Did a new dependency between two modules appear after the latest release?
- Did a module have its base package or technical name changed?

The endpoint returns JSON describing the module arrangement detected by Spring Modulith. This is **runtime structural information**, suitable for operational checks and lookups.

### What the endpoint is not

The `modulith` endpoint is not:

- A Swagger/OpenAPI endpoint describing the application's REST API.
- A complete catalog of domain events, event schemas, or event payloads.
- A dashboard counting module invocations or processing durations.
- A trace of a specific request.
- A mechanism that automatically validates whether all architectural rules are satisfied.
- Human-written business documentation explaining each module.

Combine the endpoint with architecture documentation, `ApplicationModules.verify()` tests, module traces, event metrics, and application runbooks for a complete picture.

## 2. Enabling the Application Module Actuator

There are two common options.

### Option A: add standalone actuator support

For an application that already has Spring Boot Actuator, add the runtime dependency `spring-modulith-actuator`:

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
</dependencies>
```

The `spring-boot-starter-actuator` dependency provides the general Actuator infrastructure. `spring-modulith-actuator` registers the endpoint to expose the module structure.

### Option B: use the Spring Modulith Insight starter

If the application needs both the module endpoint and observability for module interactions, you can use `spring-modulith-starter-insight`:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
```

The Insight starter includes Spring Modulith's actuator and observability support. The application still needs an appropriate exporter/bridge dependency if you want to send traces to an external monitoring tool.

**Choose one integration approach that fits your project.** There is no need to add both `spring-modulith-actuator` and `spring-modulith-starter-insight` just to get the endpoint. Manage versions using the Spring Modulith BOM or dependency management compatible with your Spring Boot line; do not mix different Spring Modulith versions manually.

If the project only needs to publish the module structure, Option A is usually sufficient. If you want to observe runtime interactions with Micrometer spans and event metrics, Option B is more convenient.

## 3. Exposing the endpoint via Spring Boot Actuator

Adding the dependency does not mean the endpoint is automatically opened over HTTP. Spring Boot Actuator only exposes configured endpoints.

Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,modulith
```

If an endpoint list already exists, append `modulith` to the existing list instead of overwriting endpoints already used by the application.

With the default configuration, Actuator uses the base path `/actuator`, so the URL is:

```text
http://localhost:8080/actuator/modulith
```

If the application runs with a different context path, management port, or base path, the URL will change. For example:

```yaml
server:
  servlet:
    context-path: /shop

management:
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,modulith
```

When this configuration is applied, the endpoint may reside at `/shop/manage/modulith` on the server port, unless the management server is separated by another configuration. Always obtain the actual URL from the running environment rather than assuming every application uses `/actuator`.

### Discovering the endpoint from the Actuator root

If Actuator web discovery is enabled and the root endpoint is accessible, call:

```http
GET /actuator
```

The `_links` section publishes the exposed endpoints. With Spring Modulith actuator support, you may see a link similar to:

```json
{
  "_links": {
    "self": {
      "href": "http://localhost:8080/actuator",
      "templated": false
    },
    "health": {
      "href": "http://localhost:8080/actuator/health",
      "templated": false
    },
    "modulith": {
      "href": "http://localhost:8080/actuator/modulith",
      "templated": false
    }
  }
}
```

The example above is an illustrative response. The actual link list depends on which endpoints are enabled, discovery configuration, and security.

## 4. Calling the endpoint in operational workflows

### Calling with curl

Locally:

```bash
curl --fail --silent --show-error \
  http://localhost:8080/actuator/modulith
```

In environments requiring a bearer token, use a token provided by the secrets system:

```bash
curl --fail --silent --show-error \
  -H "Authorization: Bearer $OPS_TOKEN" \
  "$ACTUATOR_BASE_URL/actuator/modulith"
```

Do not hardcode tokens directly in committed scripts, shared shell history, or pipeline logs.

### Calling with PowerShell

```powershell
$uri = "http://localhost:8080/actuator/modulith"
Invoke-RestMethod -Uri $uri -Method Get
```

If the endpoint requires a bearer token, retrieve the token from the environment's secret store and pass it via the header according to your organization's security workflow. Do not paste production tokens into shared terminal transcripts.

### Calling in Kubernetes or container environments

Operators typically access it through an internal service, port-forward, or controlled management ingress. Example port-forward for a selected pod/service:

```bash
kubectl port-forward service/shop-modulith 8081:8080
curl --fail --silent --show-error \
  http://localhost:8081/actuator/modulith
```

Service names and ports are examples only. Use the exact namespace, workload, and service port of your cluster. Do not create a public ingress for the endpoint merely for inspection convenience.

### Saving output per release

You can save the JSON output as an artifact attached to a release/deployment:

- Service name and environment.
- Image tag or release version obtained from the deployment system.
- Timestamp when the snapshot was captured.
- JSON returned from `/actuator/modulith`.
- Comparison result against the approved baseline.

The endpoint does not necessarily return the Git commit or image tag by itself. Collect release metadata from the deployment system and store it alongside the snapshot to avoid mixing up JSON from two releases.

## 5. Reading the JSON structure

The response is a JSON object. Each top-level key is the technical name of an application module.

Example:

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
  },
  "notification": {
    "displayName": "Notification",
    "basePackage": "com.example.shop.notification",
    "dependencies": [
      {
        "target": "order",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

How to read it:

- `inventory`, `order`, `payment`, `notification` are technical module names.
- `displayName` is the human-readable name.
- `basePackage` is the root package of the module.
- `dependencies` lists outgoing dependencies from the current module.
- `target` points to the module that the current module depends on.
- `types` indicates the detected dependency types.

In the example, `order` depends on `inventory` and `payment` via Spring beans; `notification` depends on `order` because it listens to events published by the `order` module.

### Key fields

| JSON path | Meaning | Operational usage |
| --- | --- | --- |
| `$.{moduleName}` | Technical name of the module | Cross-check the release's module inventory |
| `$.{moduleName}.displayName` | Display name | Used in documentation/runbooks |
| `$.{moduleName}.basePackage` | Base package | Detect changed packages/modules |
| `$.{moduleName}.parent` | Parent module name if nested module | Understand nested modules |
| `$.{moduleName}.nested` | List of nested modules if any | Verify hierarchical structure |
| `$.{moduleName}.dependencies[]` | Outgoing dependencies | See what the current module depends on |
| `$.{moduleName}.dependencies[].target` | Target module | Determine dependency direction |
| `$.{moduleName}.dependencies[].types[]` | Dependency types | Distinguish bean/type/event listener dependencies |

`parent` and `nested` are optional fields; not every module has them. A module with no dependencies may return an empty `dependencies` array.

## 6. Understanding dependency types

The endpoint may return one or more dependency types for the same target.

| Type | Meaning in the module model | Interpretation |
| --- | --- | --- |
| `DEFAULT` | Regular type-level dependency | The module references a type belonging to another module |
| `USES_COMPONENT` | Dependency via Spring bean/component | The module uses a Spring component provided by the target module |
| `EVENT_LISTENER` | Dependency created by an event listener | The current module listens to an event published by the target module |

Example:

```json
{
  "notification": {
    "displayName": "Notification",
    "basePackage": "com.example.shop.notification",
    "dependencies": [
      {
        "target": "order",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

Read the direction as: `notification` is the current module; `order` is the target module it depends on; `EVENT_LISTENER` indicates the dependency arises from listening to an event.

If the same module both uses a Spring bean and listens to events from a target, `types` can contain both `USES_COMPONENT` and `EVENT_LISTENER`.

**Do not reverse dependency direction.** `dependencies` belongs to the module being described. `target` is the module that it depends on, not a module calling it.

### Drawing module dependencies from JSON

From the response above, we can represent it as:

```mermaid
flowchart LR
    ORDER["order"]
    INVENTORY["inventory"]
    PAYMENT["payment"]
    NOTIFICATION["notification"]
    ORDER -->|"USES_COMPONENT"| INVENTORY
    ORDER -->|"USES_COMPONENT"| PAYMENT
    NOTIFICATION -->|"EVENT_LISTENER"| ORDER
```

The arrow represents dependency direction: the module at the tail of the arrow depends on the module at the head of the arrow. When reading diagrams in runbooks, always state this convention clearly to avoid confusing it with runtime call direction or event publication direction.

## 7. Using the endpoint to verify a deployment

The endpoint is most useful when used as a step in release and incident response workflows.

### Before release

1. Capture the module JSON snapshot from the current release.
2. Capture the snapshot from the artifact or staging environment of the upcoming release.
3. Compare the list of technical module names.
4. Compare `basePackage`, `parent`, and `nested`.
5. Compare dependency targets and dependency types.
6. Account for any new dependencies, renamed modules, or missing modules.
7. Store the comparison result with the release record.

### After production deployment

1. Confirm the correct workload and image version are running.
2. Call the endpoint using an operations account with read access.
3. Confirm the endpoint returns valid JSON.
4. Compare the runtime snapshot against the approved baseline for that release.
5. If differences exist, verify the image tag, module detection configuration, and rollout status.
6. Escalate to the module owner team if an unexpected dependency appears.

The endpoint does not automatically diff against a baseline or mark a release pass/fail. Operations teams need to use a JSON comparison tool or release pipeline to perform this step.

### Examples of changes to review

| Change in JSON | Questions to ask |
| --- | --- |
| New module appears | Is this an approved module in the release? |
| Expected module disappears | Was the module deleted/renamed, or did detection configuration change? |
| `basePackage` changes | Did the package layout or application root change? |
| New dependency appears | Is the module depending on an allowed API of the target? |
| `EVENT_LISTENER` disappears | Was the listener removed, moved to another module, or not detected? |
| Dependency type changes | Did the interaction mechanism between the two modules change? |
| `parent`/`nested` changes | Was the nested module structure redesigned and re-verified? |

A difference does not automatically mean a bug. Compare it against the approved architecture and the contents of the release changes.

## 8. Combining with module verification, traces, and event metrics

The `modulith` endpoint is one piece of the operational picture and does not replace other mechanisms.

| Mechanism | Question answered | When to use |
| --- | --- | --- |
| `GET /actuator/modulith` | Module names, packages, dependencies, nested structure | Check the currently published structure |
| `ApplicationModules.verify()` | Are structural and dependency rules valid? | Build/test/CI |
| Module observations/traces | Actual module calls within a request | Investigate latency, errors, and execution flow |
| `module.events.published` | Count of event publications | Monitor event activity |
| Module graph/documentation | Human-readable architecture overview | Design reviews and onboarding |

### The endpoint is not an architecture test

A valid JSON response only indicates that the endpoint has published the module model. It does not prove every dependency complies with the organization's architectural rules.

Use Spring Modulith tests, for example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`ApplicationModules.of(Application.class).verify()` checks the module rules supported by Spring Modulith in the detected model. Run tests in CI to catch violating dependencies before release. The runtime endpoint lets operators inspect the running build's structure; the two mechanisms complement each other.

### The endpoint is not a runtime trace

If `order` depends on `inventory`, the endpoint describes that dependency. It does not tell you which request just called `inventory`, how many milliseconds it took, or whether it failed. To answer runtime questions, use module spans/traces and metrics.

### The endpoint is not an event catalog

`EVENT_LISTENER` only shows that a dependency involves an event listener. The endpoint does not return a full list of event names, payload schemas, publication counts, or processing states. Use event metrics, the event publication registry, or separate event documentation for that information.

## 9. Notes on module detection and the running build

The module model is inferred from the application's package structure and Spring Modulith customizations. If the application uses custom module detection, named interfaces, or nested modules, those customizations must be present in production sources so the runtime endpoint reflects the exact model the application uses.

When the endpoint is missing modules or packages do not match expectations, check:

- Is the main application class located in the correct root package?
- Does the package structure of the running artifact match the design?
- Are `@ApplicationModule` annotations or package metadata packaged properly?
- Are module detection customizations in the source set built for production?
- Are any packages or nested modules excluded by configuration?
- Is the pod serving the request running the right release image tag?

Do not alter the module model just to make the endpoint match a desired diagram. First determine whether the endpoint data reflects the actual artifact and configuration.

## 10. Securing the endpoint in production

The module structure JSON may expose:

- Internal names and packages.
- How the application is partitioned into modules.
- Dependencies across business domains.
- Names of sensitive components or modules.
- Technical structural details the organization does not want made public.

Therefore, the endpoint should be treated as **internal administrative information**.

### Expose only necessary endpoints

Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,modulith
```

Do not expose all endpoints with `include: "*"` unless there is a clear justification, security controls, and risk assessment.

### Network and identity controls

- Allow access only from management networks, VPNs, bastions, or approved operations workloads.
- Protect the endpoint using Spring Security or the environment's security gateway.
- Require authentication and appropriate roles; do not let regular business users read the endpoint unnecessarily.
- Use TLS when accessing over the network.
- Do not expose the Actuator management port directly to the Internet.
- Audit administrative accesses if supported by the platform.
- Do not include module structure JSON in public logs or uncontrolled tickets.

**Exposure and authorization are two separate layers.** `management.endpoints.web.exposure.include` controls whether an endpoint is exposed over HTTP; it does not replace authentication/authorization configuration. Verify the actual security chain and network policies.

### Separating the management port

If the organization uses a separate management port, you can configure for example:

```yaml
management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,modulith
```

In this case, the endpoint is accessible via port `8081` instead of the application port. Secure the separate management listener and do not publish that port more broadly than necessary.

## 11. Common issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `GET /actuator/modulith` returns 404 | Missing dependency, endpoint not exposed, or different base path | Check runtime dependencies, Actuator config, and root links |
| `/actuator` does not contain `modulith` link | Endpoint not registered or not exposed | Check `spring-modulith-actuator`/Insight starter and `exposure.include` |
| Returns 401 | Request missing or has invalid authentication | Use an operations identity and valid credentials |
| Returns 403 | Authenticated identity lacks permission | Check roles/authorization policy |
| JSON is missing expected module | Artifact/detection config differs from baseline | Verify image tag, package root, and custom detection |
| Module unexpectedly has `dependencies: []` | Dependency not detected or module model differs from design | Check packages, bean wiring, and event listeners |
| `target` is unexpected | Misread dependency direction | Remember that the current module depends on `target` |
| Endpoint works locally but not in production | Dependency scope, profile, or security differs | Check runtime classpath and deployment config |
| JSON differs across pods | Incomplete rollout or multiple image versions running | Check pod/image tags and rollout status |
| Endpoint exposed to public network | Misconfigured exposure/network/security | Revoke public route, restrict network, and review access logs |

### 404 diagnostic workflow

```mermaid
flowchart TD
    A["GET /actuator/modulith returns 404"] --> B{"Is Actuator root accessible?"}
    B -->|No| C["Check management port, base path, and Actuator"]
    B -->|Yes| D{"Does root links include modulith?"}
    D -->|No| E["Check runtime dependencies and exposure.include"]
    D -->|Yes| F["Call the exact published href"]
    F --> G{"HTTP status?"}
    G -->|401/403| H["Check authentication and authorization"]
    G -->|404| I["Check context path, reverse proxy, and pod version"]
    G -->|200| J["Read JSON and compare against baseline"]
```

When encountering a 404, do not immediately change the endpoint ID. First check the Spring Modulith version and the links published by the Actuator root. Some very old versions used the endpoint ID `applicationmodules`, whereas newer versions use `modulith`.

## 12. Post-deployment module structure check runbook

The following brief procedure can be included in a release runbook:

1. **Identify the running build:** retrieve service, namespace, environment, and image tag from the deployment system.
2. **Determine the management URL:** use the actual base path, context path, and port.
3. **Authenticate:** use an operations account with read access to the endpoint.
4. **Call the endpoint:** `GET /actuator/modulith`.
5. **Verify HTTP status:** expect `200 OK` and valid JSON.
6. **Check the module list:** compare technical names and `basePackage`.
7. **Check dependencies:** verify whether `target` and `types` match the release architecture.
8. **Check nested modules:** verify `parent` and `nested` if the application uses nested modules.
9. **Compare with baseline:** check differences against the approved snapshot.
10. **Save evidence:** attach the JSON snapshot, image tag, timestamp, and review outcome to the release record.
11. **Escalate investigation:** if the structure is wrong, check the build artifact and module detection; if the structure is right but requests fail, switch to traces/metrics/logs for runtime investigation.

Checklist template:

| Check | Result to record |
| --- | --- |
| Correct service/environment/image tag | Confirmed / Pending |
| Endpoint returns `200 OK` | Pass / Fail |
| Module list matches baseline | Match / Differs |
| `basePackage` and nested structure | Match / Differs |
| Dependency target/types | Match / Needs review |
| JSON snapshot stored with release | Yes / No |
| Differences explained by module owner | Yes / Pending confirmation |

The endpoint does not automatically approve a release. Operators need to verify against the baseline and escalate differences to the appropriate owner.

## 13. Hands-on exercise: reading the modulith endpoint as an operator

**Context:** a Spring Boot application has the modules `order`, `inventory`, `payment`, and `notification`. You need to confirm the structure after deployment and investigate a new dependency.

1. Add `spring-boot-starter-actuator` and `spring-modulith-actuator`, or use `spring-modulith-starter-insight` if observability is also needed.
2. Expose `health,modulith` via Actuator web.
3. Start the application and call `GET /actuator`; confirm root links advertise `modulith`.
4. Call `GET /actuator/modulith`; save the JSON output.
5. Identify the technical name, display name, and base package of each module.
6. Read the `dependencies` of `order`; explain each `target` and `types`.
7. Read the `EVENT_LISTENER` dependency of `notification`; explain why the dependency direction is `notification` → `order`.
8. Compare the JSON against the previous release's baseline and flag the new dependency.
9. Run `ApplicationModules.verify()` in tests to check structural rules.
10. Trigger a request through `order`; use module traces to observe runtime calls and distinguish that data from the endpoint JSON.
11. Verify the endpoint is accessible only from the management network and authorized identities.
12. Write a short runbook containing the URL, authentication method, JSON fields to inspect, baseline, and escalation contacts when discrepancies arise.

**Completion criteria:** the operator can safely call the endpoint, read dependency directions accurately, compare module structures across releases, and know when to use architecture tests or traces for further investigation.

## References

- [Spring Modulith 1.4 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html): actuator dependency, `modulith` endpoint, JSON schema, and module observability.
- [Spring Modulith — ApplicationModulesEndpoint API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/actuator/ApplicationModulesEndpoint.html): endpoint ID and read operation of the application modules actuator.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, package arrangement, nested modules, and dependency model.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): exposing, accessing, and securing Actuator endpoints.
- [Spring Boot 3.5 — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html): base path, management port, and web endpoint configuration.

**Key takeaway:** `GET /actuator/modulith` exposes the module structure as JSON so operators can inspect the running application build. Read `dependencies` in the direction current module → `target`, compare against the release baseline, secure the endpoint on the management network, and use `ApplicationModules.verify()` along with traces/metrics for questions that structural JSON cannot answer.

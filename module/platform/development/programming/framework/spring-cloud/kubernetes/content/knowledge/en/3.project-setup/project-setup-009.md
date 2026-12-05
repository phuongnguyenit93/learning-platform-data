# Checking Auto-Configuration Conditions and Created Beans

## 1. Why Inspect Auto-Configuration?

Spring Boot can create many beans from dependencies and properties without application code calling them directly. With Spring Cloud Kubernetes, a starter can activate discovery, configuration sources, a Kubernetes client, Spring Cloud LoadBalancer, or refresh mechanisms. Looking only at `pom.xml` or `build.gradle` does not tell you:

- Which auto-configurations were loaded?
- Which conditions caused a configuration to be enabled or skipped?
- Which implementation is backing the `DiscoveryClient` bean?
- Is the application using Fabric8 or Kubernetes Java Client?
- Are ConfigMaps and Secrets read via the API or mounted files?
- Does LoadBalancer have a `ServiceInstance` source yet?
- Which beans were replaced by user-defined beans?
- Why is an expected bean missing or why are there multiple candidates?

Inspecting auto-configuration turns startup from "guessing dependencies" into observable evidence.

General flow:

```text
Starter on classpath
    -> auto-configuration is discovered
    -> class/property/bean/resource conditions are evaluated
    -> bean is created or skipped
    -> application uses discovery/config/load balancer
```

Passing conditions does not mean the business capability works yet. A bean can be created while API calls fail with `403`, discovery can start up while returning an empty instance list, or a ConfigMap can be read without beans refreshing. Each layer must be verified separately.

This lesson belongs to the **Project Setup** chapter of the **Spring Cloud Kubernetes** module. The goal is to know how to confirm starters and auto-configuration before diving deeper into RBAC, namespaces, the API server, or Kubernetes data.

## 2. Auto-Configuration Works Conditionally

An auto-configuration typically creates beans only when matching conditions are satisfied. Common condition types:

| Condition Type | Question Evaluated |
|---|---|
| Classpath | Do the required classes or dependencies exist? |
| Bean | Is a bean for this role already registered? Is creating a default bean permitted? |
| Property | Which properties enable, disable, or select an implementation? |
| Resource | Do specific files, classpath resources, or metadata exist? |
| Web application | Does the application have the matching context type? |
| Missing bean | Can a fallback bean be created because the user hasn't defined one? |

Conceptual example:

```text
Discovery starter present?
    |
    +-- No -> do not create integration DiscoveryClient
    |
    '-- Yes
         |
         +-- Matching client class present? -> continue
         +-- Discovery enabled? -> continue
         +-- No other DiscoveryClient present? -> create bean
         '-- Not met -> auto-configuration skipped
```

Conditions can depend on each other. A discovery starter may find the Kubernetes client class yet still skip bean creation because a property disabled discovery, the context type does not match, or another bean already occupies the same role.

When investigating, distinguish:

- **Matched:** conditions succeeded; the configuration or bean can apply.
- **Did not match:** conditions failed, so the bean was not created along that branch.
- **Unconditional:** configuration does not depend on a specific condition in the report.
- **Excluded:** auto-configuration was excluded from loading or explicitly excluded by the user.

## 3. Enabling Startup Diagnostics

Spring Boot can print condition details when debug mode is enabled:

```properties
debug=true
```

Or by starting the application with the flag:

```text
java -jar app.jar --debug
```

Debug logs typically include the Condition Evaluation Report. Exact formatting and verbosity vary by version, yet the reading goal stays the same: find the relevant configuration, see which conditions matched, and see why other branches were skipped.

Do not leave debug enabled permanently in production just for a one-time check. Startup logs can be verbose and may expose class names, properties, or environment details that should not be broadly exposed. Use an appropriate profile or test environment, then turn it off after collecting evidence.

When reading the report, search by capability keywords rather than only module names:

```text
Discovery
Kubernetes
Config
LoadBalancer
Client
Watcher
Refresh
Actuator
```

The report explains auto-configuration decisions, but does not replace connection error logs or RBAC checks.

## 4. Condition Evaluation Report: Reading from Outside In

A workflow for reading the report:

1. Identify the capability under inspection: discovery, config, or load balancing.
2. Locate the relevant auto-configuration class names.
3. Check the matched section to confirm which conditions succeeded.
4. Check the did-not-match section if a bean is missing.
5. Read the exact reason: missing class, mismatched property, existing bean, or incompatible context.
6. Cross-check against actual dependencies and properties.
7. Inspect the final bean in `ApplicationContext`.

Inference examples:

| Observation | Possible Interpretation |
|---|---|
| Discovery auto-configuration is absent | Missing starter, wrong module name, or outside release train |
| Configuration appears yet does not match | Enable/disable property, client class, or context condition unmet |
| Auto-configuration matches yet API calls fail | Bean was created; issue likely involves URL, TLS, token, RBAC, or network |
| Bean skipped due to unmet missing-bean condition | App or another library already registered a bean for that role |
| Multiple beans of the same type | Multiple implementations or manual configuration causing ambiguity |
| LoadBalancer bean exists yet no instances | Issue with `DiscoveryClient` source, service ID, or endpoint data |

Do not conclude "the starter is broken" just because one branch did not match. Auto-configurations often include multiple alternative branches; read the exact configuration and relevant conditions.

## 5. Actuator for Runtime Observation

### 5.1. Auto-Configuration Conditions

Actuator can expose the `conditions` endpoint to inspect the Condition Evaluation Report at runtime if enabled:

```properties
management.endpoints.web.exposure.include=health,info,conditions,beans
```

Typical URLs look like:

```text
/actuator/conditions
/actuator/beans
```

Context paths, management ports, and base paths can vary. Never expose diagnostic endpoints broadly to public networks. Protect them with network policies, authentication, and restricted exposure.

Different Spring Boot versions may format report structures differently. Look for configuration names, outcomes, and condition messages rather than coupling tooling to fixed JSON paths.

### 5.2. Bean Inventory

The `beans` endpoint lists beans in `ApplicationContext`, their scopes, types, resources, and selected dependency relationships. When investigating Spring Cloud Kubernetes, look for beans related to:

- `DiscoveryClient`
- `ReactiveDiscoveryClient` if the app is reactive
- `ServiceInstanceListSupplier`
- `LoadBalancerClient` or equivalent load balancer components
- `EnvironmentRepository`, property sources, or config data integrations
- Kubernetes client or client adapters
- Health indicators
- Application event listeners for refresh or watcher

Exact bean names can vary across versions. Bean type and implementation class usually matter more than guessing a fixed bean name.

Partial conceptual relationship example:

```text
DiscoveryClient implementation
    -> Kubernetes client adapter
    -> API server / cache
    -> ServiceInstance

LoadBalancer
    -> ServiceInstanceListSupplier
    -> DiscoveryClient
    -> HTTP client
```

A bean's existence only proves the context instantiated the object. Verify actual behavior through a safe call, health signal, or appropriate logs.

### 5.3. Health and Readiness

Actuator health helps separate application status from auto-configuration status:

```properties
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info,conditions,beans
```

You can configure startup, liveness, and readiness groups according to how the app runs on Kubernetes. Do not wire every API server error into liveness if that triggers continuous Pod restarts. Discovery or Config integrations may require the API during startup, yet policy for temporary API unavailability must be decided separately.

## 6. Inspecting Beans via Application Code

You can print matching beans in a local or test environment:

```java
@Component
class SpringCloudKubernetesBeanReport implements ApplicationRunner {

    private final ApplicationContext context;

    SpringCloudKubernetesBeanReport(ApplicationContext context) {
        this.context = context;
    }

    @Override
    public void run(ApplicationArguments args) {
        String[] names = context.getBeanNamesForType(
                org.springframework.cloud.client.discovery.DiscoveryClient.class);

        for (String name : names) {
            Object bean = context.getBean(name);
            System.out.printf("%s -> %s%n",
                    name, bean.getClass().getName());
        }
    }
}
```

This snippet should only be used in diagnostic or test environments. Do not dump the entire `ApplicationContext` in production because the output is large, can expose implementation details, and adds log noise. For reactive apps, also inspect the corresponding reactive `DiscoveryClient` type if the capability uses the reactive path.

You can assert a mandatory bean with an explicit check:

```java
@Component
class DiscoveryStartupCheck implements ApplicationRunner {

    private final ApplicationContext context;

    DiscoveryStartupCheck(ApplicationContext context) {
        this.context = context;
    }

    @Override
    public void run(ApplicationArguments args) {
        boolean present = context.getBeansOfType(
                org.springframework.cloud.client.discovery.DiscoveryClient.class)
                .values()
                .stream()
                .anyMatch(bean -> bean.getClass().getName()
                        .toLowerCase()
                        .contains("kubernetes"));

        if (!present) {
            throw new IllegalStateException(
                    "Expected a Kubernetes-backed DiscoveryClient");
        }
    }
}
```

This check is appropriate when the application strictly requires Kubernetes discovery. If discovery is only an optional capability, do not fail the entire application startup just because that bean is absent.

## 7. Verifying Which Client Is Used

Auto-configuration may wrap a Kubernetes client in an adapter. When you need to verify the implementation:

1. Check the class of the adapter or client bean in `beans`.
2. Inspect the build dependency graph for Fabric8 or Kubernetes Java Client artifacts.
3. Check integration startup logs.
4. Cross-check starter names against the release train.
5. Review properties used to select or configure the client.
6. Separate tests for startup, API calls, watches, and permission failures.

You can define a project-level dependency check:

```text
Expected: one primary client family
    |
    +-- Fabric8 artifacts appear for chosen starter
    '-- Kubernetes Java Client appears for chosen starter

Warning:
    both families appear due to transitive dependencies
    -> inspect auto-configuration and candidate beans
```

Having both libraries present is not always an error; another dependency might require one for its own purpose. The risk is not knowing which client Spring's integration uses or ending up with two beans competing for the same role.

Never write code directly against Fabric8 APIs and then expect to swap to Kubernetes Java Client with a one-line dependency change. The two clients have different models, lifecycles, exceptions, and watch mechanisms. If your application relies strictly on Spring abstractions, switching clients requires fewer code changes, yet still requires runtime verification.

## 8. Checking by Capability

### 8.1. Discovery

Questions and evidence to gather:

- Is a matching `DiscoveryClient` bean present?
- Does the condition report confirm that the starter and client class matched?
- Does the queried service ID have the right name and namespace?
- Are any `ServiceInstance` entries returned?
- Are ready endpoints filtered properly?
- Are API errors `401`, `403`, timeouts, or empty data?
- Are caches or watches synchronized?

A `DiscoveryClient` bean that exists yet returns an empty list may be caused by selectors, namespaces, Services lacking endpoints, filters, or RBAC. Do not stop investigating at the `beans` step.

### 8.2. ConfigMap and Secret

Check:

- Do property sources or config data locations appear in `Environment`?
- Does the condition report confirm that config integration matched?
- Are ConfigMaps/Secrets read via the API or mounted files?
- Does the ServiceAccount have permissions on the target resources and namespace?
- Which properties loaded, without logging Secret values?
- Do beans consuming those properties support refresh?

You can inspect property names or sources, but never print the entire `Environment` because Secrets may already be resolved into sensitive values. Mask values or log only a boolean confirming a property is present.

### 8.3. LoadBalancer

Check:

- Is a LoadBalancer bean or `ServiceInstanceListSupplier` present?
- Is the instance source linked to `DiscoveryClient`?
- Is the service ID in the URL or annotation accurate?
- Does LoadBalancer select ClusterIPs or individual instance addresses?
- Is the HTTP client integrated with LoadBalancer?
- Do retries, timeouts, and connection pools introduce unintended behavior?

A LoadBalancer bean can be created even when the discovery backend has no data. Therefore, test calling the service ID against a safe endpoint or verify that the supplier returns an expected list.

### 8.4. Configuration Watcher

Check:

- Is the watcher a separate workload or a bean inside the application?
- Does the watcher's ServiceAccount have `watch` permission on configuration sources?
- Does the application expose an endpoint or listener to receive notifications?
- Do refreshed beans actually read the updated values?
- When notifications fail, what is the retry or convergence mechanism?
- Do readiness/liveness probes react improperly to watcher errors?

Do not equate "watcher bean exists" with "dynamic configuration works." Test a non-sensitive configuration change end-to-end from source to runtime behavior.

## 9. Building a Deliberate Startup Verification Table

A structured table prevents changing multiple things at once:

| Step | Evidence | Conclusion |
|---|---|---|
| Dependency | Starter and BOM on matching line | Valid version baseline exists |
| Condition report | Auto-configuration matched | Know why configuration was applied |
| Beans | Bean type/implementation | Know what context instantiated |
| Properties | Property sources and flags | Know which settings enabled features |
| Connectivity | Logs/API timeouts/TLS | Know whether API server is reachable |
| RBAC | ServiceAccount permissions | Know whether requests are authorized |
| Data | Service, endpoints, ConfigMap, or Secret | Know whether backend holds valid data |
| Behavior | Safe call / test refresh | Know whether the feature truly works |

Each step answers a different question. Never use an earlier step's result as proof for a later step.

## 10. Common Diagnostic Mistakes

### "Having the dependency guarantees the bean exists"

Auto-configuration still depends on classpath, properties, other beans, resources, and context type. Read the condition report and bean list.

### "Having the bean means the API already works"

The bean may not have executed any requests yet. Tokens, TLS, URLs, RBAC, namespaces, and resource data still require verification.

### "Missing bean means the starter didn't load"

The bean might have been overridden by a custom bean, disabled by a property, or skipped by a condition. Check the did-not-match section before changing dependencies.

### "Enabling debug is enough for production investigation"

Debug mode emits verbose logs and can leak application structure. Use it in controlled ways alongside secured Actuator endpoints, metrics, and selective logging.

### "The beans endpoint can be left public"

`/actuator/beans` and `/actuator/conditions` reveal substantial internal detail. Expose them only within authenticated administrative boundaries.

### "Having LoadBalancer automatically gives discovery"

LoadBalancer requires a `ServiceInstance` source. `DiscoveryClient` or a supplier must provide valid data.

### "Refresh event succeeded means every bean updated"

The event is only one step in the chain. Beans, caches, connection pools, or clients may not support direct updates.

## 11. Recommended Practical Workflow

Suppose you create `order-service` with discovery and ConfigMap support:

1. Lock down the release train, BOM, and one Kubernetes client family.
2. Add only the discovery/config starters matching your requirements.
3. Start in a local or test cluster environment.
4. Enable `debug=true` during a controlled verification run.
5. Read the Condition Evaluation Report for discovery and config.
6. Inspect Actuator `conditions` and `beans` within a protected scope.
7. Verify the `DiscoveryClient` and Kubernetes client implementations.
8. Inspect property sources without printing Secret values.
9. Use a ServiceAccount with a least-privilege Role in the cluster.
10. Call a side-effect-free Service or inspect the returned instance list.
11. Test a non-sensitive ConfigMap change and observe refresh if enabled.
12. Record evidence, disable unnecessary debug/exposure, and lock configuration.

Decision diagram:

```text
Expected bean missing?
    |
    v
Does condition report list the corresponding configuration?
    |
    +-- No -> check starter, version, exclusions, properties
    |
    '-- Yes
          |
          v
      Why did it not match?
          |
          +-- Missing class -> check client/starter
          +-- Property -> check configuration
          +-- Bean already exists -> check override/wrong implementation
          '-- Context/resource -> check app type and environment

Bean exists yet feature fails?
    -> check connectivity -> RBAC -> namespace/data -> cache -> behavior
```

## 12. Pre-Readiness Checklist

- Were starters chosen by capability rather than blindly adding an "all" starter?
- Are Spring Boot, Spring Cloud, and Spring Cloud Kubernetes compatible?
- Is a single Kubernetes client family backing the main integrations?
- Did the Condition Evaluation Report confirm critical auto-configurations?
- Have actual bean types and implementations been documented?
- Does `DiscoveryClient` have a valid `ServiceInstance` source?
- Do ConfigMap/Secret sources appear without exposing sensitive values?
- Does LoadBalancer have an appropriate supplier and HTTP integration?
- Does the watcher have proper permissions, notifications, and convergence mechanisms?
- Do ServiceAccount, Role, and RoleBinding match real API requests?
- Are Actuator diagnostic endpoints secured and restricted in exposure?
- Do tests distinguish bean creation from runtime behavior?
- When the API server or resources are temporarily unavailable, does the app respond safely?

Auto-configuration helps Spring Boot wire starters into an `ApplicationContext`, yet system correctness is only confirmed by tracing from conditions and beans through connectivity, permissions, data, and runtime behavior. With Spring Cloud Kubernetes, this verification habit catches wrong starters, mixed clients, or over-provisioned features early.

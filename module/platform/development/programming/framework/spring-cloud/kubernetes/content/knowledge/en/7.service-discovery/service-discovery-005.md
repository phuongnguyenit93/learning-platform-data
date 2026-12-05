# Filtering Services by Labels and Supported Expressions

In the **Service Discovery** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains how to narrow down which Kubernetes Services an application should discover. The two primary tools are label filtering via `spring.cloud.kubernetes.discovery.service-labels` and Spring Expression Language (SpEL) expressions via `spring.cloud.kubernetes.discovery.filter`.

A namespace may contain business APIs, databases, monitoring components, and operational Services. If an application only needs to call the commerce API group, including every Service in discovery results introduces noise and increases the risk of picking the wrong target. Filters clearly define the set of Services relevant to the application, while also supporting intentional use of DiscoveryClient and Spring Cloud LoadBalancer.

After this lesson, you will be able to:

- Distinguish labels on a Service from labels on a Pod and a Service's selector.
- Write multi-label filters with an AND relationship.
- Use boolean-returning SpEL expressions to filter by Service name or metadata.
- Combine both filter types and predict outcomes using example tables.
- Verify the active configuration, DiscoveryClient output, and cases where services disappear unexpectedly.

The configuration examples below are for applications using Kubernetes DiscoveryClient directly against the Kubernetes API. Choose an implementation and dependencies compatible with your project's Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions. If using the DiscoveryServer model over HTTP, determine which component actually queries Kubernetes and owns the filter configuration; do not assume setting these properties on the HTTP client will alter the Service list on the server.

## 1. The filtered target is the Kubernetes Service

A Kubernetes Service has its own metadata and can select Pods via `spec.selector`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: commerce
  labels:
    app.kubernetes.io/part-of: commerce
    discovery.example.com/enabled: "true"
    tier: api
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

Three commonly confused locations serve different roles:

| Location | Example | Role |
| --- | --- | --- |
| `Service.metadata.labels` | `tier: api` | Attaches metadata to the Service; label-based discovery filters inspect this. |
| `Service.spec.selector` | `app: catalog` | Selects the Pods to which the Service directs traffic. |
| `Pod.metadata.labels` | `app: catalog` | Pod metadata; can be matched by a Service's selector. |

If you only put `discovery.example.com/enabled: "true"` on a Pod, the Service does not automatically inherit that label. Therefore, a filter requiring this label on the Service will still exclude the Service from discovery results, even if the Service points to healthy Pods.

When deploying via a Deployment, labels under `Deployment.spec.template.metadata.labels` are applied to the created Pods. They are not automatically copied to `Service.metadata.labels`. With Helm or manifest generators, inspect the rendered Service object to ensure labels appear in the right place.

Discovering a Service and successfully calling the application are two separate conditions. A Service may match every filter criterion yet have no ready endpoints, select the wrong Pods, or declare an unsuitable port. Metadata filters do not replace health checks and routing configuration.

## 2. How is the resulting Service set formed?

You can reason about the accepted Service set using this model:

```text
Service within DiscoveryClient's namespace scope and read permissions
    -> matches all required labels
    -> satisfies SpEL expression, if any
    -> belongs to the filter-accepted Service set
```

This is a logical model for reasoning about acceptance criteria. It does not guarantee every implementation issues the exact same API query or executes steps in the exact same place.

For a Service `s`, the combined condition can be written as:

```text
accepted(s) = inScope(s) AND labelsMatch(s) AND expressionMatch(s)
```

Where:

- `inScope(s)` depends on the discovered namespaces, scope configuration, and RBAC.
- `labelsMatch(s)` is true when the Service contains all configured key–value pairs.
- `expressionMatch(s)` is true when the configured expression evaluates to `true` on the Service.

When one filter type is not configured, it adds no exclusion condition. A broad expression cannot bring a Service outside the queried namespaces into the results, nor can it grant additional Kubernetes API read permissions.

Within the module's scope, ConfigMaps or Secrets may participate in supplying application configuration; Spring Cloud LoadBalancer can consume discovered instances. However, Service filtering is the responsibility of the discovery flow. You do not need Configuration Watcher just to enforce a static filter condition.

## 3. Filtering by one or more labels

### 3.1. Single label: accept only Services published for discovery

Configuration in `application.yml` of the calling application:

```yaml
spring:
  application:
    name: storefront
  cloud:
    kubernetes:
      discovery:
        service-labels:
          "[discovery.example.com/enabled]": "true"
```

Meaning: only accept Services whose `metadata.labels['discovery.example.com/enabled']` equals the string `true`.

Kubernetes labels have string values. Wrapping `"true"`, `"false"`, or numeric-looking values in quotes avoids YAML misinterpreting them as booleans or numbers. Dots and slashes in the key are part of the label key; do not split the key into nested properties.

In a Spring Boot configuration map, the key is written as `"[discovery.example.com/enabled]"`: the square brackets tell the configuration binder to preserve the key containing `/`, while the quotes ensure YAML parses the key properly. The actual label key in Kubernetes remains `discovery.example.com/enabled`, without brackets. Thus, the Service manifest in section 1 uses the raw label name, while the `service-labels` example uses bracketed key syntax. Quoting a key containing `/` without brackets can strip characters during map binding and cause the condition to fail to match.

`discovery.example.com/enabled` is an illustrative convention chosen for the system. Spring Cloud Kubernetes does not require this specific key. In a real environment, the operations team should choose a prefix under its own domain and use it consistently across manifests and application configuration.

### 3.2. Multiple labels: every pair must match

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        service-labels:
          "[app.kubernetes.io/part-of]": "commerce"
          "[discovery.example.com/enabled]": "true"
```

This configuration corresponds to the condition:

```text
part-of == "commerce" AND enabled == "true"
```

A Service carrying additional labels is still accepted. The filter requires the specified pairs to exist and match their values, not that the entire label map be identical to the configuration map.

| `part-of` on Service | `enabled` on Service | Label filter result |
| --- | --- | --- |
| `commerce` | `true` | Accepted |
| `commerce` | `false` | Excluded |
| `analytics` | `true` | Excluded |
| `commerce` | Missing key | Excluded |
| Missing key | `true` | Excluded |

The shortened keys in the table refer to `app.kubernetes.io/part-of` and `discovery.example.com/enabled`, respectively.

### 3.3. Do not put arbitrary selector syntax into the label map

`service-labels` is a key–value map for expressing exact label-match requirements. Do not treat it as a literal container for Kubernetes label selector expressions.

The following example does not express an OR operation:

```yaml
# Do not use this to express tier as api or worker.
spring:
  cloud:
    kubernetes:
      discovery:
        service-labels:
          tier: "api,worker"
```

The string `api,worker` is not interpreted as two alternative values. Similarly, do not place `in (...)`, `notin (...)`, `!=`, or regex strings into map values expecting the system to interpret them as operators.

If you need OR logic, missing-key checks, or combinations of Service name and labels, use a supported expression via the `filter` property. The `kubectl` selector syntax shown in the lab section is a different interface, not proof that `service-labels` accepts that entire syntax.

## 4. Filtering with SpEL expressions

### 4.1. Evaluation context and return type

The `spring.cloud.kubernetes.discovery.filter` property takes a SpEL expression. In the Service-filtering context, `#root` represents the Kubernetes Service object being evaluated by the implementation.

The examples in this lesson access basic metadata properties:

```text
#root.metadata.name
#root.metadata.labels
#root.metadata.labels['tier']
```

The root object is the Kubernetes client's Service model used by the implementation, not Spring Cloud's `ServiceInstance`. Therefore, do not write expressions assuming `#root.host`, `#root.port`, or `#root.isSecure()` exist in this context.

The expression must evaluate to a boolean condition. Across implementations using different Kubernetes clients, details of the root object type may vary. Prefer clear metadata properties and verify support against your chosen dependency version when applying to a project.

Do not pass a JSONPath, JSON Patch, CEL, or shell command string into `filter`. Nor is this the place for a literal Kubernetes label selector. A standalone regex does not become a Service filter expression on its own; pair it with an operator such as `matches`.

### 4.2. Filtering names with regex

Example accepting only Services whose name ends with `-api`:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        filter: "#root.metadata.name matches '^.+-api$'"
```

In this expression:

- `#root.metadata.name` reads the Service name.
- `matches` is SpEL's regex matching operator.
- `'^.+-api$'` requires a preceding name portion and an `-api` suffix.

`catalog-api` and `checkout-api` match; `catalog-worker` and `api` do not. The `-api` suffix is only a naming convention; it does not prove the Service actually serves an HTTP API or is healthy.

`#` starts a comment in YAML in unquoted contexts. Always wrap the expression in quotes or use a block scalar. The examples wrap the whole expression in double quotes, while strings inside SpEL use single quotes for readability.

### 4.3. Filtering label values safely when label metadata is absent

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        filter: >-
          #root.metadata.labels != null
          and #root.metadata.labels['tier'] == 'api'
```

`>-` is YAML's folded block scalar style that joins multiple lines into a single string. The line starting with `#root` inside this block is part of the expression, not a YAML comment.

The first check ensures the label map exists. The `and` operator short-circuits: when the left-hand side is false, the right-hand side is not evaluated. This prevents indexing into a null map. When the map exists but lacks the `tier` key, looking up the key returns null, and comparing with `'api'` does not match.

Labels containing dots or slashes can be read with map syntax:

```text
#root.metadata.labels['app.kubernetes.io/part-of'] == 'commerce'
```

Do not turn the bracketed lookup into property-access chaining such as `labels.app.kubernetes.io/part-of`; that no longer reads a single label key verbatim.

### 4.4. OR and grouping conditions

Suppose you want to accept Services whose `tier` is `api` or `worker`:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        filter: >-
          #root.metadata.labels != null
          and (#root.metadata.labels['tier'] == 'api'
          or #root.metadata.labels['tier'] == 'worker')
```

Parentheses clarify that the two alternatives belong to the same group. If combining with an additional name condition, continue using parentheses so readers do not have to guess operator precedence.

Simple, explainable conditions that can be predicted with a truth table are generally preferable to long expressions. Rely only on data accessors and operators supported by the deployed version; do not assume arbitrary beans, custom functions, or the full capabilities of a different SpEL context.

Keep expressions in configuration managed by the deployment team. Never assemble expressions from user request input for evaluation.

## 5. Combining labels and expressions in one configuration

The `storefront` application only needs to discover APIs belonging to the commerce system, published for discovery, and ending with `-api`:

```yaml
spring:
  application:
    name: storefront
  cloud:
    kubernetes:
      discovery:
        service-labels:
          "[app.kubernetes.io/part-of]": "commerce"
          "[discovery.example.com/enabled]": "true"
        filter: "#root.metadata.name matches '^.+-api$'"
```

The label filter specifies the business group and publication status. The expression adds the name requirement. A Service must satisfy both, not just one or the other.

Assuming all the following Services reside in the discovered namespace and DiscoveryClient has sufficient read permissions:

| Service Name | `part-of` | `enabled` | Labels match | Name matches | Accepted |
| --- | --- | --- | --- | --- | --- |
| `catalog-api` | `commerce` | `true` | Yes | Yes | Yes |
| `checkout-api` | `commerce` | `true` | Yes | Yes | Yes |
| `catalog-worker` | `commerce` | `true` | Yes | No | No |
| `payment-api` | `commerce` | `false` | No | Yes | No |
| `metrics-api` | `observability` | `true` | No | Yes | No |
| `legacy-api` | `commerce` | Missing key | No | Yes | No |

The table uses the shortened key names from earlier. Only `catalog-api` and `checkout-api` satisfy every condition. Appearing in the listing does not guarantee each Service has usable instances at call time.

If only `name matches ...` were enabled, `metrics-api` would also match by name. If only the label filter were enabled, `catalog-worker` would be accepted. Combined conditions should be designed from business requirements rather than piled on incrementally without knowing what each condition excludes.

## 6. Verifying with the Kubernetes API and DiscoveryClient

### 6.1. Inspect Service data first

The following commands are examples to practice in your cluster:

```bash
kubectl -n commerce get services --show-labels

kubectl -n commerce get services \
  -l 'app.kubernetes.io/part-of=commerce,discovery.example.com/enabled=true'

kubectl -n commerce get service catalog-api -o yaml
```

The comma in the `kubectl` selector expresses an AND relationship between the two label requirements. This command helps verify the label condition against live data; it does not evaluate Spring's SpEL expression.

Line continuation with `\` in the example is for Bash-style shells. When using PowerShell or another terminal, you can write each command on one line to avoid line-continuation differences.

If `kubectl` sees the Service while the application does not, do not jump to the conclusion that the filter is wrong: the account running `kubectl` may differ from the Pod's ServiceAccount. Verify the exact namespace and permissions granted to the application.

### 6.2. Reading live output from DiscoveryClient

In a development environment, add a small probe to an application that already has Kubernetes DiscoveryClient configured:

```java
import java.util.List;

import org.springframework.boot.ApplicationRunner;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DiscoveryProbeConfiguration {

    @Bean
    ApplicationRunner discoveryProbe(DiscoveryClient discoveryClient) {
        return args -> {
            List<String> serviceIds = discoveryClient.getServices();
            serviceIds.stream()
                    .sorted()
                    .forEach(id -> System.out.println("discovered=" + id));

            List<ServiceInstance> instances =
                    discoveryClient.getInstances("catalog-api");

            for (ServiceInstance instance : instances) {
                System.out.printf("catalog-api instance=%s:%d%n",
                        instance.getHost(), instance.getPort());
            }
        };
    }
}
```

The probe demonstrates two distinct observations:

1. `getServices()` shows which service IDs the client lists.
2. `getInstances("catalog-api")` shows the instances the client returns for a specific service ID.

This probe only prints the state at the moment the application runs startup initialization. It does not continuously watch changes and does not send HTTP requests to instances. Do not print full metadata or Secrets just to verify a filter condition.

In an application with multiple DiscoveryClients or a CompositeDiscoveryClient, check which bean is serving the call. If another client still returns a service ID with the same name, the aggregated output can mislead you about whether the Kubernetes filter is taking effect.

### 6.3. Check both listing and direct lookup behavior

Do not treat a filter as a promise that every discovery API or every implementation handles excluded names identically. For your project's version and actual call path, check at minimum:

| Observation | What to confirm |
| --- | --- |
| `getServices()` | Do the listed names match the expected set? |
| `getInstances("catalog-api")` | Does an accepted Service have instances with the right host and port? |
| `getInstances("catalog-worker")` | How does the active implementation behave on a direct lookup of an excluded name? |
| Calls via LoadBalancer | Does the actual call path use the intended DiscoveryClient and policy? |

How broadly filters apply across listing, caching, and specific-name lookups should be verified in the active implementation. Empty results from `getInstances()` can also come from missing endpoints or readiness conditions; do not attribute every empty result to SpEL.

If the goal is to prevent a workload from accessing a service, appropriate access controls are required. Omitting a Service name from `getServices()` does not stop an application from calling the Service's DNS address directly.

## 7. RBAC, namespaces, and update lifecycle

### 7.1. Filters do not grant resource read permissions

DiscoveryClient needs Kubernetes API permissions matching the implementation and enabled features. Reading Services, Endpoints, or EndpointSlices may require different resources and verbs. Filter configuration does not replace a Role, ClusterRole, or RoleBinding.

Standard Kubernetes RBAC is not a mechanism for granting read access based on whether a Service carries a particular label. If a ServiceAccount can list Services in a namespace, adding a label filter in the application does not narrow that API permission. Keep a clear distinction between the subset of data the application chooses to consume and the data permissions granted by the API server.

To verify permissions, someone with appropriate impersonation rights can run:

```bash
kubectl auth can-i list services \
  --as=system:serviceaccount:commerce:storefront \
  -n commerce
```

This is only an example checking `list` permission for Services. The `storefront` account, namespace, and resources checked must match your actual deployment; this result does not prove the entire discovery mechanism has sufficient permissions.

### 7.2. Changing Service labels and changing expressions are two kinds of changes

- **Changing labels on a Service:** Kubernetes resource data changes. When DiscoveryClient reflects it depends on the implementation's watch, informer, cache, or next query cycle.
- **Changing `service-labels` or `filter` configuration:** application configuration changes. Editing a source ConfigMap does not guarantee the running DiscoveryClient bean picks up the new condition.

For application configuration, the most predictable practice in labs is to update configuration and roll out the application through the existing deployment workflow. If the project uses configuration refresh, verify that the specific properties and beans involved support that lifecycle. Configuration Watcher can help notify configuration changes when set up appropriately, but do not assume it automatically recreates all discovery components.

In addition to the discovery layer's cache, paths using Spring Cloud LoadBalancer may maintain their own cache. Therefore, do not expect every call to shift targets immediately after a label edit. Observe both discovery output and live call paths along with the system's convergence time.

## 8. Diagnosing errors by symptom

| Symptom | Cause to check | Remediation |
| --- | --- | --- |
| Desired Service is not listed | Label placed on Pod, label missing on Service, or mismatched value | Inspect `Service.metadata.labels` and compare each key–value pair. |
| All Services disappear | Multiple labels form an overly strict AND condition, wrong namespace, or missing read permissions | Verify scope and permissions first, then evaluate each condition one by one. |
| OR condition does not work | Put string `api,worker` in the `service-labels` map | Use SpEL with two comparisons joined by `or`. |
| Expression throws errors on Services without labels | Accessing a null map or assuming the key always exists | Add a null check and clarify policy for missing keys. |
| Application logs expression parse or evaluation errors | Bad quotes, invalid SpEL syntax, nonexistent property access, or non-boolean result | Simplify the expression to a basic comparison, inspect the root error and Service type. |
| ConfigMap changed but filter condition did not | Configuration has not been reloaded or bean was not recreated | Verify the refresh mechanism; roll out through standard workflow if needed. |
| `getServices()` looks right but calls fail | No ready endpoints, wrong port, network issue, or cache not converged | Check instances, readiness, ports, and network path. |
| An excluded name still appears | Another client in aggregated results or config applied to the wrong component | Identify which DiscoveryClient and configuration environment are active. |

A valid expression returning `false` simply means the Service did not satisfy the condition. An invalid expression or one that fails evaluation is a configuration bug to fix; never design a system assuming all expression errors are silently coerced to `false`.

When investigating, start with a single concrete Service and a single simple condition. Only after confirming namespace, read permissions, and metadata values should you combine full conditions. This separates data-scope problems from expression syntax or logic bugs.

## 9. Conventions for maintainable filter design

### 9.1. Use labels for stable business meaning

Labels such as `app.kubernetes.io/part-of` or an internal publication key express intent far more clearly than inferring everything from Service names. The deployment team must ensure new Services carry the agreed labels; otherwise, label-requiring policies will deliberately exclude Services missing that metadata.

Filtering by name works well when naming conventions are stable, though renaming a Service can drop it from the discovered set. When changing naming conventions, audit both expressions and service ID call sites.

### 9.2. Keep expressions small and backed by example data

For each condition, document one accepted example and one excluded example in deployment notes. Whenever adding OR clauses, parentheses, or missing-key checks, update the expected truth table before rollout.

If a long expression is mimicking a complex service-group catalog, consider standardizing labels so most requirements can be expressed as key–value pairs. This reduces coupling to internal Kubernetes client object structures.

### 9.3. Use the right tool for each requirement

| Requirement | Appropriate component |
| --- | --- |
| Discover only relevant Services | DiscoveryClient label and SpEL filters |
| Select target Pods behind a Service | `Service.spec.selector` and Kubernetes-managed endpoints |
| Select an instance for an application call | Spring Cloud LoadBalancer with an appropriate instance supplier |
| Restrict Kubernetes API read permissions | RBAC scoped to necessary resources and namespaces |
| Control traffic between workloads | NetworkPolicy where supported, plus required authentication and authorization |
| Detect and apply configuration changes | Configuration, rollout, or refresh mechanism verified by the project |

Filters are only needed when an application genuinely uses Kubernetes API discovery and needs to narrow the dataset. An application that only calls a fixed Service DNS name may not need DiscoveryClient, LoadBalancer, or Configuration Watcher enabled for that requirement.

## 10. End-to-end lab exercise

Practice in a test namespace with an application that already has Kubernetes DiscoveryClient configured and the required read permissions. The steps below are guidance for learners, not live output from a specific cluster.

1. Create or select three test Services: `catalog-api`, `checkout-api`, and `catalog-worker`. Each Service has selectors and ports matching your test workloads.
2. Apply two labels to all three Services: `app.kubernetes.io/part-of=commerce` and `discovery.example.com/enabled=true`.
3. Apply the combined configuration from section 5 and redeploy the calling application.
4. Run the DiscoveryClient probe. For filtered listing, the expected set consists of `catalog-api` and `checkout-api`; `catalog-worker` is excluded by name.
5. Change `discovery.example.com/enabled` on `checkout-api` to `false`. Observe when the data change is reflected; once the system converges, this Service no longer satisfies the label filter.
6. Reset the label to `true`, then remove this key from `checkout-api`. Verify that a missing key also fails the label requirement.
7. In a separate test configuration, replace the suffix condition with the `tier` OR expression from section 4.4; apply matching labels and verify both OR branches as well as a missing `tier` case.
8. Separately verify calling `getInstances()` with an excluded name and calls through LoadBalancer if your application uses it. Record the behavior of the deployed version.
9. Restore the test environment's configuration and labels according to your team's procedure.

When recording results, separate four observations: Service data, active application configuration, the service ID list, and the instance list. A single passing or failing HTTP call is not enough to prove the entire filtering policy is correct.

## 11. Knowledge check

**Why is a Service not discovered even though the Pod has the required label?**

The filter evaluates labels on the Service. Pod labels only participate in selecting Pods when the Service's selector matches them; labels are not automatically copied between the two resource types.

**Do two keys in `service-labels` form an OR condition?**

No. Key–value pairs act as simultaneous (AND) conditions. To choose `tier=api` or `tier=worker`, use a boolean expression supporting `or` with explicit grouping.

**Why does an expression need to check `metadata.labels != null`?**

A Service does not necessarily have any labels. A null check combined with `and` prevents accessing a nonexistent map and clearly expresses that Services missing required metadata are excluded.

**Does hiding a Service name from discovery results block direct DNS calls?**

No. Discovery filters do not replace network controls, authentication, or authorization. Verify both the client's direct lookup paths and actual call paths during system design.

**Is Configuration Watcher required to use filters?**

Not for static filter configuration. Only add watch or refresh mechanisms when runtime updates are required and you have verified how the relevant components pick up new configuration.

By the end of this lesson, you should be able to explain why each Service is accepted or excluded using concrete facts: discovery scope, each required label, and the expression's boolean outcome. This forms the foundation for enforcing clear discovery policies and diagnosing changes when applications run on Kubernetes.

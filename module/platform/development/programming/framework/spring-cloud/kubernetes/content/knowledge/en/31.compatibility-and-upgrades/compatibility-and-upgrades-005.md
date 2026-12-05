# Assessing Impact When Switching Between Fabric8 and Kubernetes Java Client

In the **Compatibility and Upgrades** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson guides you through evaluating the impact of switching between the two client families used to integrate Spring applications with Kubernetes. The scope includes `DiscoveryClient`, ConfigMap/Secret sources, Spring Cloud LoadBalancer, Configuration Watcher, RBAC permissions, and Pod change observation.

The goal is to produce an evidence-based migration plan: knowing which dependencies must change, which code depends on the SDK, which behaviors must be re-measured, and when to roll back to the previous version. Successful compilation or a Pod in `Ready` state is not enough to confirm a client switch succeeded.

Examples use the `order-api` service in the `learning` lab namespace. Starter names and properties are illustrated per Spring Cloud Kubernetes 3.3 documentation; auto-configuration examples point specifically to tag `v3.3.3`. This is a reference baseline for explaining the mechanism, not a recommendation for every project to pick that version line. Illustrative Java code uses Java 17 or newer. When applying, cross-check documentation against the exact Spring Boot, Spring Cloud BOM, Spring Cloud Kubernetes, and resolved SDK versions of your project.

## 1. Identifying Exactly What Is Being Replaced

### 1.1. Two Libraries Call the Same Kubernetes API, Without Sharing a Java API

| Aspect | Fabric8 | Kubernetes Java Client |
| --- | --- | --- |
| Common artifact group | `io.fabric8` | `io.kubernetes` |
| Typical client type | `io.fabric8.kubernetes.client.KubernetesClient` | `io.kubernetes.client.openapi.ApiClient`, APIs such as `CoreV1Api` |
| Service model | `io.fabric8.kubernetes.api.model.Service` | `io.kubernetes.client.openapi.models.V1Service` |
| Typical calling style | Fluent DSL | Generated API/model classes and client utilities |
| Spring integration point | `fabric8`-family starters | `client`-family starters |

Fabric8 provides a fluent DSL for Kubernetes/OpenShift; Kubernetes Java Client is a Kubernetes Java client project. Distinguish these libraries from the JDK's `java.net.http.HttpClient`. [Fabric8 Project](https://github.com/fabric8io/kubernetes-client), [Kubernetes Java Client Project](https://github.com/kubernetes-client/java).

You cannot simply swap the `Service` import for `V1Service` and assume all operations, exceptions, serializers, and lifecycles remain identical. Conversely, if business code uses only Spring abstractions such as `DiscoveryClient`, that code may require far fewer changes.

```mermaid
flowchart TD
    A[Business code] --> B[DiscoveryClient, ServiceInstance, Environment]
    B --> C[Spring Cloud Kubernetes Implementation]
    C --> D{Selected client family}
    D --> F[Fabric8]
    D --> K[Kubernetes Java Client]
    F --> API[Kubernetes API Server]
    K --> API
    A -. if calling SDK directly .-> F
    A -. if calling SDK directly .-> K
```

Branches that call the SDK directly widen the migration scope. Spring abstractions reduce coupling to SDK Java types; they do not eliminate the need to verify discovery results, configuration, and dynamic updates.

### 1.2. Separating Independent Changes

Switching Fabric8 to Kubernetes Java Client changes the integration implementation. Upgrading Spring Boot, changing the Spring Cloud release train, upgrading the cluster, switching Endpoints to EndpointSlices, or migrating bootstrap to Config Data are separate changes.

If multiple changes must happen in the same release wave, document each change along with its corresponding evidence. Whenever possible, hold the remaining axes constant during the initial client switch so discrepancies are easier to explain.

Migrating in the reverse direction from Kubernetes Java Client back to Fabric8 follows the same process. The new target client is what must be re-verified; neither direction is inherently low-risk for every application.

## 2. Establishing a Baseline Before Editing Dependencies

### 2.1. Recording Compatibility Layers

| Layer | What to record | Why it matters |
| --- | --- | --- |
| JVM and Spring Boot | Build/runtime version, base image | Java, HTTP/TLS, and base library constraints |
| Spring Cloud | Release train, imported BOM | Spring-managed integration version set |
| Spring Cloud Kubernetes | Actual version of each module | Release-dependent auto-configuration and features |
| Kubernetes SDK | Resolved version of Fabric8 or `client-java` | Java API, serializers, transport, and client behavior |
| Kubernetes cluster | Server version, active APIs/resources | API availability, permissions, and returned payloads |

Use the Spring Cloud support table to pick the release train matching Spring Boot. Do not deduce that because an SDK runs against a cluster, the application's Spring combination is also supported. [Spring Cloud Supported Versions](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions).

Kubernetes Java Client has its own versioning rules and compatibility table. The client's major number is not a cluster minor number for direct comparison. [Kubernetes Java Client Versioning and Compatibility](https://github.com/kubernetes-client/java/wiki/2.-Versioning-and-Compatibility).

For Fabric8, read the documentation and migration guide for the exact target version. An SDK bump can change the HTTP implementation or Java API even without switching client families. [Fabric8 Migration Guide](https://github.com/fabric8io/kubernetes-client/blob/main/doc/MIGRATION-v7.md).

Do not manually override the SDK version just to grab the highest version number. If a security update is required, evaluate the patch, release notes, and compatibility across the entire dependency set; record every override alongside verification results.

### 2.2. Inventorying Features Actually Used

For `order-api`, build a table before switching:

| Question | Example evidence to collect |
| --- | --- |
| Does it call `DiscoveryClient`? | Call sites of `getServices()`/`getInstances()`, target service IDs |
| How are targets called? | Kubernetes DNS, LoadBalancer `POD`/`SERVICE` mode, fixed URLs |
| Where does configuration come from? | Kubernetes API, mounted volumes, or env vars |
| Are Secrets read via the API? | Enablement flags, sources, ServiceAccount, and permission scope |
| Who detects updates? | Separate Configuration Watcher, legacy reload, or rollout pipeline |
| Does it construct its own client? | Client beans, builders, customizers, or directly injected SDKs |
| Are there operations beyond config/discovery? | CRDs, OpenShift resources, leader election, or custom writes |
| How is update state measured? | Config revision, endpoint set, timestamps, errors, and latency |

If the application only calls Services via DNS and reads mounted configuration files at startup, it may not need a Kubernetes SDK inside the application at all. Spring Cloud Kubernetes provides useful integrations, but it is not a prerequisite for running Spring Boot on Kubernetes. [Spring Cloud Kubernetes Introduction](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/index.html).

### 2.3. Sample Inventory Commands

The commands below are guidelines for learners to run in their own Maven project, not an automated part of this lesson. With PowerShell:

```powershell
.\mvnw.cmd dependency:tree
.\mvnw.cmd dependency:tree '-Dincludes=org.springframework.cloud:*,io.fabric8:*,io.kubernetes:*'
rg -n 'io\.fabric8|io\.kubernetes|KubernetesClient|CoreV1Api|ApiClient|V1Service|ApiException|KubernetesClientException' src
rg -n 'spring-cloud-starter-kubernetes|io.fabric8|io.kubernetes' pom.xml
```

Use the corresponding command for your actual build system if no Maven wrapper is present. Inspect both direct and transitive dependencies from internal libraries. The filtered view helps spot client families; the full tree is needed to evaluate HTTP transport, logging, JSON, and related libraries.

Search commands are a candidate discovery step. Finding zero SDK imports does not rule out transitive dependencies, reflection configuration, test fixtures, or custom beans inside shared libraries.

## 3. Swapping Dependencies by Feature and Keeping One Starter Family

Spring Cloud Kubernetes 3.3 documentation requires choosing one client family; do not combine Fabric8 starters with Kubernetes Java Client starters in the same application. This also applies when a starter is pulled in transitively. [Starters Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html).

| Feature | Fabric8 | Kubernetes Java Client |
| --- | --- | --- |
| `DiscoveryClient` | `spring-cloud-starter-kubernetes-fabric8` | `spring-cloud-starter-kubernetes-client` |
| ConfigMap/Secret PropertySource | `spring-cloud-starter-kubernetes-fabric8-config` | `spring-cloud-starter-kubernetes-client-config` |
| Kubernetes-integrated Spring Cloud LoadBalancer | `spring-cloud-starter-kubernetes-fabric8-loadbalancer` | `spring-cloud-starter-kubernetes-client-loadbalancer` |
| All-in-one bundle | `spring-cloud-starter-kubernetes-fabric8-all` | `spring-cloud-starter-kubernetes-client-all` |

All starters belong to group `org.springframework.cloud`. LoadBalancer has its own pair of starters described in the [LoadBalancer documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html). For other specialized modules, check support in the exact release; do not guess artifact names by string substitution.

Suppose the application currently declares three Fabric8 starters for discovery, config, and load balancing. After removing them, the illustrative target dependency set is:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-loadbalancer</artifactId>
</dependency>
```

This is an illustrative dependency snippet, not a complete `pom.xml`. Versions come from the selected BOM. If the application only uses config, choose only the needed config starter; do not add discovery or an `-all` bundle just to make starting the migration easier.

After switching:

1. Re-verify resolved dependencies and the application's packaged artifact.
2. Find any old starter still pulled in via internal libraries; fix the dependency at the source or add a clearly scoped exclusion.
3. Confirm which beans/auto-configurations are actually active via startup logs or Spring Boot's condition evaluation report.
4. Distinguish an old SDK remaining on the classpath from an old implementation still active; both need explanation in the migration record.

Do not blindly delete every artifact of the old family if the application still has custom functionality depending on it. In that case, migrate that functionality or reorganize the integration boundary; keeping both Spring starter families is not a supported migration state according to the guidance above.

## 4. Classifying Code to Keep, Modify, or Isolate

### 4.1. Prefer Spring Abstractions When They Meet Requirements

This example uses only `DiscoveryClient` and `ServiceInstance`, so it imports models from neither SDK:

```java
package com.example.orders;

import java.util.Comparator;
import java.util.List;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Service;

@Service
public class EndpointCatalog {
    private final DiscoveryClient discoveryClient;

    public EndpointCatalog(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<Endpoint> find(String serviceId) {
        return discoveryClient.getInstances(serviceId).stream()
                .map(instance -> new Endpoint(
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.isSecure()))
                .distinct()
                .sorted(Comparator.comparing(Endpoint::host)
                        .thenComparingInt(Endpoint::port)
                        .thenComparing(Endpoint::secure))
                .toList();
    }

    public record Endpoint(String serviceId, String host, int port, boolean secure) {
    }
}
```

Place the class in a package scanned by the application. The output is suitable for comparing endpoint sets in the lab; it does not replace load-balancing logic. Sorting here only normalizes ordering for comparison and does not guarantee two discovery calls observe the exact same cluster state.

Keep this class intact when swapping starters if the application contract still holds. Afterward, verify `serviceId`, `host`, `port`, `secure` flag, and required metadata. Do not compare by implementation class name or assume list order is a stable contract.

### 4.2. Code Calling the SDK Directly Needs Separate Migration

| Trace in the application | What must be evaluated |
| --- | --- |
| Injecting `KubernetesClient` or `CoreV1Api` | Changing types, bean creation, and corresponding operations |
| Returning SDK models from internal APIs | Mapping to application DTOs, impacting JSON schemas |
| Catching SDK exceptions | Mapping HTTP status codes, error types, retries, and errors without HTTP responses |
| Custom watchers/informers | Initialization, reconnect, caching, callbacks, and shutdown |
| Custom HTTP transport | Proxy, timeouts, TLS, connection pools, and resource closing |
| Using OpenShift extensions or CRDs | Equivalent features and models in the target library |

An internal boundary can look like:

```java
package com.example.orders;

import java.util.Map;

public interface ApplicationConfigReader {
    Map<String, String> read(String namespace, String name);
}
```

Each implementation converts SDK results into an immutable map and standardizes how `not found`, `forbidden`, timeouts, and parse errors are interpreted. This interface is purely a boundary design; do not re-implement ConfigMap loading yourself if Spring Cloud Kubernetes already meets your needs.

For instance, do not convert every SDK error into an empty map: missing configuration and lacking read permissions are two distinct operational states. If the application performs write operations, also evaluate patch types, `resourceVersion` conflicts, and retry safety; do not mechanically apply read retry policies to writes.

## 5. Evaluating Connection Configuration and Auto-Configuration

### 5.1. Distinguish Shared Property Names From Actually Applied Properties

An old YAML file might contain:

```yaml
spring:
  cloud:
    kubernetes:
      client:
        namespace: learning
        connection-timeout: 3s
        request-timeout: 10s
```

You cannot simply look at the `spring.cloud.kubernetes.client` prefix and conclude both libraries behave identically. At tag `v3.3.3`:

- The Fabric8 path creates `Config` from baseline configuration and applies explicitly declared values, including namespace, timeouts, TLS, and proxy. [Fabric8AutoConfiguration Source](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-autoconfig/src/main/java/org/springframework/cloud/kubernetes/fabric8/Fabric8AutoConfiguration.java).
- The `ApiClient` bean in the Kubernetes Java Client path calls a client creation utility and sets the user agent from the environment; it does not share the exact same property-mapping chain as the Fabric8 path. [KubernetesClientAutoConfiguration Source](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-client-autoconfig/src/main/java/org/springframework/cloud/kubernetes/client/KubernetesClientAutoConfiguration.java).
- That utility tries in-cluster configuration first, then falls back to standard configuration if creating the in-cluster client fails. It also has a separate client creation path for informers that sets the read timeout to `0`. [KubernetesClientUtils Source](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-client-autoconfig/src/main/java/org/springframework/cloud/kubernetes/client/KubernetesClientUtils.java).

This is a concrete example for one release, not a claim that all properties are ignored across all Kubernetes Java Client versions. Namespace also has resolution mechanisms at the Spring Cloud Kubernetes layer. When moving to another release, read the code/documentation for that exact release and measure actual behavior.

If defining a custom client bean to replace auto-configuration, verify both the bootstrap/Config Data phase and discovery after the main context starts. A custom client in the main context is not guaranteed to be used for early config loading or separate informer creation.

### 5.2. Configuration Cross-Check Table to Complete

| Item | Questions to answer before and after |
| --- | --- |
| API server | Which address is the real client calling, and is it the right cluster? |
| Authentication | Which ServiceAccount, kubeconfig, or credential plugin is used? |
| CA/TLS | Where is the CA loaded from, and how are certificates verified? |
| Namespace | Which configuration source determines the namespace for each feature? |
| Proxy | Are proxy/no-proxy settings configured for in-cluster API addresses? |
| Timeouts | What are the units, connection timeout, read/request timeout, and long-lived watch settings? |
| Retries | Which errors are retried, with what backoff and limits? |
| Tokens | What mechanism refreshes expiring credentials? |
| Lifecycle | Who owns the HTTP client, informers, threads, and shutdown? |

In the lab, test both in-Pod and out-of-cluster if the project actually supports both environments. `kubectl` working on a developer machine does not prove the SDK inside a Pod picks the same credentials or the same namespace.

Do not disable TLS verification to make a migration test pass. Certificate errors must be explained using the CA, hostname, and trust configuration of the real client.

### 5.3. Namespace Must Be Verified Separately

Namespaces can be declared per ConfigMap/Secret source or through the general namespace mechanism. Spring Cloud Kubernetes also considers namespaces from properties, the ServiceAccount namespace file, and the client's namespace capability. Therefore, do not rely on a Fabric8-specific environment variable during migration without checking the target client path. [Namespace Resolution Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html).

To minimize accidental differences in the lab, declare the test scope explicitly:

```yaml
spring:
  application:
    name: order-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: learning
        sources:
          - name: order-api
      discovery:
        all-namespaces: false
        namespaces:
          - learning
        primary-port-name: http
```

The snippet above illustrates source and discovery scope; it does not configure every feature. Do not switch from a single namespace to `all-namespaces` to mask a namespace bug during client migration.

## 6. Preserving Discovery and Load Balancing Contracts

### 6.1. Cross-Checking Data and Filters

Against the same stable set of backends, compare the service ID, host, port, secure flag, and metadata that the application actually uses. Then induce Pod changes in the lab to measure convergence time.

One model-dependent detail easily overlooked is `spring.cloud.kubernetes.discovery.filter`: the SpEL expression is evaluated against the active client's Service model. A simple property path may work on both, but expressions involving methods, class types, or model-specific structures must be reviewed. [DiscoveryClient Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

Prefer service label selectors when they express the requirement cleanly while keeping the same filtering semantics. Given a sample Service:

```yaml
metadata:
  labels:
    discoverable: "true"
```

Corresponding filter configuration:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        service-labels:
          discoverable: "true"
```

Labels reside on the **Service**, not automatically replaced by labels on Pods. Tests must include both matching and non-matching Services to detect overly broad or overly narrow filtering.

### 6.2. Endpoints and EndpointSlice Are Separate Choices

Record explicitly which resource the implementation reads. If configured to use EndpointSlice, verify the `discovery.k8s.io` API and corresponding read permissions. EndpointSlice splits a Service's endpoints across multiple resources; do not take just the first slice as the complete result. [Kubernetes EndpointSlices Documentation](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

If the initial goal is solely to switch clients, keep the existing working Endpoints/EndpointSlice choice unchanged. Switching both at the same time requires additional testing of resources, RBAC, and endpoint payloads; do not attribute every difference to the SDK.

### 6.3. Keep the LoadBalancer Call Path Consistent

Verify `POD`/`SERVICE` mode, port name, HTTP/HTTPS, and target service namespace. Switching from instance selection to Service DNS changes the request path even when the target name in code stays the same. During client migration evaluation, keep this choice explicit rather than relying on defaults. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

For multi-port Services, confirm the business port is selected and it does not accidentally point to a management port. If the application uses metadata for zone or label-based routing, inspect that metadata inside `ServiceInstance` rather than merely counting instances.

To test Pod updates, verify that new backends appear, stopped backends are removed, and actual requests succeed. Do not require perfectly uniform distribution across a small sample; evaluate against the chosen algorithm and system behavior.

## 7. Preserving Configuration and Refresh Contracts

### 7.1. Successful Startup Is Not Enough

Preserve the application name, ConfigMap/Secret sources, namespace, profiles, prefixes, override ordering, and required fail-fast/retry behavior. With Config Data, use `spring.config.import: "kubernetes:"`; do not simultaneously enable legacy bootstrap for the same loading path. [Kubernetes PropertySource Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

Use a non-sensitive revision for comparison. Example ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-api
  namespace: learning
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.yaml: |-
    demo:
      revision: "migration-v1"
      message: "Message before client migration"
```

Verify effective values in `Environment`, configuration beans, and one business behavior. If only a diagnostic endpoint reads `Environment`, a new result does not yet prove singletons or SDK clients inside the application updated.

For Secrets, separately verify the active API/volume/env mechanism, API read enablement flags, and permissions. Do not log credentials to compare the two versions. If there is a direct SDK adapter, check the target model's data representation to avoid double decoding or encoding; verify authentication outcomes using dummy credentials in the lab.

### 7.2. Distinguish Application Clients From Configuration Watcher

Configuration Watcher is a separately deployed component using HTTP or Spring Cloud Bus to signal refreshes. Changing dependencies in `order-api` does not automatically replace the Watcher image or its internal client. [Configuration Watcher Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Verification must observe the full chain:

```text
Configuration changes
  -> Watcher observes the right resource
  -> Notification reaches each instance needing update
  -> Application reloads the source
  -> Beans/clients use the new values
  -> Business behavior reflects the new revision
```

If manual refresh works while automatic refresh fails, inspect Watcher's notification path and discovery. If notification arrives yet `Environment` does not change, inspect the application's config source and client. If `Environment` updates yet business behavior stays stale, inspect rebinding, refresh scope, caches, and resources holding snapshots.

For env-based configuration, a POST refresh does not change a running container's environment variables; the plan must retain an appropriate rollout process. For volumes, account for file sync delay before the application reloads. These are differences in configuration delivery, and they do not vanish when switching SDKs.

## 8. RBAC and Resilience Must Be Tested With Real Identities

### 8.1. Keep Permission Scopes Explicit

Integrations need read permissions for the resources they use. Discovery typically involves services, pods, and endpoints; ConfigMap/Secret access has its own scope. If using EndpointSlices, add the exact API group. [Spring Cloud Kubernetes Security Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html).

The same ServiceAccount can succeed with the old client and fail with the new client if the access pattern changes from GET by name to LIST/WATCH or the namespace scope shifts. This requires evidence from logs or accessible audit records; do not assume the new client always needs broader permissions.

Example checks, assuming the Pod uses ServiceAccount `order-api`:

```powershell
kubectl -n learning get pods -l app=order-api -o wide
kubectl -n learning get pod '<pod-name>' -o jsonpath='{.spec.serviceAccountName}'
kubectl auth can-i list services --as=system:serviceaccount:learning:order-api -n learning
kubectl auth can-i watch endpoints --as=system:serviceaccount:learning:order-api -n learning
kubectl auth can-i watch endpointslices.discovery.k8s.io --as=system:serviceaccount:learning:order-api -n learning
kubectl auth can-i get configmap/order-api --as=system:serviceaccount:learning:order-api -n learning
kubectl auth can-i list configmaps --as=system:serviceaccount:learning:order-api -n learning
```

Replace the placeholder with a real Pod name and check only the resources actually used. `--as` requires the operator to have impersonation permissions; an impersonation failure is not a conclusion about the target ServiceAccount's permissions. Namespace-scoped Role/RoleBindings are usually a solid basis for testing. [Kubernetes RBAC Documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Do not grant namespace-wide Secret read access if the feature does not need it. Kubernetes API permissions also do not replace HTTP authorization for calling Actuator or broker permissions for receiving events.

### 8.2. Test After Failures, Not Just Initial Connection

In a controlled lab, simulate temporary API server unavailability and then restore it; afterward, change a backend or configuration revision. Measure whether the application recovers the right state within defined limits.

Watches can terminate; the client must reconnect or relist according to its mechanism. When `resourceVersion` becomes too old, Kubernetes can return `410 Gone`, requiring resynchronization handling. Do not assume a single watch connection lives forever, and do not treat `resourceVersion` as a monotonically increasing business counter. [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/).

If time-limited tokens are used, include a test long enough to span token rotation/refresh or use an environment-supported simulation. Passing for a few minutes at startup does not prove credential rotation works.

Do not require exactly-once callback delivery for every intermediate update when the actual contract is eventual convergence to the latest state. Verify final state, convergence latency, and idempotency if callbacks repeat when the application has custom handlers.

## 9. Verification Matrix for Old and New Versions

Define test data, acceptance thresholds, and observation methods upfront. Thresholds must fit your environment; do not treat sample numbers from external docs as client guarantees.

| Scenario | Evidence to compare | Passing criteria |
| --- | --- | --- |
| Startup | Resolved dependencies, auto-configuration, config source logs | Correct client family, right cluster, no hidden init errors |
| Namespace and selectors | Matching and non-matching resources | Discovers only the intended scope |
| Steady discovery | Required host/port/secure/metadata sets | Equivalent contract on the same stable backends |
| Backend changes | Add/remove Pods, readiness changes | Converges to expected endpoints within threshold |
| Service invocation | Real requests in the selected mode | Right port, protocol, and business outcome |
| Initial ConfigMap | Revision and effective source | Right values after overrides |
| Config update | Revision in `Environment`, beans, behavior, per Pod | Right revision and behavior under the chosen mechanism |
| Secrets if used | Connection/auth outcome with lab data | Right credentials, no data leaked |
| Missing permissions | Error shows resource, namespace, and verb | Distinguishes `403` from missing resource |
| API loss and recovery | State after a fresh change | Re-converges within acceptance threshold |
| Credential rotation if any | Results before and after token rotation | Access continues as designed |
| Shutdown and rollout | Threads, connections, shutdown errors, readiness | Stops within deadline, no leaks or excessive downtime |

For performance, hold resource limits, Pod count, watched resource count, and request load constant. Compare startup time, CPU, memory, threads, API server request count, and update latency. Conclude only from measurements; do not assume one library is faster or lighter for every workload.

Mock tests are helpful for mapping and adapter error handling, but Fabric8's mock server does not test the Kubernetes Java Client implementation. Build fixtures usable for the target client and keep cluster lab tests for real authentication, RBAC, watches, and networking.

## 10. Hands-On Lab: Switching Fabric8 to Kubernetes Java Client

### 10.1. Prepare Two Independent Application Deployments

Assume `inventory-api` is a stable backend in the `learning` namespace. Prepare two Deployments of `order-api`: a baseline version using Fabric8 and a candidate version using Kubernetes Java Client. Both share the same config sources, ServiceAccount, discovery selectors, and backend set during comparison.

Use distinct labels such as `track: baseline` and `track: candidate` for observation. Keep serving traffic and test mechanisms intentional; do not accidentally mix candidate Pods into a live serving Service just because they share the `app` label.

You can add the following probe to the lab application to inspect the revision in `Environment` and endpoints from `EndpointCatalog` in section 4:

```java
package com.example.orders;

import java.util.List;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class MigrationProbeController {
    private final EndpointCatalog catalog;
    private final Environment environment;

    public MigrationProbeController(EndpointCatalog catalog, Environment environment) {
        this.catalog = catalog;
        this.environment = environment;
    }

    @GetMapping("/internal/client-migration/{serviceId}")
    public Probe inspect(@PathVariable("serviceId") String serviceId) {
        return new Probe(
                environment.getProperty("demo.revision", "<missing>"),
                catalog.find(serviceId));
    }

    public record Probe(String configRevision, List<EndpointCatalog.Endpoint> endpoints) {
    }
}
```

The probe exposes internal addresses, so use it only within the lab or protected per system policy. It does not prove business beans refreshed and does not conclusively identify which implementation is active; both require separate evidence.

### 10.2. Running the Side-by-Side Comparison

Select real Pods:

```powershell
kubectl -n learning get pods -l app=order-api,track=baseline -o wide
kubectl -n learning get pods -l app=order-api,track=candidate -o wide
```

In two separate terminals, replace placeholders and keep each `port-forward` running:

```powershell
kubectl -n learning port-forward 'pod/<baseline-Pod>' 18080:8080
```

```powershell
kubectl -n learning port-forward 'pod/<candidate-Pod>' 18081:8080
```

In a third terminal:

```powershell
curl.exe --fail-with-body -sS http://127.0.0.1:18080/internal/client-migration/inventory-api
curl.exe --fail-with-body -sS http://127.0.0.1:18081/internal/client-migration/inventory-api
```

If the application uses authentication, supply the configured mechanism; `port-forward` does not bypass Spring Security. The example ports assume the web app runs on `8080`.

Execute sequentially:

1. Capture outputs from both versions while backends are stable; compare endpoint sets and revisions.
2. Add or remove a backend in the lab; measure convergence time for both versions.
3. Change `demo.revision` to `migration-v2`, keeping the Watcher/rollout mechanism under evaluation; measure per-Pod updates and check business behavior.
4. Trigger a pre-designed permission failure or an API disruption window in the lab; restore and make a fresh change to verify recovery.
5. Record resource metrics and error logs. Repeat critical checks after a restart/rollout.

If candidate returns an empty endpoint set while baseline works, inspect in order: active implementation, target cluster, namespace, selectors, API resource, and permissions. Fix only items with evidence; do not enable `all-namespaces` and grant broad permissions in the same step.

If migrating back to Fabric8, swap baseline/candidate and target starters while keeping data and criteria identical. Re-evaluate old native configuration, adapters, exceptions, and transport along the Fabric8 path.

## 11. Release and Rollback Decision

The minimum migration record should include:

- Resolved version set, dependency changes, and any remaining overrides.
- List of features kept unchanged, code modified, dropped, or unsupported in the target client.
- Configuration differences mapped to actual observed behavior.
- Verification matrix results, thresholds, and any unverified areas.
- Baseline/candidate images alongside enough deployment configuration to reproduce them.
- Expansion stop conditions and rollback procedure.

Roll back if the candidate fails the accepted contract—for example, losing discovery, reading the wrong namespace, failing to converge on refresh, credential errors, or causing API load above thresholds. Restore the exact baseline image and configuration using the system's deployment process; do not merely revert one artifact in live source control.

Rolling back the application does not automatically revert ConfigMap, Secret, or RBAC changes deployed separately. Keep configuration compatible for both versions during the cutover window or prepare corresponding recovery steps. If external write operations occurred outside the application, assess reversibility separately.

Choose the client according to concrete needs: required features, existing SDK coupling, operability, and verification evidence. If only Service DNS and startup configuration are needed, you may reduce the Spring Cloud Kubernetes features to maintain rather than migrating the entire integration bundle.

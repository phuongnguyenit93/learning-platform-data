# Choosing a Consistent Starter and Avoiding Unnecessary Clients

## 1. Why Must a Starter Be Chosen Deliberately?

In `SPRING_CLOUD_KUBERNETES`, a starter is the entry point for bringing a set of auto-configurations and dependencies into a Spring application. The right starter helps the application read ConfigMaps, Secrets, discover Services, or use Spring Cloud LoadBalancer. An unnecessary starter can pull in an extra Kubernetes client, extra beans, RBAC permissions, and configuration paths the application does not need.

What matters is not adding the most features, but keeping a clear integration path from the application to the Kubernetes API. The code needs to know which implementation it uses, the dependency graph needs a single consistent client stack, and the ServiceAccount needs exact permissions for that path.

```mermaid
flowchart TD
    Need[Application need] --> Starter[Appropriate starter]
    Starter --> Auto[Auto-configuration]
    Auto --> Client[Kubernetes client implementation]
    Client --> API[Kubernetes API]
    API --> RBAC[ServiceAccount and RBAC]
    Extra[Extra starter/client] --> Conflict[Unpredictable beans, versions, permissions, and config]
```

Spring Cloud Kubernetes provides integrations related to DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. Each need may require a different module. Do not add every starter simply because the module runs on Kubernetes.

## 2. Distinguishing Starter, Module, and Client

### Starter

A starter is a convenience dependency that brings a bundle of dependencies and auto-configurations into an application. The starter's name signals intent, but you must read the documentation for your Spring Boot and Spring Cloud versions to see exactly what it pulls in.

### Integration Module

A Spring Cloud Kubernetes module fulfills a specific role such as discovery or config. Some modules target the Kubernetes client, while others target Spring Cloud features. Not every module needs to run inside the same process.

### Kubernetes Client

The client is the Java library that communicates with the Kubernetes API. A starter may pull in a client implementation and underlying dependencies. When an application puts two unnecessary implementations on the same classpath, auto-configuration or authentication behavior can become unpredictable.

```text
Spring application
    ↓ starter
Spring Cloud Kubernetes integration
    ↓ selected implementation
Kubernetes Java client
    ↓ HTTP/TLS/authentication
Kubernetes API server
```

This boundary helps triage errors: missing-bean errors often point to a starter or auto-configuration; `403` errors belong to RBAC; TLS errors belong to the client and certificates; empty discovery results may point to namespace, selector, or API permissions.

## 3. Start from the Minimal Requirement

Before adding a dependency, write a one-line answer for the requirement:

| Requirement | Decision Question |
| --- | --- |
| Calling an internal Service | Is Kubernetes Service DNS already enough? |
| DiscoveryClient | Does the application need a discovery abstraction? |
| LoadBalancer | Is client-side instance selection needed? |
| ConfigMap/Secret | Must the Kubernetes API be queried, or are env/volumes enough? |
| Configuration Watcher | Does configuration need to take effect at runtime? |
| Health | Do Actuator and probes already cover this? |

If the application only calls `http://inventory-service:8080`, a Kubernetes Service and DNS may already be enough. Adding a discovery client without a clear need increases dependencies, permissions, and observability surface.

If the Deployment exposes a ConfigMap via environment variables, the application does not need to read the ConfigMap over the API just to get the same values. Only consider the corresponding integration and watcher when runtime refresh is required.

## 4. Pick One Client Family

Within a single application, pick one client direction supported by the starter and Spring Cloud Kubernetes release line. Do not arbitrarily combine starters with different client suffixes or add multiple client libraries directly just to experiment.

When reading a dependency's documentation, verify:

- Which client implementation the starter uses.
- Which module creates the client bean and discovery/config beans.
- Property names and authentication mechanism.
- Whether a Pod ServiceAccount token is required.
- `get`, `list`, `watch` permissions on which resource types.
- Whether the client supports namespaces and timeouts as required.
- How unavailability of the Kubernetes API is handled.

Do not assume from artifact names that two starters can run side by side. Two starters might provide the same bean, configure the same API, or pull in two different model sets. If the documentation requires choosing one, treat that as a design constraint.

## 5. A Consistent Dependency Model

An operationally clean dependency graph has these characteristics:

1. Spring Boot and the Spring Cloud Release Train sit within the compatibility matrix.
2. Spring Cloud Kubernetes matches the chosen Boot and Cloud line.
3. Starters are chosen for the exact required features.
4. The Kubernetes client is managed by the starter, not overridden ad hoc.
5. No two implementations auto-configure the same role.
6. Versions are managed by a BOM or a single source of truth.
7. Test and runtime dependencies are clearly separated.

```mermaid
flowchart LR
    Boot[Spring Boot] --> BOM[Dependency management]
    BOM --> Cloud[Spring Cloud]
    Cloud --> SK[Spring Cloud Kubernetes]
    SK --> One[Selected client implementation]
    One --> API[Kubernetes API]
```

Compatible versions do not guarantee every use case is bug-free, but mixed versions definitely make diagnostics harder. After selecting a starter, inspect the dependency tree to catch transitively pulled versions.

## 6. Declaration Examples by Requirement

Suppose `order-service` only needs Actuator and calls `inventory-service` via DNS. Minimal dependencies might consist only of Boot Web, Actuator, and the application's chosen HTTP client. Neither a discovery starter nor a Kubernetes client is needed.

When `order-service` needs DiscoveryClient, add the exact discovery module supported by the Spring Cloud Kubernetes line. When client-side instance selection is needed, add Spring Cloud LoadBalancer and verify that the discovery implementation provides service instances in a model LoadBalancer understands.

When ConfigMaps or Secrets must be read via the Kubernetes API, add the corresponding config module and grant least-privilege permissions. If env vars or volumes suffice, keep the deployment path simple and leave the API module out of the process.

Illustrative Maven example—versions are placeholders that must be replaced by a verified BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>CLOUD_TRAIN_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <!-- Only add a Kubernetes starter if a feature requires it -->
</dependencies>
```

Do not copy a starter list from another project without verifying versions, client implementation, and actual needs.

## 7. Auto-configuration and Activation Conditions

Spring Boot auto-configuration is typically triggered by classpath entries, properties, and existing beans. Adding a starter changes the classpath, and the application may instantiate new beans even if your code never calls them directly.

Questions to ask:

- Does the starter create a `DiscoveryClient` bean?
- Does it instantiate a Kubernetes client when running locally?
- Does it require a ServiceAccount token or namespace?
- Do default properties enable watcher, discovery, or reload?
- Do any beans collide with the existing HTTP client or load balancer?
- Are new endpoints or health indicators exposed that need protection?

If the local application fails to start because it tries to connect to the Kubernetes API, the starter may have enabled an integration unintentionally. The fix is proper profile configuration or choosing the right dependencies, not randomly disabling beans until the app boots.

Actuator can help inspect conditions and health in test environments, though sensitive endpoints must not be exposed externally. Startup logs should be reviewed to see which auto-configurations were enabled.

## 8. Discovery and the Kubernetes Client

DiscoveryClient helps the application query services via the Spring Cloud abstraction. With Kubernetes integration, the implementation fetches data from the API server or a configured mechanism. Permissions and discovery scope depend on the resource types the implementation reads.

Draw the path clearly:

```text
HTTP client -> DiscoveryClient -> Kubernetes client -> API server
                                      ↓
                              Service/Pod metadata
```

Do not assume every discovery implementation returns Pod addresses, Service addresses, or the same kind of instance. Verify the behavior the application relies on. If LoadBalancer picks instances directly, readiness, ports, and network policies can behave differently than when the client simply calls Service DNS.

If the Kubernetes API is unreachable, discovery may return an error, stale data, or an empty list depending on configuration. Timeouts and fallbacks must be tested; do not let synchronous requests wait on the API server indefinitely.

## 9. ConfigMap, Secret, and Least Privilege

Reading ConfigMaps or Secrets via env/volumes and reading via the API are two separate paths. The env/volume path is populated by kubelet and the Pod spec; the application needs no API permissions just to read mounted values.

If the starter reads the API, the ServiceAccount needs an appropriate Role:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: orders-test
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
```

A watcher usually monitors or receives events, so it may require `watch` and a different resource scope than a single initial read. Do not add `list` or cluster-wide permissions if the feature only reads a single namespaced resource.

Secrets must never be printed to logs, annotations, or error messages. A starter that reads Secrets over the API does not make that data secure automatically; RBAC, encryption at rest, and careful in-app handling remain essential.

## 10. Do Not Mix Direct Clients with Starters

Adding a Kubernetes client directly to call the API while a starter already pulls in another client can create two authentication setups, two resource models, and two timeout configurations. If business code genuinely needs direct API calls, evaluate whether the integration's existing abstractions suffice or isolate it into a clear module.

When a direct library must be used:

- Document why existing abstractions do not suffice.
- Choose a version managed in dependency management.
- Define the client bean once and control related auto-configurations.
- Avoid having two clients read the same token or watch the same resource concurrently.
- Test timeouts, retries, TLS, and watcher cleanup.
- Grant RBAC strictly for the actual operations.

Do not use exclusions as blind trial-and-error. Excluding a transitive dependency can leave a starter missing classes at runtime. Every exclusion must be verified via the dependency tree and startup tests.

## 11. Inspecting the Dependency Tree

In Maven, you can use the dependency tree to see where dependencies originate. In Gradle, inspect dependency insight or the dependencies task per project conventions. This lesson does not execute build commands; the goal is explaining how to verify after choosing a starter.

```text
Maven:  mvn dependency:tree
Gradle: ./gradlew dependencies
```

Look for these warning signs:

| Sign | Meaning to Investigate |
| --- | --- |
| Two Spring Framework versions | BOM overridden or release trains mixed |
| Two Kubernetes clients | Overlapping starters or direct dependencies |
| Two `DiscoveryClient` implementations | Auto-configuration may be ambiguous |
| Client unused at runtime | Unnecessary image size and permission surface |
| Unmanaged version outside BOM | Risk of compatibility drift |

The dependency tree should be reviewed alongside build files, profiles, and runtime artifacts. A test-scoped dependency produces no runtime behavior in a Pod; conversely, a runtime dependency can trigger auto-configuration immediately on startup.

## 12. Local Profiles and Test Profiles

A local application may lack a ServiceAccount or Kubernetes API. If a Kubernetes starter is on the runtime classpath, profile configuration must control targeted integration activation. Local discovery tests should be isolated so unit tests do not accidentally call a cluster.

```yaml
# application-local.yml
spring:
  cloud:
    kubernetes:
      enabled: false
```

Exact property names must be verified against the documentation for the chosen version; do not copy verbatim across release trains. The core idea is separating classpath presence from feature activation while inspecting auto-configuration in the local profile.

In the cluster profile, enable the right modules and configure namespace, authentication, and timeouts. Never place manual tokens in local files to impersonate a Pod. Tests using real Kubernetes should provision a dedicated ServiceAccount and Role in a test namespace.

## 13. Configuration Watcher Is Not for Every App

Configuration Watcher can be useful when ConfigMap or Secret changes must be detected and propagated to the application. However, it adds operational components, `watch` permissions, event delivery paths, and bean refresh requirements.

If configuration only changes on releases, a Deployment rollout creating new Pods can be more predictable. If hot refresh is needed, verify three steps:

1. The watcher reads the right resource in the right namespace.
2. Notifications reach the intended application without leaking sensitive data.
3. Beans or connection pools actually apply the new values.

Do not add a watcher just because a ConfigMap exists. ConfigMaps consumed via environment variables, volumes, or API calls are distinct paths; choose starters according to the path the application actually uses.

## 14. Starters and RBAC Must Be Designed Together

Dependencies determine client behavior; RBAC determines whether that behavior is permitted. Every Kubernetes starter needs a permission table:

| Feature | Resources Possibly Read | Verbs Possibly Needed | Scope to Consider |
| --- | --- | --- | --- |
| Service discovery | services, endpoints, or corresponding resource | get, list, watch | Application namespace |
| Read ConfigMap | configmaps | get | Resource name or namespace |
| Read Secret | secrets | get | Resource name or namespace |
| Watch configuration | configmaps/secrets | get, watch | Test/application namespace |

The table above is an analysis framework, not a substitute for implementation documentation. Exact permissions depend on the starter, client, and configuration. Do not grant broader permissions simply because you do not know what an implementation reads; check logs, documentation, and `can-i` tests in a test namespace.

## 15. Error Handling and Observability

Adding a starter can alter startup time, logs, and health indicators. During testing, verify:

- Application startup when the API server is slow or unavailable.
- `403` errors are distinguished from DNS, TLS, and timeout errors.
- Empty discovery responses cause requests to fail fast when appropriate.
- Whether ConfigMap/Secret failures cause fail-fast startup or fall back to defaults.
- Whether a stopped watcher is detected.
- Whether logs contain tokens, Secrets, or sensitive headers.

```mermaid
flowchart TD
    Start[Application starts] --> Auto[Auto-configuration]
    Auto --> Check{Client/API needed?}
    Check -- No --> Boot[Run with local or env config]
    Check -- Yes --> Auth[ServiceAccount and RBAC]
    Auth --> API[Kubernetes API]
    API --> Result{Outcome}
    Result -- Success --> Ready[Ready]
    Result -- 403/timeout --> Diagnose[Log safely and fail clearly]
```

Health endpoints should reflect operational goals. Should an unavailable Discovery API necessarily fail liveness? The answer depends on the application; avoid turning transient API server errors into mass Pod restarts when readiness or fallbacks are more appropriate.

## 16. Upgrading Clients and Starters

When upgrading versions, do not just bump artifact versions. Check release notes, starter names, properties, client implementations, resource models, watch behavior, and RBAC requirements.

Upgrade workflow:

1. Record current starters, BOM, Spring Boot, Spring Cloud, and client versions.
2. Pick a target inside the compatibility matrix.
3. Identify modules that are deprecated or changed implementation.
4. Update the BOM first; avoid pinning individual transitive dependencies.
5. Inspect the dependency tree and startup conditions.
6. Run local tests without a cluster.
7. Run integration tests in an isolated namespace.
8. Verify RBAC, timeouts, discovery, and config refresh.
9. Roll out a real image and observe readiness.
10. Prepare rollback for both artifacts and configuration.

Do not upgrade the JDK, Boot, Cloud train, client, and manifests all at once unless necessary. Changing too many axes makes root-cause analysis hard. Image rollback alone may not suffice if the new version altered schemas or config formats.

## 17. Common Mistakes

### Adding Both Client Starters

Can create duplicate beans, conflicting dependencies, or unclear auto-configuration behavior. Choose one documented implementation.

### Using Discovery Just Because It Runs in Kubernetes

Service DNS may already be enough. Discovery APIs add permissions, dependencies, and failure modes.

### Granting `cluster-admin` to Fix `403`

That merely hides the issue. Identify the resource, verb, namespace, and ServiceAccount, then grant least privilege.

### Pinning Individual Client Versions

Individual pins can break the BOM and release train compatibility. Do so only with clear justification, tests, and documentation.

### Excluding Dependencies Without Checking the Graph

Blind exclusions can cause missing classes or alter auto-configuration. Inspect the graph before and after changes.

### Using a Watcher for Every ConfigMap

A watcher fits when runtime refresh is intentionally designed. Otherwise, rollouts are simpler and easier to observe.

## 18. Self-Check

### Is a starter just a utility library?

No. A starter pulls in dependencies and triggers auto-configuration, creating beans, opening Kubernetes API paths, and introducing RBAC requirements.

### Why shouldn't you add multiple clients as a fallback?

Multiple clients make the dependency graph, authentication, beans, and resource models unpredictable. A single clear implementation simplifies operations and diagnostics.

### Does an application calling a Service via DNS need a Kubernetes client?

Not necessarily. If Service DNS meets the requirement, a standard HTTP client may suffice.

### Does a ConfigMap exposed via env need API get permission?

No, not for a process that only reads environment variables populated by the Pod spec. API permissions are only needed when the application or an integration reads the resource directly.

### What permissions does Discovery need?

It depends on the implementation and the resources read. It may require `get`, `list`, or `watch` on namespaced resources. Verify against the actual starter and configuration.

### How can you tell which starter is active?

Check the dependency tree, startup logs, condition evaluation reports in test environments, and created beans/health indicators. Then cross-reference them with the resources and permissions the application uses.

## Conclusion

Choose a Spring Cloud Kubernetes starter from concrete requirements, keep one consistent client implementation, and let the BOM manage version alignment. Discovery, ConfigMap, Secret, LoadBalancer, and Configuration Watcher are distinct capabilities; do not bundle all of them into every application.

Evaluate starters together with auto-configuration, the dependency tree, ServiceAccounts, and RBAC. Test both locally without a cluster and via integration tests in a dedicated namespace, observing startup, timeouts, `403` errors, readiness, and refresh behavior. A small, transparent dependency graph makes Spring applications on Kubernetes easier to secure, upgrade, and operate.

# Organizing Local, Test, and In-Cluster Configuration

## 1. One Application, Three Execution Contexts

A Spring application in the `SPRING_CLOUD_KUBERNETES` module typically runs across three contexts: locally on a developer machine, in an automated test environment or integration-test namespace, and in a cluster where the workload is actually deployed. The goal is not to build three separate versions of the application, but to keep a single artifact and vary configuration sources, infrastructure dependencies, and connection details per environment.

Spring Boot provides profiles and externalized configuration. Kubernetes provides namespaces, Services, ConfigMaps, Secrets, ServiceAccounts, and Pod lifecycles. Spring Cloud Kubernetes can wire the application to discovery, ConfigMaps, Secrets, LoadBalancer, or Configuration Watcher when requirements demand them. Business logic should never need to know whether it is running locally or inside a cluster.

```mermaid
flowchart LR
    Code[Source and single artifact] --> Local[Local: local profile]
    Code --> Test[Test: test profile and test infrastructure]
    Code --> Cluster[Cluster: Deployment, ConfigMap, Secret]
    Local --> Boot[Spring Boot Environment]
    Test --> Boot
    Cluster --> Boot
    Boot --> App[Identical business logic]
```

Differences between environments should be expressed through controlled configuration and infrastructure. If local runs need a dedicated database URL, put that URL in the local source. If the cluster needs Service DNS, put the DNS name in a ConfigMap or environment variable. If integration tests need real Kubernetes, create a dedicated test namespace and test resources rather than accidentally reading production resources.

## 2. Baseline Configuration Rules

Spring Boot can receive configuration from multiple sources: files inside the artifact, profiles, environment variables, command-line arguments, and other integrated sources. When multiple sources define the same key, precedence determines the effective value. Therefore, identify where a key originates before changing a misbehaving runtime value.

Separate configuration into three groups:

| Group | Example | Management Approach |
| --- | --- | --- |
| Safe defaults | Reasonable timeouts, default port, features disabled | Version-controlled configuration files |
| Environment-specific | Service URLs, log levels, profile names | Profiles, ConfigMaps, or environment variables |
| Sensitive | Passwords, tokens, private keys | Secrets or secret stores; never commit to source |

The default file can hold safe defaults for local runs:

```yaml
spring:
  application:
    name: order-service
  profiles:
    default: local
server:
  port: 8080
management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Never place real passwords or Kubernetes tokens in this file. The application name should remain stable across environments so logs, metrics, and discovery identify the same service.

## 3. Using Profiles Without Duplicating the Application

Profiles can select context-appropriate settings:

```yaml
# application-local.yml
spring:
  config:
    activate:
      on-profile: local
inventory:
  base-url: http://localhost:18081
logging:
  level:
    root: INFO
```

```yaml
# application-cluster.yml
spring:
  config:
    activate:
      on-profile: cluster
inventory:
  base-url: http://inventory-service:8080
logging:
  level:
    root: INFO
```

The `local` profile can point to `localhost` or an exposed container port. The `cluster` profile uses Service DNS inside the namespace. The same HTTP client bean reads `inventory.base-url`; business code needs no `if-else` checks on environment names.

In a Deployment, the active profile can be selected via an environment variable:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: cluster
```

Or via a ConfigMap if the value should be managed outside the image. Establish a single authoritative source so you avoid situations where a file says `local` while an environment variable silently forces `cluster` without operators noticing.

Do not hardcode `spring.profiles.active` inside a production image if the Deployment needs to choose the profile. Conversely, if every Pod in a workload must share the same profile, declaring it in the Deployment or ConfigMap keeps configuration observable.

## 4. Cluster Configuration via ConfigMap and Secret

ConfigMaps are suited for non-sensitive data; Secrets are for data requiring protection. A Deployment can inject keys into environment variables:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: orders-test
data:
  SPRING_PROFILES_ACTIVE: cluster
  INVENTORY_BASE_URL: http://inventory-service:8080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: orders-test
spec:
  template:
    spec:
      containers:
        - name: order-service
          image: registry.example.invalid/team/order-service:replace-me
          envFrom:
            - configMapRef:
                name: order-settings
```

Secrets can be referenced similarly:

```yaml
env:
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: order-database
        key: password
```

Environment variables are typically read when the container starts. Updating a ConfigMap or Secret does not automatically update environment variables inside a running process. To pick up new values, you need a Pod rollout or a designed, tested reload and refresh mechanism.

Base64 in manifests is not full encryption. Secrets still require least-privilege RBAC, secure storage management, and practices that keep sensitive data out of logs. The application's ServiceAccount should only hold permissions needed for the ConfigMaps, Secrets, or discovery resources it actually uses.

## 5. Out-of-Cluster Configuration for Local Development

Local runs do not strictly have to access the Kubernetes API. When the goal is business feature development, using a `local` profile with mocked dependencies or helper containers can be faster and more reliable.

Local example with explicit URLs:

```yaml
# application-local.yml
inventory:
  base-url: http://localhost:18081
spring:
  datasource:
    url: jdbc:postgresql://localhost:15432/orders
    username: orders_local
```

Local credentials should come from environment variables, files outside source control, or a developer secret manager. Never copy production Secrets onto a personal machine just for a local run.

If local development needs simulated discovery, use a mock registry or fixed URL configuration. Only include Spring Cloud Kubernetes discovery in the local execution path when the goal is testing that exact integration and the local environment has an appropriate Kubernetes API.

## 6. Tiered Testing

Not every test needs to spin up Kubernetes. Separating tests by objective gives faster feedback and makes failures easier to pinpoint:

| Test Layer | What It Verifies | Required Infrastructure |
| --- | --- | --- |
| Unit tests | Pure logic, mappers, policies, validation | No cluster needed |
| Slice tests | Portion of Spring context, web, or data | Minimal infrastructure or mocks |
| Application tests | Boot context, binding, and health | Can use mocked dependencies |
| Integration tests | HTTP, database, message broker, config | Helper containers or test environment |
| Kubernetes integration | Service, RBAC, ConfigMap, Secret, rollout | Test cluster and dedicated namespace |
| Cluster smoke tests | Real artifact after deployment | Deployment and test endpoints |

Unit tests should not depend on Kubernetes DNS. Kubernetes integration tests are where selectors, ServiceAccounts, Roles, ConfigMaps, Secrets, and Pod behavior belong. If a test requires the API server yet is tagged as a unit test, pipelines become slow and brittle due to environment mismatches.

## 7. Testing Configuration Binding

For business properties, use `@ConfigurationProperties` for strong typing and explicit binding checks:

```java
@ConfigurationProperties(prefix = "orders")
public record OrderProperties(int maxItems, Duration timeout) {
}
```

Tests can load the `test` profile and verify values:

```java
@SpringBootTest
@ActiveProfiles("test")
class OrderPropertiesTest {
    // Verify binding and validation of orders.*
}
```

In this article, the test snippet is an illustrative skeleton. Projects must register `@ConfigurationProperties` via an appropriate mechanism such as scanning or enabling configuration properties. If a key fails to bind, startup should fail fast rather than silently falling back to wrong values.

The `test` profile should use isolated databases, URLs, and credentials. Never let tests accidentally read `application-local.yml` and call dependencies running on a developer's workstation.

## 8. Testing HTTP and Dependencies

At the application test layer, you can test controllers, validation, and error mapping without Kubernetes. At the integration layer, call dependencies via test-provided URLs or helper containers. Verify timeouts, retries, 4xx/5xx responses, and degraded states—not just the happy path.

Example per-profile timeout configuration:

```yaml
# application-test.yml
inventory:
  base-url: http://inventory-test
  connect-timeout: 500ms
  read-timeout: 2s
```

```yaml
# application-cluster.yml
inventory:
  base-url: http://inventory-service:8080
  connect-timeout: 1s
  read-timeout: 3s
```

Different URLs between test and cluster should not alter the client contract. Tests should verify that when a dependency is slow or down, the application returns an appropriate response without holding threads indefinitely.

## 9. Kubernetes Integration Tests in a Dedicated Namespace

When testing real Kubernetes integration, use a dedicated test namespace such as `orders-it-<run-id>`. Test resources should carry names or labels for traceability and cleanup:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-it-example
  labels:
    environment: test
    purpose: integration
    owner: commerce-platform
```

Never run tests in a production namespace. Test RoleBindings, Secrets, and ConfigMaps must stay within the test scope. If a test temporarily requires cluster-wide permissions, document why and reduce permissions as soon as a namespaced design is ready.

Test fixtures should be created in a sensible order: namespace, ServiceAccount/RBAC, ConfigMap/Secret, Deployment, Service, then wait for Pod readiness. When tests finish, clean up resources by label or dedicated namespace. Incomplete cleanup causes subsequent runs to pick up stale Pods or Secrets.

## 10. Testing RBAC and ServiceAccounts

Spring Cloud Kubernetes applications may need to read Services, ConfigMaps, or Secrets. Integration tests should verify exact operation permissions instead of only checking whether the Pod has a token:

```text
kubectl auth can-i get configmap/order-settings \
  --as=system:serviceaccount:orders-it-example:order-service \
  -n orders-it-example
```

`get` permission on a specific resource differs from `list` across all resources. Discovery may need `get`, `list`, or `watch` depending on implementation and configuration. Granting overly broad permissions just to make tests pass hides design flaws and increases production risk.

Tests should also cover missing permissions if the application needs explicit error handling. A Pod can show `Running` while startup or discovery fails because the API returns `403 Forbidden`. Logs should mention the resource type and namespace without printing tokens or Secrets.

## 11. Running the Real Image in a Cluster

Local runs and JVM tests do not prove the production image runs properly. The real image may differ in JDK, filesystem, user, certificate store, entrypoint, or environment variables. Cluster smoke tests should use the exact image produced by the release pipeline.

```yaml
containers:
  - name: order-service
    image: registry.example.invalid/team/order-service:1.4.0
    ports:
      - name: http
        containerPort: 8080
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: http
    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: http
```

Smoke tests must wait for readiness before calling business endpoints. `Running` only indicates the container has started; `Ready` is the signal that probes consider the Pod able to receive traffic.

## 12. Local, Test, and Cluster Should Share the Same Contract

Keeping identical property names prevents environment-based branching in code:

```yaml
orders:
  max-items: 20
inventory:
  base-url: http://inventory-service:8080
```

Local can override `inventory.base-url` to `localhost`; tests can point to a container or mock server; the cluster uses Service DNS. Beans and controllers read `inventory.base-url` identically across all three.

Never write `if (environment == production)` in business logic to change calculations or skip validation. If behavior genuinely must vary, express it through named policies or feature flags with safe defaults tested under each profile.

## 13. Discovery vs. Fixed URLs

Before adding `DiscoveryClient`, ask whether Service DNS already suffices. An application can call `http://inventory-service:8080` without reading the Kubernetes API. This reduces dependencies, RBAC, and failure points.

`DiscoveryClient` and Spring Cloud LoadBalancer fit when the application needs a discovery abstraction, client-side instance selection, or custom selection policies. When choosing that integration, tests must cover namespaces, permissions, unready instances, timeouts, and behavior when the API server is temporarily unreachable.

Local development does not need to emulate the entire Kubernetes API if tests only verify business calls to inventory. Conversely, Kubernetes integration tests must verify real discovery if that is a feature being released.

## 14. Configuration Watcher and Runtime Changes

If a ConfigMap changes, the application only receives new values when both the delivery path and reload mechanism support it. Existing environment variables do not update automatically. Volumes can update files via Kubernetes mechanisms, yet the application still has to re-read them.

Configuration Watcher can detect changes and trigger notifications or refreshes according to the chosen architecture. Tests must verify three steps:

1. The resource change is detected.
2. The application receives the event or new configuration source.
3. Beans and internal state actually adopt the new values.

Do not treat a successful watcher event as proof that all requests now use the new configuration. Connection pools, caches, or credentials may need to be re-initialized. If safe refresh is hard to prove, rolling out Pods is easier to observe.

## 15. Controlling Configuration Precedence

When the same key appears in files, profiles, environment variables, and ConfigMaps, know which source takes precedence. A practical way is to maintain a configuration source table:

| Key | Local | Test | Cluster | Owner |
| --- | --- | --- | --- | --- |
| `spring.application.name` | Default file | Default file | Default file | Source |
| `inventory.base-url` | Local profile | Test profile | ConfigMap/env | Deploy config |
| `orders.max-items` | Test fixture | Test ConfigMap | Cluster ConfigMap | Product config |
| `db.password` | Local env | Test Secret | Cluster Secret | Secret manager |

Do not edit the default file to fix an incorrect cluster value if that value belongs to the Deployment or ConfigMap. Identify the effective source first, then fix the proper owner.

## 16. CI Pipeline and Artifacts

Pipelines should separate fast checks from checks requiring a cluster:

```text
compile and unit tests
        ↓
application tests and dependency tests
        ↓
build image once
        ↓
deploy image to test namespace
        ↓
Kubernetes integration and smoke tests
        ↓
publish or promote the same artifact
```

Building the image once and promoting its digest ensures tests and production run the exact same binary. If each environment rebuilds from source, failures may stem from artifact differences rather than the cluster.

Build metadata such as commit, image digest, and expected profile should appear in metadata or safe logs. Never place tokens in annotations or logs. When pipelines pass Secrets, use the CI system's secret mechanism and avoid printing command lines containing sensitive values.

## 17. Layered Diagnostics

| Symptom | Check First |
| --- | --- |
| Runs locally, fails to start in cluster | Image JDK, profile, env, Secret, RBAC, and startup logs |
| Pod Running but not Ready | Actuator endpoint, port, readiness, and dependencies |
| App uses local URL inside cluster | Active profile, ConfigMap, environment variables, and source precedence |
| Discovery returns empty | Namespace, API permissions, selector, and implementation |
| ConfigMap changes yet beans stay unchanged | Delivery path, watcher, refresh scope, and cache |
| Flaky integration tests | Shared namespace, stale fixtures, readiness, and cleanup |
| Tests require admin permissions | Fixture and Role design are overly broad or incorrect |

Do not add Spring Cloud Kubernetes to fix an image, selector, probe, or DNS mistake. Do not broaden RBAC permissions to fix a wrong ConfigMap key. Identifying the responsible layer keeps fixes smaller and rollbacks simpler.

## 18. Self-Check

### Do we need a separate configuration file for every environment?

You can have separate profile files, yet keep property names and contracts identical. Artifacts and business code should be shared; change only value sources or infrastructure as needed.

### Must local development run Kubernetes?

No. Local development can use profiles, mocked dependencies, or helper containers. Local Kubernetes is only needed when testing Kubernetes integrations directly.

### Does Pod `Running` mean smoke tests can begin?

Not yet. Wait for readiness and verify business endpoints. A container can be `Running` while the app hasn't bound its port, connected to dependencies, or passed readiness.

### Does updating a ConfigMap change environment variables?

Not for already-running containers. Environment variables are loaded when the process starts; you need a rollout or a different refresh mechanism.

### When do tests need real Spring Cloud Kubernetes?

When released features rely on discovery, reading ConfigMaps/Secrets via the Kubernetes API, integrated LoadBalancer, or Configuration Watcher. Unit and application tests do not need to spin up an API server for untested features.

### Why use a dedicated namespace for integration tests?

To prevent tests from reading or modifying resources in other environments, while giving cleanup, RBAC, and diagnostics a clear boundary.

## Conclusion

Organizing local, test, and in-cluster configuration works best when a single artifact moves across environments backed by controlled configuration sources and infrastructure. Spring Boot manages profiles and binding; Kubernetes manages namespaces, Services, ConfigMaps, Secrets, ServiceAccounts, and Pods; Spring Cloud Kubernetes is added only when integration requirements call for it.

Keep property contracts stable, layer your tests, use isolated test namespaces, verify least-privilege RBAC, and smoke-test the real image. When configuration or discovery fails, trace along the path from configuration source to beans, from Deployment to Pod Ready, and from Service to dependencies. This keeps local feedback fast, tests trustworthy, and cluster rollouts observable.

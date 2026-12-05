# Client Customization Capabilities and Release-Specific Limits

## 1. Scoped Client Customization

In `SPRING_CLOUD_KUBERNETES`, starters connect Spring applications to Kubernetes via an integration layer and a Kubernetes client. An application may need to customize namespaces, authentication, TLS, timeouts, retries, watches, or transport, yet every customization point depends on the exact versions of Spring Boot, Spring Cloud, Spring Cloud Kubernetes, and the client implementation in use.

```mermaid
flowchart TD
    App[Spring application] --> Integration[Spring Cloud Kubernetes integration]
    Integration --> Auto[Auto-configuration and properties]
    Auto --> Client[Kubernetes client]
    Client --> API[Kubernetes API server]
    Version[Version and Release Train] --> Integration
    Version --> Client
```

Three layers must be distinguished:

- The application determines requirements such as DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, or Configuration Watcher.
- The integration layer supplies abstractions, beans, and how the Kubernetes API is called.
- The Kubernetes client handles resource models, transport, TLS, and part of authentication.

Not every bean, property, or transitively pulled class is a stable public API. A customization that works in one release may stop working after changing Release Trains or switching client implementations.

## 2. Locking the Release Contract

Before writing client configuration, document:

| Component | What to Identify |
| --- | --- |
| JDK | Compiler and runtime inside the image |
| Spring Boot | Release line and patch |
| Spring Cloud | Compatible Release Train |
| Spring Cloud Kubernetes | Module and patch |
| Kubernetes client | Implementation and pulled version |
| Cluster | API, authentication, and policies |
| Starter | Artifact, auto-configuration, and properties |

The contract selection process is: pick Boot and Cloud inside the compatibility matrix; pick the supported Spring Cloud Kubernetes line; identify the client implementation; read the configuration reference and migration notes; then inspect the dependency tree.

Do not copy properties or beans from a tutorial written for a different version line without verifying against current documentation. Class names may remain identical while packages, constructors, defaults, or bean registration mechanics change.

## 3. Common Customization Points

| Category | Example | Risk |
| --- | --- | --- |
| Namespace | Default namespace or multi-namespace scope | Reading the wrong environment or lacking permissions |
| Authentication | ServiceAccount, token, certificate | Secret exposure or unauthenticated client |
| TLS | CA, trust store, hostname verification | Handshake failures or weakened security |
| Timeout | Connect, read, request timeout | Slow startup or stalled requests |
| Retry | Backoff, attempts, error types | Amplified API load or duplicate operations |
| Watch | Resource, reconnect, resync | Lost events or refreshing the wrong scope |
| Transport | Pool, proxy, compression | Divergence between local and cluster |
| Serialization | Resource models and API version | Server incompatibility |

Not every category is configurable via properties. Some require customizers, factories, or bean extension points. If an extension point is not public, replacing internal beans creates upgrade risk.

## 4. Namespaces and Authentication

Discovery or configuration integrations can read the current namespace, an explicit namespace, or multiple namespaces depending on the version. Safe design usually starts with one explicit namespace and expands only when required.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: orders-test
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: orders-test
spec:
  template:
    spec:
      serviceAccountName: order-service
      containers:
        - name: order-service
          image: registry.example.invalid/team/order-service:replace-me
```

Inside a Pod, the client usually uses the ServiceAccount identity. Never copy production tokens into source code or images. When using tokens locally, keep them in a developer-machine secret store with narrow scope.

A namespace does not grant permissions by itself. Role, RoleBinding, ServiceAccount, and resource scope determine what the client may read. A local kubeconfig does not prove production Pods run with the same identity.

## 5. TLS, Proxies, and Transport

The Kubernetes API typically uses HTTPS. Customizing the CA, trust store, or proxy may be necessary when a cluster uses a private CA or requires a proxy. Disabling hostname verification to work around local errors weakens security and masks certificate problems.

Verify:

- Where the CA is read from and whether it matches the cluster.
- Whether the certificate hostname matches the endpoint.
- Whether proxy settings apply to the API server.
- Whether the connection pool closes when the application context stops.
- Whether connect timeout and read timeout are separated.
- Whether logs print tokens or authorization headers.

Transport extension points depend on the client implementation. Do not pass an HTTP client from an unrelated library into a factory if the starter expects a specific client type. Use properties, beans, or customizers documented for your version.

## 6. Timeouts and Retries

The API server is an out-of-process dependency. Timeouts let the application fail cleanly instead of hanging startup or holding requests forever. Retries must distinguish transient errors from configuration and permission errors.

| Error | Retry Potentially Appropriate? | Notes |
| --- | --- | --- |
| Transient connection reset | Possibly | Use backoff and a bounded total time |
| Busy API server | Possibly | Avoid all Pods retrying simultaneously |
| `403 Forbidden` | Usually no | Check RBAC |
| `401 Unauthorized` | Usually no | Check token or certificate |
| Missing resource | Usually no | Check name and namespace |
| Validation error | No | Fix the request or API model |

Discovery and watchers can generate background requests. Aggressive retries across every Pod can overload the API server. Use backoff, jitter, and retry limits supported by your version.

Retries also affect semantics. Reading resources is safer than mutating operations; watcher reconnects differ from business requests. Do not apply one blanket policy to all requests without understanding side effects.

## 7. Watches and Configuration Watcher

Watchers can maintain an event stream or reconnect when resources change. Connections can be closed by the API server, proxies, NetworkPolicies, or timeouts. A watcher design must answer:

1. Which resources and namespaces are watched?
2. Which component receives events?
3. Are missed events recovered via list or resync?
4. What backoff does reconnect use?
5. When bean refresh fails, does the system retain old values or fail?
6. On shutdown, is the watcher closed?

Do not assume every release shares the same semantics. One version may run watchers in-process; another may use a standalone Configuration Watcher. Check migration notes before changing architecture.

Updating a ConfigMap does not update existing environment variables automatically. If the integration reads ConfigMaps or Secrets via the API, RBAC must permit the required operations. If bean refresh is unsafe, Pod rollouts are often easier to observe.

## 8. Customizing Client Beans

Before defining a client bean, determine whether it is a public extension point or an internal bean. Prefer documented properties first, followed by documented customizers or factories.

Principles:

- Document the exact version your custom code depends on.
- Do not replace internal beans simply because you saw their names in logs.
- Check `@ConditionalOnMissingBean` and auto-configuration conditions.
- Test both with auto-configuration enabled and disabled.
- Close resources and watchers when the application context stops.
- Grant RBAC according to actual operations.

A custom bean can suppress auto-configuration's default bean. That is useful when intentional, yet it can silently change behavior across upgrades. If startup fails after upgrading, inspect conditions and configuration ordering before adding exclusions.

If no public extension point exists, keep defaults or wrap behavior in an application-side adapter. An adapter hides client implementation details from business code and shrinks the blast radius during upgrades.

## 9. Mocking Clients and Integration Testing

Unit tests do not need a real Kubernetes client. Mock the abstraction used by services or provide a fake adapter. Integration tests should verify real HTTP, TLS, serialization, namespaces, and RBAC.

```java
class ServiceDiscoveryAdapterTest {
    // Mock discovery abstraction to test fallback and timeout logic
}
```

Do not deeply mock internal client classes if your goal is integration testing; tests become tied to packages and constructors that change between versions. Mock at application-owned boundaries, and use a test cluster for real behavior.

In a test context, if a starter tries to build a client without a cluster, use a profile or disable property supported by your version. Never invent a property the starter does not read just to make tests pass.

## 10. Discovery and LoadBalancer

DiscoveryClient can supply a list of ServiceInstance entries to Spring Cloud LoadBalancer. When customizing clients or discovery filters, verify whether addresses are Services, Pods, or other endpoints.

```text
DiscoveryClient -> list of ServiceInstance
                    ↓
Spring Cloud LoadBalancer -> selected instance
                    ↓
HTTP client -> selected endpoint
```

Tests should verify whether non-ready instances are excluded, where ports are sourced from, whether namespaces match, how empty lists are handled, and whether HTTP retries multiply with discovery retries.

Do not use customizers to mask an unclear endpoint model. If Service DNS already satisfies the requirement, do not add a discovery client just because the app runs in Kubernetes.

## 11. ConfigMap, Secret, and RBAC

Reading ConfigMaps or Secrets via env/volumes and reading via the API are two separate paths. The env/volume path is populated by Pod specs and kubelet; applications need no API permissions just to read mounted values.

If the client reads the API, the Role must constrain resources and verbs:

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

A watcher may need `watch` and possibly `list` for resyncing. Exact permissions depend on the starter and configuration. Never grant `cluster-admin` just to fix `403`.

Secrets must never be printed to logs, annotations, or error messages. Customizing the client does not automatically make Secrets safe; RBAC, storage protection, and careful in-app handling remain essential.

## 12. Release-Specific Limits

A release can change:

| Item | Impact |
| --- | --- |
| Starter names | Artifact missing or a different module is used |
| Properties | Settings ignored or fail to bind |
| Client implementation | Different beans, models, and transport |
| Namespace handling | Discovery/config scope changes |
| Watcher architecture | In-process vs. separate component |
| Default timeouts | Startup and retry behavior changes |
| RBAC requirements | Different resources or verbs needed |
| Extension points | Old customizers no longer invoked |

When upgrading versions, read migration notes and the configuration reference rather than just bumping versions in build files. Then inspect startup logs, dependency trees, RBAC, discovery, and integration tests.

Do not rely on internal classes for compatibility. If you need stable behavior across multiple releases, build an application adapter and isolate client dependencies inside it.

## 13. Dependency Management

The BOM keeps Spring Cloud modules aligned on a tested version baseline. When adding a client directly, verify whether it is managed by the BOM. Pinning a transitive client to a different version may compile cleanly yet fail at runtime with missing methods or mismatched models.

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

Direct client dependencies should appear only when the application genuinely calls the API or requires a documented extension. If the starter already provides the client, do not add a second copy to force a version.

Commands for inspecting the dependency graph in an appropriate build environment:

```text
Maven:  mvn dependency:tree
Gradle: ./gradlew dependencies
```

## 14. Observability and Diagnostics

| Symptom | What to Check |
| --- | --- |
| App fails to start locally | Auto-configuration, profiles, and unintentionally enabled client |
| `NoSuchBeanDefinition` | Missing starter, excluded bean, or mismatched implementation |
| `NoSuchMethodError` | Two client/Spring versions present together |
| `403 Forbidden` | ServiceAccount, Role, namespace, and resource |
| TLS handshake error | CA, hostname, trust store, and proxy |
| Empty discovery | Namespace, selector, readiness, and permissions |
| Watcher does not refresh | Resource scope, reconnects, events, and bean application |
| API requests hang | Transport timeouts, proxy, and retries |

Logs should record operation types, resources, and namespaces safely. Never log tokens, Secrets, or sensitive responses. Health endpoints should reflect dependencies according to operational goals without turning transient API errors into mass restarts.

## 15. Safe Customization Workflow

```mermaid
flowchart LR
    Need[Requirement] --> Ref[Version-specific docs]
    Ref --> Prop{Property exists?}
    Prop -- Yes --> Config[Configure and test]
    Prop -- No --> Ext{Extension point exists?}
    Ext -- Yes --> Custom[Customizer/factory]
    Ext -- No --> Adapter[Adapter or keep default]
    Config --> RBAC[Check RBAC]
    Custom --> RBAC
    Adapter --> RBAC
    RBAC --> Runtime[Integration test in isolated namespace]
```

1. Describe the desired behavior change with tests or measurable requirements.
2. Check properties in the exact target version.
3. If insufficient, look for a documented extension point.
4. Keep a single client implementation.
5. Check the BOM and dependency tree.
6. Grant least-privilege RBAC.
7. Test locally, in integration, and verify rollback.
8. Record the version contract alongside custom code.

Forcing internal beans often saves a bit of time initially but creates heavy upgrade costs later. When specialized behavior is unsupported, a dedicated adapter is usually more durable.

## 16. Self-Check

### Can the Kubernetes client be swapped for any arbitrary Java library?

No. Starters and integrations rely on contracts with specific implementations, models, and factories. Swapping clients requires documented extension points or a well-designed adapter.

### Why would a property work in an older release but get ignored in a newer one?

Properties can be renamed, moved to another configuration namespace, or replaced by a different mechanism. Read the migration notes and configuration reference for the current version.

### Are timeouts purely a performance concern?

No. Timeouts determine whether calls fail fast or hang, affecting readiness, retries, and API server load.

### Should cluster-wide permissions be granted to make a watcher work?

Not by default. Identify the exact resources and namespaces the watcher needs to monitor and grant the narrowest permissions possible.

### When should you write a dedicated adapter?

When the application requires stable behavior across releases or wants to shield business code from client implementations. Adapters centralize dependencies and keep upgrades controllable.

## Conclusion

Client customization is always bounded by the release in use. Prefer documented properties first, then documented extension points; avoid replacing internal beans or introducing multiple client implementations into the same application.

Keep one client implementation, manage versions via the BOM, scope RBAC to actual operations, and verify timeouts, TLS, namespaces, watches, discovery, and refresh behavior. When specialized behavior is needed, an application adapter is usually more resilient than depending on starter internals. This approach keeps `SPRING_CLOUD_KUBERNETES` easier to upgrade, diagnose, and strictly scoped to what the application needs.

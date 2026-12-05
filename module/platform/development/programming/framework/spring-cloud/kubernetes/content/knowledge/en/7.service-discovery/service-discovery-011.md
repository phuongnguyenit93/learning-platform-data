# Disabling Service Discovery When an Application Only Needs Configuration

Part of the **Service Discovery** chapter, **Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`)** module.

A Spring application running on Kubernetes may only need to read ConfigMaps or Secrets for operational parameters. That requirement does not automatically mean the application must list Services, watch endpoints, or select target Pods with DiscoveryClient. Leaving unused features enabled makes deployment configuration, RBAC permissions, and troubleshooting unnecessarily complex.

This lesson guides you in picking the right switch to disable service discovery in an application that still needs Kubernetes configuration. The examples also clarify the impact on Spring Cloud LoadBalancer, configuration updates via Configuration Watcher, and Pod health monitoring, so every retained feature has a concrete justification.

## 1. Objectives and scenario

After this lesson, you will be able to:

- Separate configuration-loading needs from service-listing needs.
- Apply the right-scoped discovery disable flag while keeping ConfigMap PropertySource active.
- Choose configuration-only dependencies instead of accidentally pulling in unused discovery features.
- Narrow RBAC to the resources actually read.
- Verify both outcomes: discovery stops running while business configuration continues loading.
- Distinguish disabling discovery inside the application from the target-lookup mechanism of a standalone Configuration Watcher.

The running scenario is `invoice-worker`, a scheduled invoice-processing application in the `billing` namespace. It reads `billing.batch-size` from ConfigMap `invoice-worker`, connects to a database using a preconfigured address, and never calls `DiscoveryClient.getServices()` or `getInstances(...)`.

The application does not need to pick Pods of another service itself. Therefore, the deployment goal is to keep the configuration-reading path and drop the service-discovery path inside the application process. If another component genuinely needs discovery, analyze it separately before applying a global disable flag.

The configuration snippets below illustrate Config Data with a compatible set of Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions. Projects using legacy bootstrap must use that version's mechanism; do not mix both loading styles just to make an example work.

## 2. Two independent integration flows

### 2.1. What questions does configuration loading answer?

The configuration path answers questions like: how many records per batch, which features are enabled, which address to connect to, and what parameter values apply in the current environment?

Spring Cloud Kubernetes provides PropertySources that bring ConfigMap or Secret data into the Spring configuration environment. For ConfigMaps, you can identify the source by name and namespace; values are read through standard Spring configuration mechanisms. [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

### 2.2. What questions does service discovery answer?

The discovery path answers which services are present and which instance addresses exist for the application to use. It may involve reading or watching Services alongside Endpoints or EndpointSlices, depending on implementation and configuration. Spring Cloud Kubernetes also has an HTTP DiscoveryClient variant that calls a Discovery Server instead of querying the Kubernetes API directly from the application. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Both flows touch Kubernetes, yet their purposes and accessed resources differ:

| Need of `invoice-worker` | Required data | Application component needed |
| --- | --- | --- |
| Get batch size | Configuration key in ConfigMap | ConfigMap PropertySource |
| Receive credentials | Secret via chosen delivery method | Matching Secret path |
| Know how many `inventory` instances exist | Services and endpoints | DiscoveryClient, if genuinely required by business logic |
| Pick an instance before calling | Target list and selection policy | LoadBalancer or suitable target selector |
| Receive configuration updates | Change signal and apply mechanism | Chosen refresh or redeployment mechanism |

```mermaid
flowchart LR
    A[invoice-worker] --> B[Configuration PropertySource]
    B --> C[ConfigMap invoice-worker]
    A --> D[Configured connection info]
    D --> E[Database]
    F[DiscoveryClient disabled]
    F -. Not used in this flow .-> G[Service and endpoints]
```

The diagram depicts the example's choice; it does not mean the cluster stops maintaining Services or DNS. Disabling a feature inside `invoice-worker`'s JVM affects only that process.

## 3. Choosing the right-scoped disable flag

### 3.1. Disabling Spring Cloud Kubernetes discovery specifically

The direct flag for this module's service discovery feature is:

```properties
spring.cloud.kubernetes.discovery.enabled=false
```

Keep ConfigMap configuration enabled as needed:

```properties
spring.cloud.kubernetes.config.enabled=true
```

These two properties have different scopes; `discovery.enabled=false` does not request disabling ConfigMap PropertySource. You do not need to change your configuration source just because discovery is removed. [Spring Cloud Kubernetes properties list](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

This approach fits when you want to disable Kubernetes DiscoveryClient while intentionally keeping another discovery implementation in the same application. For example, a specialized forwarding application might use another service source; avoid shutting down the entire discovery layer without checking that source.

### 3.2. Disabling discovery at the Spring Cloud Commons layer

If the application needs no discovery at all, declare that intent at the shared layer:

```properties
spring.cloud.discovery.enabled=false
```

Spring Cloud Commons also has separate flags for blocking and reactive discovery. Disabling only one branch does not express disabling both. Likewise, `spring.cloud.discovery.client.health-indicator.enabled=false` only disables the related health indicator and is no substitute for disabling discovery. [Spring Cloud Commons: Common Abstractions](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html).

In the `invoice-worker` scenario, both the global flag and Kubernetes flag can be set:

```yaml
spring:
  cloud:
    discovery:
      enabled: false
    kubernetes:
      discovery:
        enabled: false
```

Both flags express the example's policy together: the application needs no discovery in general, and Kubernetes discovery is explicitly disabled. This is an intentional choice, not a requirement for every project to declare both flags. For custom clients or other integration libraries, still check whether they honor those auto-configuration conditions.

### 3.3. Changes that easily mislead

| Change | Primary effect | Why it falls short or is too broad |
| --- | --- | --- |
| `spring.cloud.kubernetes.discovery.enabled=false` | Disables Kubernetes discovery | Fits when keeping Kubernetes config features |
| `spring.cloud.discovery.enabled=false` | Disables discovery via Spring Cloud common switch | Fits when no discovery implementation is needed |
| Disabling only discovery health indicator | Drops related health check | Discovery client or cache may still run |
| `spring.cloud.kubernetes.config.enabled=false` | Disables ConfigMap PropertySource | Contradicts requirement to still read ConfigMaps |
| `spring.main.cloud-platform=NONE` | Forces platform detection to NONE | Can break auto-configurations gated on Kubernetes |
| Removing `@EnableDiscoveryClient` only | Changes annotation in app code | Does not prove discovery isn't auto-configured by dependencies |
| Disabling auto-registration only | Controls registration with registries supporting it | Does not stop querying service lists |
| Removing Service read permissions only | API rejects unauthorized queries | Client may still initialize, log errors, or retry |

Use the toggle for the exact feature you intend to remove, then trim dependencies and permissions accordingly. A `403 Forbidden` error is not the finished state of disabling discovery.

## 4. Putting the choice in startup-effective configuration

### 4.1. Complete example with Config Data

The packaged configuration of `invoice-worker` might look like:

```yaml
spring:
  application:
    name: invoice-worker
  config:
    import: "kubernetes:"
  cloud:
    discovery:
      enabled: false
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: true
        name: invoice-worker
        namespace: billing
      secrets:
        enabled: false
```

`spring.config.import: "kubernetes:"` enables loading Kubernetes PropertySources via Config Data. The string containing `:` is quoted so YAML parses it accurately. When using this style, do not also enable legacy bootstrap for the same loading task. [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

The example disables Secret PropertySource because the illustrative business data resides only in a ConfigMap. This is not guidance to disable Secrets in every application. If your system genuinely needs Secrets, keep the Secret delivery path per your design and permissions; that choice is independent of discovery.

Corresponding ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: invoice-worker
  namespace: billing
data:
  billing.batch-size: "40"
  billing.mode: "scheduled"
```

The value `40` here is test configuration data for verifying the loading path. It is not a recommended number for every billing system; the application must choose batch size based on business needs and actual capacity.

### 4.2. Enforcing the policy via environment variables

Excerpt from container configuration:

```yaml
env:
  - name: SPRING_CLOUD_DISCOVERY_ENABLED
    value: "false"
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
    value: "false"
```

This is the `env` section of a container in a Deployment, not a standalone manifest. This placement is convenient when deployment policy must be explicit right before the application context is created.

Put feature-control flags in controlled startup configuration, such as packaged config or Deployment environment variables. If placed only inside a business ConfigMap, understand load timing and precedence; a profile, environment variable, or command-line argument could override what you see in the file. [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

After editing the flag, restart or redeploy the application through your normal workflow. Do not assume a config refresh will automatically tear down all discovery beans, informers, and background tasks created at startup.

### 4.3. Keeping a mechanism to detect missing configuration

An application starting up does not prove the ConfigMap loaded. Default values in code can mask a missing external source.

In the example, you can validate a mandatory business property on startup:

```java
package example.billing;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class BillingConfigurationCheck {

    private static final Logger log =
            LoggerFactory.getLogger(BillingConfigurationCheck.class);

    @Bean
    ApplicationRunner checkBillingConfiguration(Environment environment) {
        return args -> {
            int batchSize = environment.getRequiredProperty(
                    "billing.batch-size", Integer.class);

            if (batchSize <= 0) {
                throw new IllegalStateException(
                        "billing.batch-size must be positive");
            }

            log.info("Billing configuration loaded: batchSize={}", batchSize);
        };
    }
}
```

Place the class within the application's component-scan scope. The example checks a non-sensitive property; never log passwords, tokens, or the entire `Environment` to prove Secrets were read.

If `billing.batch-size` can also be supplied via an environment variable or another source, this check only proves a valid value exists. To prove the exact ConfigMap was used, inspect configuration sources or place a recognizable test value exclusively in that source in a test environment.

## 5. Choosing dependencies for configuration-only applications

An application that only needs ConfigMaps should start from the configuration starter for its chosen client family. Example dependency using the Kubernetes Java Client:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
```

Versions are managed via your project's compatible dependency set. For Fabric8, pick the matching configuration starter from that family; do not add both client families just to be sure ConfigMaps load. Configuration starters serve a dedicated role in Spring Cloud Kubernetes' module structure. [Kubernetes Client Config starter POM](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/main/spring-cloud-starter-kubernetes-client-config/pom.xml).

When migrating an application from multiple features to configuration-only, review:

1. Remove directly declared discovery dependencies if nothing uses them.
2. Replace all-in-one starters with the configuration-only starter.
3. Check whether transitive dependencies still pull a discovery implementation onto the runtime classpath.
4. Keep dependencies needed by the configuration and refresh mechanisms actually in use.
5. Remove or refactor code requiring `DiscoveryClient` injection once discovery is no longer part of the design.

The `enabled=false` flag controls runtime behavior; dropping unneeded dependencies clarifies the capabilities the application is packaged to run. Do not remove a shared Kubernetes client library merely because it appears in the dependency tree: API-based configuration loading may still need that client.

## 6. Checking components that rely on discovery

### 6.1. Application code injecting DiscoveryClient

If a constructor like the following remains in an always-instantiated bean, disabling discovery can expose a no-longer-valid dependency:

```java
public InvoiceJob(DiscoveryClient discoveryClient) {
    // ...
}
```

For a job processing only database data, refactor it to accept the business dependencies it actually uses. If discovery is only active in a separate deployment mode, guard that mode's bean definitions with appropriate conditions.

Do not add a dummy DiscoveryClient returning an empty list just to get past a missing-bean startup error. Doing so can hide a business call path that still expects a discovered service.

### 6.2. Spring Cloud LoadBalancer and serviceId-based calls

A call like `http://inventory/...` on a load-balanced HTTP client usually means picking an instance for serviceId `inventory`. If its instance supplier comes from Kubernetes DiscoveryClient, disabling discovery breaks that call capability.

Before adopting a configuration-only policy, inspect these locations:

- HTTP clients annotated with `@LoadBalanced`.
- Clients configured with service names expecting discovery to resolve addresses.
- Gateways generating routes from a service catalog.
- Background jobs calling `getServices()` or `getInstances(...)`.

If the system calls Kubernetes Services via direct DNS, configure a standard HTTP client with an explicit target address per that design. For instance, `http://inventory.billing.svc:8080` is an in-cluster Service address form; use your deployment's actual port, DNS, and protocol. Do not keep a client interpreting hosts as serviceIds and expect DNS to automatically substitute for the disabled instance supplier.

Disabling DiscoveryClient in the JVM does not delete Kubernetes Services, disable cluster DNS, or stop Service traffic forwarding. The application can still receive requests or call configured addresses when networking and authentication permit.

## 7. Trimming RBAC to remaining configuration paths

### 7.1. Scoping permissions to actual resources and identity

In the example reading only a ConfigMap via the API, the application does not need read access to Services or endpoints just to load `billing.batch-size`. A sample Role in the `billing` namespace can focus strictly on ConfigMaps:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-config-reader
  namespace: billing
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: invoice-config-reader
  namespace: billing
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: invoice-config-reader
  namespace: billing
subjects:
  - kind: ServiceAccount
    name: invoice-config-reader
    namespace: billing
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: invoice-config-reader
```

The namespace must exist and the Deployment must specify `spec.template.spec.serviceAccountName: invoice-config-reader`. This is an illustrative Role for startup config loading, not a fixed minimum permission set for every implementation.

Depending on version and read mode, the loader may list resources in the namespace before selecting the source, or fetch by name. If the application's config mechanism also watches for changes, grant matching watch permissions. Do not assume configuring a ConfigMap name always translates to a single API `get` call.

RBAC permissions are additive across associated RoleBindings and ClusterRoleBindings. Creating a smaller Role does not revoke broader permissions granted elsewhere. Check the effective permissions of the exact ServiceAccount before concluding discovery permissions were removed. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 7.2. Secrets have their own delivery model

Secrets can be delivered via API, volumes, or environment variables depending on design. Never assume an application needs `list secrets` permission just because credentials originate from a Secret. Secret PropertySource and its API read behavior must be configured per version; `list` on Secrets opens read access to sensitive data across the granted scope. [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

If the platform injects Secrets into the container and the application only reads files or environment variables, do not grant unused API permissions. Conversely, if the Java client genuinely calls the API for Secrets, retain the permissions that path needs.

### 7.3. Remove the token only when no API path needs it

When a PropertySource still accesses the Kubernetes API using an in-cluster ServiceAccount, the application needs appropriate authentication. Do not set `automountServiceAccountToken: false` simply because discovery was disabled and expect API-based ConfigMap loading to keep working.

If all configuration moves to volumes or environment variables and no component calls the API with that token, you can consider omitting token mounting in the deployment design. That decision is separate from the discovery flag and must be verified against remaining features.

## 8. Config updates and Configuration Watcher after disabling discovery

### 8.1. Separating initial load from runtime updates

Keeping ConfigMap PropertySource preserves the initial configuration-loading path. It does not guarantee every running bean automatically picks up new values whenever the ConfigMap changes.

Choose an explicit mechanism: redeploy the application when config changes, or use an intentionally designed refresh path. Objects binding values at startup may need appropriate binding or refresh mechanisms; do not treat source file edits as proof business logic is using new values.

### 8.2. Standalone Watcher has its own configuration and RBAC

Configuration Watcher can monitor config sources and send notifications over HTTP to applications or via Spring Cloud Bus. With HTTP, the target application needs the matching refresh endpoint and reachable network path. The watcher component may use its own discovery to locate notification targets. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Therefore, setting `SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED=false` in `invoice-worker`'s Deployment does not mean copying that same flag into the watcher's Deployment. The two processes have different jobs:

| Component | Need in illustrative design | How to evaluate |
| --- | --- | --- |
| `invoice-worker` | Read configuration and process invoices | Does not need to list services itself |
| Standalone Watcher | Watch changes and notify the right application | Keeps target-lookup features the watcher actually needs |
| Application's Kubernetes Service | Provides access path to Pods when HTTP refresh is needed | Is not deleted just because in-app discovery client is off |

Permissions on the watcher's ServiceAccount do not carry over to the application's ServiceAccount and vice versa. When trimming the Role for `invoice-worker`, avoid accidentally editing the watcher's Role and breaking notifications.

Initial lab exercises can choose redeployment to apply new configuration, isolating observation of disabled discovery and config loading. Add a refresh mechanism only when operational needs require it.

## 9. Verifying both sides of the change

To draw an accurate conclusion, gather positive proof that configuration still works and proof that the discovery path is no longer triggered. Never treat quiet logs alone as sufficient proof.

### 9.1. Verify business configuration

In a test environment:

1. Put a non-sensitive recognizable value in the ConfigMap, such as `billing.batch-size=40`.
2. Confirm no environment variable, profile, or command-line flag provides the same key while testing this source.
3. Start the build with discovery disabled and check the value actually used by business logic.
4. Change the value in a test scenario, e.g., `55`, then redeploy or run the chosen refresh workflow.
5. Confirm business logic receives the new value without re-enabling discovery.

Validating mandatory properties in code helps prevent false positives when an app runs silently on defaults.

### 9.2. Verify auto-configuration and discovery consumers

You can inspect the auto-configuration condition evaluation report at startup with `--debug` in a test environment, or via a restricted Actuator tool. Cross-check Kubernetes discovery auto-configurations and active discovery clients for your exact version.

Do not set a rigid rule like "no bean of type DiscoveryClient may exist" for every setup. Wrappers, other clients, or custom beans may exist; what must be proved is that the Kubernetes implementation and unintended service-querying or watching tasks are no longer active.

If you see discovery cache wait logs, Service listing errors, or reconnect loops to a Discovery Server, re-check effective flag values, dependencies, and startup components. Never ignore those errors merely because ConfigMap loading succeeded.

### 9.3. Verify permissions and API access

Example commands to inspect permissions on a test cluster:

```shell
kubectl auth can-i list configmaps -n billing --as=system:serviceaccount:billing:invoice-config-reader
kubectl auth can-i list services -n billing --as=system:serviceaccount:billing:invoice-config-reader
kubectl auth can-i watch endpoints -n billing --as=system:serviceaccount:billing:invoice-config-reader
kubectl auth can-i watch endpointslices.discovery.k8s.io -n billing --as=system:serviceaccount:billing:invoice-config-reader
```

With the illustrative Role and no broader bindings, ConfigMap read permissions should match the chosen loading mode, while the discovery permissions above should be denied. Running `--as` requires impersonation permissions; an impersonation failure does not prove the target ServiceAccount lacks permissions.

`can-i` results only tell whether an action is permitted. If your system has audit logs or API metrics, cross-check the application's identity to see whether it actually sends Service or endpoint read requests. Do not expect the entire cluster to stop those requests, since controllers and other apps still need them.

### 9.4. Keep Pod health checks meaningful

Readiness and liveness must still reflect the application's serving health as designed. Removing the discovery health indicator does not mean Kubernetes stops checking Pod health.

If another health or info contributor still calls the Kubernetes API for Pod details, evaluate its necessity and permissions separately. Never lump every remaining API call under discovery, and never revoke a permission in a way that masks errors in a feature still required.

## 10. Common errors and remediation

| Symptom | Causes to examine | Remediation |
| --- | --- | --- |
| After disabling, ConfigMap config stops loading | Wrong config flag disabled, wrong starter removed, bad import, namespace, or RBAC | Keep config path and check source and permissions layer by layer |
| `Forbidden` errors still appear reading Services | Discovery not off in effective config or another component queries Services | Inspect effective flag values, auto-configuration conditions, and caller |
| Missing `DiscoveryClient` bean failure | Business bean still strictly requires removed feature | Refactor bean dependencies for config-only mode |
| HTTP calls by serviceId find no instances | Call path still relies on discovery list | Keep discovery if needed, or switch call path to another design |
| Health looks fine yet discovery still runs | Only health indicator was disabled | Use right-scoped discovery flag and inspect client activity |
| App starts yet uses wrong config | Defaults or higher-priority sources mask unloaded ConfigMap | Validate required properties and trace value provenance |
| Watcher stops sending refreshes | App's flags or RBAC copied to watcher | Separate config, ServiceAccounts, and roles of the two processes |
| No auth left to read ConfigMap API | Token mount disabled even though API path needs it | Restore proper auth or switch config delivery mechanism |
| Flag in file is `false` yet behavior unchanged | Higher-precedence source overrides or Pod runs older build | Inspect effective configuration and deployment rollout state |

## 11. Practice lab and completion criteria

Prepare a test `invoice-worker` application, `billing` namespace, ConfigMap, and ServiceAccount as in the examples. Apply manifests only in an environment where changes are permitted; the commands in this lesson are lab guidance, not a requirement to open cluster-wide permissions.

Follow these steps in order:

1. Document which config sources the application needs and whether any feature still calls discovery.
2. Pick one client family's configuration starter and set the discovery disable flag at the appropriate scope.
3. Use Config Data or bootstrap per your version, preserving required ConfigMap reading.
4. Start with the configuration-only Role and confirm business properties load from the intended source.
5. Verify discovery initializes no unnecessary Service or endpoint queries/watches and no errors arise from dependent business code.
6. Perform one configuration change using your chosen update workflow and confirm the new value takes effect.
7. Separately verify service call paths, Pod health, and Configuration Watcher if present.

A complete configuration satisfies all criteria simultaneously: business values still come from the intended source, no unintended discovery features run, RBAC matches remaining accessed resources, and the application handles the next config update through the chosen process. Whenever a new requirement genuinely needs instance lists or Pod-selection policies, reintroduce discovery with concrete usage evidence instead of enabling every feature upfront.

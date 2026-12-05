# Data Flow from Kubernetes Resources into a Spring Application

In a Spring application running on Kubernetes, configuration, service discovery data, and Pod status do not automatically enter Java beans merely because the application has been deployed to the cluster. Each type of data requires a specific path: who creates the resource, which component reads it, where the data is transformed, and when the application uses that value.

This lesson belongs to the **Overview** chapter of **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`). The goal is to understand the integration flow before choosing DiscoveryClient, configuration from ConfigMaps/Secrets, Spring Cloud LoadBalancer, or Configuration Watcher. Once you grasp this path, you can distinguish access permission errors, configuration loading errors, bean update errors, and service connectivity errors.

## 1. Overall Map: Multiple Paths into the Application

Consider the `catalog-service` running in the `shop` namespace. The application needs a configurable greeting, credentials to call another system, and the address of `inventory-service`.

| Need | Data in Kubernetes | How Data Reaches the Application | Final Consumer |
|---|---|---|---|
| Business configuration | ConfigMap | Read via Kubernetes API or injected into container as files/environment variables | Spring `Environment`, config beans, business code |
| Sensitive data | Secret | Mounted files, injected as environment variables, or read via API when permitted | Authentication components, connection clients |
| Service discovery | Service and related endpoint data | DiscoveryClient reads via Kubernetes API | `ServiceInstance` list, target selection components |
| Detecting config changes | ConfigMap/Secret changes | Watch, polling, or appropriate notification mechanism | Configured refresh or restart flow |
| Health checking | Container probe results | Kubelet executes probes and updates Pod status | Kubernetes manages readiness, restarts, and serving target sets |

These rows are related but do not replace one another. For example, a ready Pod does not mean configuration beans have received new values; an updated ConfigMap also does not mean an HTTP client has changed its target address.

```mermaid
flowchart LR
    CM[ConfigMap / Secret] --> API[Kubernetes API server]
    API --> SRC[Config reading component]
    CM --> KUBELET[Kubelet]
    KUBELET --> FILE[Files or env vars in container]
    SRC --> ENV[Spring Environment]
    FILE --> BOOT[Spring Boot reads config]
    BOOT --> ENV
    ENV --> BIND[Binding and bean initialization]
    BIND --> APP[Business code]
    SVC[Service and endpoint data] --> API
    API --> DISC[DiscoveryClient]
    DISC --> INST[ServiceInstance]
    INST --> LB[LoadBalancer / HTTP client]
    LB --> DEST[Target service]
```

The diagram describes selectable paths without requiring the application to enable all of them simultaneously. With environment variables, data is set when the container starts; with file volumes, kubelet can update contents via the volume mechanism, yet Spring still needs a separate mechanism to reread and reapply them.

## 2. Kubernetes Resources Are Data Sources, Not Spring Properties Yet

A ConfigMap is a Kubernetes object with metadata and key-value pairs. Spring does not automatically treat every ConfigMap in the namespace as the application's configuration.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: shop
data:
  application.yaml: |
    training:
      catalog:
        message: "Welcome to the product catalog"
        page-size: 20
```

Two representation layers must be distinguished:

1. At the Kubernetes layer, `application.yaml` is a key name under `data`; the key's value is a multiline string.
2. Only after a configuration reader parses that YAML string can Spring receive properties such as `training.catalog.message` and `training.catalog.page-size`.

Simply fetching the string from the API and holding it in a Java variable does not turn that string into properties in `Environment`. A configuration loader and proper format parser are required. Conversely, when mounting the ConfigMap as files, the key `application.yaml` can become a filename for Spring Boot to read via external configuration.

Information such as `metadata.name`, `metadata.namespace`, labels, and annotations serves resource identification or selection. They are not automatically turned into all of the application's configuration properties.

## 3. First Path: Kubernetes API → Property Source → Spring Bean

When using Spring Cloud Kubernetes API-based configuration integration, the conceptual flow consists of these steps:

1. The application determines the namespace and configuration source names to read.
2. The Kubernetes client uses appropriate connection details and identity. Inside a cluster, identity is typically bound to the Pod's ServiceAccount.
3. The API server authenticates the request and checks RBAC permissions.
4. The configuration component fetches the selected ConfigMap or Secret.
5. The content is converted into property sources readable by Spring.
6. Spring merges sources into `Environment` according to the rules of the configuration loading mechanism in use.
7. Beans are created and bound to the corresponding properties.

```mermaid
sequenceDiagram
    participant App as Spring Application
    participant Loader as Config Loader
    participant API as Kubernetes API server
    participant Env as Spring Environment
    participant Bean as Business Bean
    App->>Loader: Initialize selected config source
    Loader->>API: Read ConfigMap/Secret using granted identity
    API-->>Loader: Resource content or access error
    Loader->>Env: Contribute parsed properties
    Env->>Bean: Bind during bean creation
    Bean-->>App: Use configuration values
```

### 3.1. Namespace and Resource Name Are Part of the Data Address

`shop/catalog-settings` and `test/catalog-settings` are two different sources. If the application reads the wrong namespace, a correctly named ConfigMap elsewhere will not make the request succeed.

Do not assume the Deployment name is always the ConfigMap name the library will read. Application name, configuration source list, namespace, and profiles can all participate in selection rules depending on the integration configuration. Clearly determine the expected source before diagnosing binding.

### 3.2. Source Declarations Must Match the Integration Version

Different Spring Boot, Spring Cloud, and Spring Cloud Kubernetes release lines can use different configuration initialization mechanisms, such as Config Data or bootstrap in corresponding integration setups. Starter names, activation properties, and ConfigMap/Secret reading capabilities must match the project's version set.

Therefore, the API flow here describes the architecture, not a configuration block you can copy across all versions. Simply adding a dependency is not enough to conclude the application is reading the right resource. You must verify whether the actual loading mechanism runs before beans needing the configuration are created.

### 3.3. One Property Can Appear in Multiple Sources

For example, `training.catalog.page-size` can appear in a packaged file, a ConfigMap, an environment variable, or startup arguments. The final value depends on the actual precedence order of the property sources.

There is no universal rule that ConfigMap always overrides every other source. When a value differs from expectations, find which source actually supplied the effective value, instead of only checking that the ConfigMap contains that key.

In testing environments, you can log a non-sensitive value after binding to verify. Avoid dumping the entire `Environment`, as some sources may contain passwords or tokens.

## 4. Second Path: kubelet → Files/Environment Variables → Spring Boot

Kubernetes can also deliver data into the container without the Java process calling the API directly to retrieve configuration. This is a suitable option when only external configuration is needed and library discovery or resource-watching features are unnecessary.

### 4.1. Mounting a ConfigMap as Files

The illustrative Pod snippet below uses the ConfigMap created earlier. The `shop` namespace and application image must exist in an actual deployment.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-demo
  namespace: shop
spec:
  containers:
    - name: catalog
      image: example.invalid/catalog-service:demo
      env:
        - name: SPRING_CONFIG_ADDITIONAL_LOCATION
          value: "optional:file:/etc/catalog-config/"
      volumeMounts:
        - name: catalog-config
          mountPath: /etc/catalog-config
          readOnly: true
  volumes:
    - name: catalog-config
      configMap:
        name: catalog-settings
```

`example.invalid/catalog-service:demo` is an illustrative image and must be replaced with the project's image. The data flow in the example is:

```text
ConfigMap shop/catalog-settings
  → kubelet projects application.yaml key into volume
  → /etc/catalog-config/application.yaml inside container
  → Spring Boot reads additional config location at startup
  → Environment
  → application beans
```

The trailing `/` in the path indicates a configuration directory. The `optional:` prefix permits the configuration location not to exist; use it only when the application genuinely accepts that. If configuration is mandatory, design a way to detect missing configuration and fail startup appropriately.

This path uses Kubernetes' resource mounting capability and Spring Boot's externalized configuration. Reading the file itself does not require the Java process to call the Kubernetes API and does not require a Spring Cloud Kubernetes starter just to read that file.

### 4.2. Injecting a Single Key into an Environment Variable

If a ConfigMap has a single key `CATALOG_MESSAGE`, a container can reference it like this:

```yaml
env:
  - name: TRAINING_CATALOG_MESSAGE
    valueFrom:
      configMapKeyRef:
        name: catalog-env
        key: CATALOG_MESSAGE
```

This is a container configuration excerpt, assuming ConfigMap `catalog-env` already exists in the same namespace. `TRAINING_CATALOG_MESSAGE` can be mapped by Spring to the property `training.catalog.message` according to standard binding rules.

Environment variables are set when the container starts. Editing the ConfigMap afterward does not change environment variables of the running Java process; the container/Pod must be recreated to pick up new environment values.

### 4.3. File Changes Do Not Mean the Application Reread Them

With a standard ConfigMap volume, contents projected into the volume may be updated by kubelet after a delay. Mounting via `subPath` does not receive ConfigMap updates like a normal volume mount.

Even when the file on disk has new content, Spring Boot does not automatically reload all configuration and rebuild beans. You must define how the application reacts: rereading the file on demand, refreshing via a supported mechanism, or replacing Pods through a rollout.

## 5. From Environment to Values Used by Java Code

`Environment` is where properties are looked up. Business beans are where values are used in concrete behavior.

Java example illustrating binding at initialization:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;

@ConfigurationProperties(prefix = "training.catalog")
public class CatalogProperties {
    private String message = "Hello";
    private int pageSize = 10;

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public int getPageSize() {
        return pageSize;
    }

    public void setPageSize(int pageSize) {
        this.pageSize = pageSize;
    }
}

@Configuration
@EnableConfigurationProperties(CatalogProperties.class)
class CatalogConfiguration {
}

@Service
class CatalogService {
    private final CatalogProperties properties;

    CatalogService(CatalogProperties properties) {
        this.properties = properties;
    }

    public String welcomeMessage() {
        return properties.getMessage();
    }
}
```

Place `public CatalogProperties` in `CatalogProperties.java`; the remaining classes can be placed in separate files within a scanned application package. The example focuses on initial binding and does not declare a refresh mechanism.

When the configuration source loads properly, `page-size` binds to `pageSize`. If values are missing, default values in the class may remain. In a real application, required properties should be checked with validation or appropriate startup checks to avoid silently running with bad configuration.

Three cases must be distinguished:

- A bean holds a reference to a configuration object; whether that object updates or is recreated depends on the refresh mechanism.
- A bean copies a value to another field in its constructor; changing the configuration source does not rewrite that copy automatically.
- A bean creates external resources from configuration, such as a connection pool; changing a property does not recreate the pool automatically without a corresponding lifecycle management mechanism.

Therefore, "the new value is in `Environment`" and "every feature is using the new value" are two different milestones.

## 6. Secrets Follow a Similar Flow but Need Separate Control

Secrets can be delivered to an application via files, environment variables, or the Kubernetes API, depending on deployment choices and enabled features. Permission to read ConfigMaps does not automatically include permission to read Secrets; API-based Secret reading should also not be assumed always enabled.

A value in a Secret's `data` field uses base64 encoding. Base64 is a data representation encoding, not security encryption. Protecting Secrets also depends on access permissions, encryption at rest configuration, and how the application handles values after reading them.

With a Secret mounted as a file, the application must actually read that file. A file containing a token does not automatically become a Spring property just by existing inside the container; an appropriate configuration mechanism or explicit file-reading code is required. If injecting a Secret into environment variables, the update lifecycle remains tied to container startup.

When a token is rotated, verify the entire chain:

```text
Secret is updated
  → new data reaches the reader location
  → reader component receives new value
  → bean/client applies new value
  → subsequent requests use new credentials
```

Do not log Secret values to prove this chain. You can cross-check the update timestamp, a business config version, or authentication results using a controlled test request.

## 7. Update Flow: Resource Changes → Detection → Application

Configuration Watcher serves change detection and triggers configured application updates. It is not a component that automatically turns every Java bean into a dynamically updating bean.

Breaking the update flow into four stages makes it easier to observe:

| Stage | What Must Happen | Appropriate Evidence |
|---|---|---|
| Source changes | ConfigMap/Secret has saved new content | Updated metadata and controlled non-sensitive values |
| Detection | Watcher or monitoring component sees relevant change | Logs/events processing the right resource |
| Trigger | Notification, refresh, or restart mechanism is invoked | Reception logs, process status, or rollout |
| Application | Beans and dependent resources use new configuration | Application behavioral output after update |

Depending on the model, the watching component may sit outside the application, while the application must have an appropriate mechanism to receive notifications. You should not lump a standalone Configuration Watcher together with every in-process config-watching mechanism as the exact same feature. Support, notification paths, and target application identification must match the chosen integration version.

Strategies to consider typically include:

- **Configuration refresh:** suitable when properties and related beans support updates; behavior of each component must be verified.
- **Application restart or Pod replacement:** reloads through the startup lifecycle; must account for readiness, replica count, and traffic shifting.
- **Keeping configuration immutable over Pod lifetime:** suitable when you want every change controlled by a new deployment.

Editing a standalone ConfigMap does not automatically cause a Deployment rollout. If choosing Pod replacement, the deployment process must proactively trigger a change or execute an appropriate rollout.

Watch is a resource change notification channel, not a guarantee that all replicas applied the configuration at the exact same time. Connections can drop and require re-establishing; the watch mechanism must have a way to resync current state when needed. Do not treat configuration notifications as a synchronous transaction across multiple Pods.

## 8. Service Discovery Flow: Service → DiscoveryClient → Network Call

Configuration answers "how should the application behave." Service discovery answers "where can the target service be found." Both flows may read the Kubernetes API, yet they produce two different kinds of outputs.

A typical integration flow:

```text
Service inventory-service and related endpoint data
  → Kubernetes API
  → Spring Cloud Kubernetes DiscoveryClient
  → list of ServiceInstances
  → Spring Cloud LoadBalancer / integrated client
  → request to selected target
```

Exact resources read and address formats returned depend on deployment, mode, and configuration: they may involve Service, Endpoints, or EndpointSlice. Do not assume every `ServiceInstance` is a Pod address or every client reads the same resource type.

`DiscoveryClient` provides discovery information; it does not automatically turn every HTTP call into a load-balanced call. The HTTP client must be integrated with the load-balancing mechanism and use an appropriate service identifier format.

Two models must be recognized:

| Model | Where Serving Target Is Chosen | What to Check |
|---|---|---|
| Call Service DNS name | Kubernetes Service infrastructure handles forwarding to backends per configuration | DNS, Service port, selector, backends, and cluster network |
| Client chooses instance from discovery data | Load-balancing component in the app picks an instance address; network path afterward depends on returned address type | Discovery data, cache, filters, port, and address reachability |

The Kubernetes API server provides control-plane data. It does not inherently sit on the path of every business request between two applications. Once a target is selected, traffic follows the cluster's networking mechanism and the type of target being used.

If the application only needs to call `inventory-service` via Kubernetes DNS and Service, evaluate whether adding DiscoveryClient and client-side load balancing is necessary. Only enable components that solve a concrete need.

## 9. Where Does RBAC Sit in the Data Flow?

For API-reading paths, access permissions are checked before data reaches Spring. A `Forbidden` error is not a YAML binding error; there is no valid input data to bind if the request was denied.

The following Role example only illustrates permissions for a component that needs to read and watch ConfigMaps in the `shop` namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-app
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-reader
```

A RoleBinding does not create a ServiceAccount. ServiceAccount `catalog-app` must exist and the Pod must use it via `spec.serviceAccountName: catalog-app`. This example allows reading every ConfigMap in the namespace, so scope should still be reviewed when applying; it does not grant permission to read Secrets or service discovery data.

Verbs have distinct meanings:

- `get`: read a specific resource.
- `list`: retrieve the set of resources the request is permitted to access.
- `watch`: watch corresponding changes.

Required permissions depend on the operations the client performs. Granting `get` may not be enough for an implementation that initializes with `list` then `watch`. Conversely, a process that only reads mounted files does not need a Role to read ConfigMaps via the API just because the files originate from a ConfigMap.

If Configuration Watcher runs separately, evaluate permissions for the watcher's ServiceAccount and the application's ServiceAccount independently. Similarly, grant discovery resource read permissions only when the application actually uses API-based discovery; do not treat broad permissions as a universal fix for every error.

## 10. How Do Pod Health and Data Latency Affect Behavior?

Kubernetes can use HTTP, TCP, command, or other supported probe mechanisms to evaluate containers. For Spring applications, health endpoints can supply signals to probes when configured accordingly.

A typical readiness flow is:

```text
Kubelet executes readiness probe
  → updates Pod readiness status
  → Service backend data is updated
  → target selection mechanism uses eligible backends and conditions
```

Readiness failure usually removes the Pod as a ready target for standard Service traffic. Readiness does not restart the container on its own; liveness and startup probes serve different roles. Furthermore, an application obtaining addresses via discovery must still use appropriate status filtering and cache updates; you should not infer that every client drops a Pod immediately.

The flows above each have their own latency. For a brief window, a Pod may have changed readiness while a client still holds a stale instance list, or a config file may have changed while a bean still holds the old value. The system must handle connection failures and state transitions according to application design.

You should not force liveness to fail just because a dependent service is temporarily unavailable, if restarting the application will not fix the root cause. Choose health signals based on desired recovery behavior.

## 11. Diagnosing Stage by Stage Along the Data Path

Instead of asking broadly "why isn't Spring Cloud Kubernetes working?", identify the first stage lacking evidence of success.

| Symptom | Stage to Check First | Cross-Check Direction |
|---|---|---|
| Cannot read ConfigMap via API | Identity and permissions | Namespace, resource name, ServiceAccount, API request result |
| Config file missing in container | Volume projection | ConfigMap reference, volume, mountPath, key name |
| File has right value but bean uses default | Config loading and binding | Read location, filename, prefix, bean registration, overriding sources |
| ConfigMap changed but app keeps old value | Change detection and application | Env or file, whether watcher works, whether refresh supports that bean |
| One replica uses different config from another | Per-process state | Startup time, last update, received notifications, active value |
| Discovery finds no service | Discovery source selection | Namespace, Service, label filters, ports, endpoint data, and API permissions |
| Discovery has instances but calls fail | Target selection and connectivity | Address, port, readiness, cache, network, and access policies |
| App has API read permissions but lacks Secret | Specific Secret source | Loading path, Secret reading enabled, namespace, and separate permissions |

API read permissions, file mounting capability, binding capability, and network calling capability are separate conditions. Diagnosing stage by stage prevents changing RBAC when the real cause lies in a file path or a bean holding an old copy of configuration.

## 12. Self-Check with a Small Scenario

Suppose `catalog-service` has two replicas using `training.catalog.message` from a ConfigMap mounted as a file. Each replica binds `CatalogProperties` at startup without a refresh mechanism.

When changing the greeting in the ConfigMap:

1. Kubernetes saves the new resource.
2. The volume file in each Pod may be updated after a delay.
3. The already-initialized `CatalogProperties` may still keep the old value, because no reload and rebinding occurred.
4. When a rollout replaces Pods, new processes read configuration at startup time.
5. During the rollout, old and new replicas may temporarily return two different greetings.

If switching to environment variables, the file update step no longer applies; new environment values only reach new containers. If switching to API reading and Configuration Watcher, you must additionally verify change detection, notifications, and application mechanisms, rather than only adding libraries.

A practical exercise is using a non-sensitive property to observe three milestones separately: **resource changed**, **process read the new value**, **behavior used the new value**. These three milestones also form the basis for testing Secret rotation or configuration changes with dependent resources.

## 13. Choosing Features Based on Actual Required Paths

Before enabling a Spring Cloud Kubernetes component, be able to describe its source, reader, consumer, and update mechanism:

| Concrete Need | Option to Evaluate |
|---|---|
| Load config at startup, update via new deployments | Kubernetes files/environment variables and Spring Boot external configuration |
| Read configuration sources via Kubernetes API | Spring Cloud Kubernetes config integration and matching RBAC |
| Get instance info from cluster data | Spring Cloud Kubernetes DiscoveryClient |
| Select instances on the application side | Spring Cloud LoadBalancer with appropriate client and discovery mode |
| Detect changes and trigger application updates | Configuration Watcher along with notification path and apply strategy |
| Route traffic according to readiness status | Probes, readiness, and appropriate Service/backend configuration |

The key takeaway is that data crosses multiple boundaries: from Kubernetes resources to files or API clients, from there to `Environment`, and then to beans and business behavior. Each boundary has its own access permissions, update timing, and verification method. Understanding these boundaries helps integrate Spring with Kubernetes intentionally and select only the features the application truly needs.
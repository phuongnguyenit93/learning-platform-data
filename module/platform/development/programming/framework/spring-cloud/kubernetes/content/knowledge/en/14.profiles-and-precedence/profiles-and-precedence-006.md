# Avoiding Dependency Cycles When Properties Are Required by the Loading Process Itself

## Objective and Context

In the `SPRING_CLOUD_KUBERNETES` module, a Spring application integrates with Kubernetes through DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. Before those components can use configuration, the application must determine which sources to read: whether to import Kubernetes configuration, which resources to read, in which namespace, and under which identity.

A common design flaw is placing the information needed to locate a configuration source inside that very source. For example: needing to read a ConfigMap in order to learn that ConfigMap's name; or needing to read a Secret to obtain the API token required to read that Secret. Changing precedence order cannot resolve this dependency relationship on its own.

This lesson helps you recognize dependency cycles, choose independent sources for early inputs, and construct an explainable configuration-loading path. Examples use **Spring Boot 3.5.x** and **Spring Cloud Kubernetes 3.3.x** with the Config Data mechanism. Dependencies should be managed via a compatible Spring Cloud BOM; if your project uses a different branch, check that branch's documentation.

## 1. Precedence and Data Availability Time Are Two Different Axes

Suppose two sources both define `orders.retry-count`. Once both have been read, Spring uses precedence order to decide the effective value.

However, for `spring.cloud.kubernetes.config.name`, the loader may need the value before sending the request to read the ConfigMap. If the property exists only inside the resource that has not yet been located, there is no data yet to participate in precedence comparison.

| Question | What to analyze |
| --- | --- |
| Two already-loaded sources both declare a key; which wins? | Precedence order |
| Reading source A requires key X; where does X exist before that step? | Timing and dependency relationship |
| Source A was not loaded because the profile was not active yet? | Activation condition |
| Value exists in `Environment`, yet the loader already chose its source earlier? | When the component consumes the property |

You can think of the value used by a loading step as coming from sources **already available at that step**, not from every source the application hopes to read later.

Spring Boot defines `PropertySource` ordering while also noting that certain sources are added too late for specific startup decisions. See [Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

## 2. Drawing the Loading Dependency Graph

By convention, an arrow `A -> B` means A must be available before B can execute.

A valid path:

```mermaid
flowchart LR
    D["Deployment and Pod metadata"] --> E["Initial profile, namespace, identity"]
    J["application.yaml packaged in image"] --> I["Import and source name declarations"]
    E --> R["Loader identifies ConfigMap/Secret"]
    I --> R
    R --> K["Read Kubernetes configuration"]
    K --> B["Bind business properties"]
    B --> A["Create application beans and clients"]
```

A dependency cycle:

```mermaid
flowchart LR
    C["Read target ConfigMap"] --> N["Obtain ConfigMap name from newly read data"]
    N --> C
```

No node in the cycle supplies an independent starting point. In practice, the application may throw an error, fall back to a default name, or read an unintended resource. Not every case produces an exception containing the word "circular".

To break the cycle, move at least one input to a source available prior to the step that requires it. In the example above, you can place the ConfigMap name in `application.yaml` packaged with the image or in a Pod environment variable.

### Distinguishing Loading Cycles from Placeholder Cycles

The two configurations below cause different problems:

```yaml
loader:
  target-name: ${settings.target-name}
```

If `settings.target-name` exists only in the source that `loader.target-name` is supposed to locate, this is a dependency across loading steps.

```yaml
settings:
  first: ${settings.second}
  second: ${settings.first}
```

In the second example, even after the document has been read, the two placeholders refer to each other circularly. You must fix the value relationship itself, not merely move which source holds the document.

The name `loader.target-name` in the example is an illustrative symbol, not a standard Spring Cloud Kubernetes property.

## 3. Listing Inputs Required Before Locating Sources

Not every property prefixed with `spring.` is read at the same moment. Map each property to the component that needs it.

| Input group | Example | Suitable source for the initial decision |
| --- | --- | --- |
| Initial config file discovery | `spring.config.name`, `spring.config.location`, `spring.config.additional-location` | Environment variables, Java system properties, launch arguments |
| Import source declaration | `spring.config.import` | An already-readable document or available launch source |
| Selecting the profile that unlocks an import document | `spring.profiles.active`, profile groups | Deployment or a document independent of that import itself |
| Selecting Kubernetes resources | `spring.cloud.kubernetes.config.name`, `sources` | Local configuration or available deployment inputs |
| Selecting namespace | `config.namespace`, `secrets.namespace`, or client namespace | Independent config, Downward API, or client namespace resolution |
| API connection and authentication | API address, CA, ServiceAccount identity | Runtime environment or platform-mounted files provisioned upfront |
| Business configuration after sources are read | Retries, timeouts, feature flags, downstream service credentials | ConfigMap, Secret, or chosen source |

`spring.config.name`, `spring.config.location`, and `spring.config.additional-location` are used very early to locate files. Putting them inside a file that they themselves are meant to locate usually fails to take effect. This rule is covered in [Spring Boot's config location documentation](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

A `spring.config.import` inside an already-read document can be valid. An imported document can also declare further imports. The key requirement is that each step has sufficient inputs from what is already reachable, without circling back to demand data that exists only in a step not yet executable.

Do not simply read imports top-to-bottom and assume every property from an earlier import is guaranteed to be available to every resolver below. The specific resolution/loading mechanism and extension must support that relationship. When designing critical inputs, an independent initial source is far easier to verify than a chain of imports relying on side effects.

## 4. Four Typical Dependency Cycle Scenarios

### 4.1. Application Name or ConfigMap Name Exists Only Inside the Target ConfigMap

A team creates ConfigMap `orders-settings` and puts inside it:

```yaml
data:
  spring.application.name: orders-service
  spring.cloud.kubernetes.config.name: orders-settings
  orders.retry-count: "5"
```

They expect the application to discover this resource by itself. Yet the loader needs the resource name before reading those keys. Without an independent selection, it may search using an already-known application name or another default name.

Spring Cloud Kubernetes supports selecting ConfigMaps by config name, application name, and corresponding defaults; it also provides the `sources` list for explicit selection. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

The fix: move the application identifier and target source name into local configuration or the Deployment. In this design, the selected ConfigMap holds only business properties.

A `spring.application.name` value may appear in another configuration source depending on project requirements. What must be avoided is relying on an **unread** value to decide the initial source. An accidental success where a default name happens to match the resource name does not prove the design is sound.

### 4.2. Target Namespace Exists Only Inside a Resource in That Namespace

Local example:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        name: orders-settings
        namespace: ${platform.config-namespace}
```

If `platform.config-namespace` exists only inside `orders-settings`, namespace selection cannot complete.

The fix: supply `platform.config-namespace` from the Deployment, or directly use a value derived independently from Pod metadata. Spring Cloud Kubernetes also resolves namespaces via client configuration and the ServiceAccount namespace file; you do not have to pull a key from a ConfigMap. See [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html).

Do not add an arbitrary fallback namespace just to silence the placeholder error. The application could read configuration from the wrong environment instead of failing on missing input.

### 4.3. The Profile Unlocking an Import Is Enabled Only Inside the Profile-Gated Source

Suppose only `application-k8s.yaml` contains:

```yaml
spring:
  config:
    import: "kubernetes:"
```

Yet `spring.profiles.active=k8s` is placed only inside the ConfigMap that this import would read. The document declaring the import is not active yet, so the path to the ConfigMap is never opened.

The fix:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: "k8s"
```

Or declare an appropriate profile mechanism in a root document independent of that import. Never place `spring.profiles.active` inside a document conditioned on `spring.config.activate.on-profile` hoping the document activates itself.

Spring Boot permits `spring.profiles.active` and `spring.profiles.default` only in profile-independent documents; `include` and `group` carry corresponding restrictions. See [Spring Boot Profiles](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html).

This does not mean remote configuration is forbidden from ever influencing profiles. The design must obey document rules and possess an independent initial reading path; never rely on an unreadable source to unlock itself.

### 4.4. Credentials to Read the Kubernetes API Are Obtainable Only via That Same API

The application needs token T to read Secret S, yet T is stored only inside S. Retrying will not conjure an initial identity.

Inside a Pod, you can use the platform-provided ServiceAccount identity with matching RBAC. A credential file mounted by the platform before the process starts can also serve as an independent input if the client is configured to use it.

Independence is evaluated from the perspective of the config-reading process. Kubelet provisioning a volume for a container is a different path from Java calling an API using credentials it does not yet have. Never store a token inside a source read by the very client lacking that token.

## 5. Designing a Clean Loading Path for `orders-service`

This example uses Config Data and an explicitly named ConfigMap source. Secret sources are left disabled so the lab stays focused on loading dependencies.

### 5.1. Dependency Already on the Classpath

The example chooses Fabric8:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

The version is managed via an aligned BOM. Do not combine the Fabric8 starter with a Kubernetes Java Client starter in the same example.

Declaring `spring.config.import: "kubernetes:"` does not fetch a missing dependency. The resolver must already exist on the classpath before processing that import type. The Kubernetes import mechanism is described in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

### 5.2. `application.yaml` Packaged in the Image

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: orders-settings
        namespace: ${POD_NAMESPACE}
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false

orders:
  retry-count: 2
```

Here:

- The image already provides the application name, import mechanism, and ConfigMap name.
- `POD_NAMESPACE` must exist before the loader needs to resolve the namespace.
- Profile-specific sources are disabled so the example selects only one ConfigMap.
- `orders.retry-count` is a business default, not information used to locate the source.
- `fail-fast` expresses intent to stop on loading errors, though required business properties should still be validated after loading.

The example omits a default value for `POD_NAMESPACE` to avoid silently choosing another namespace when the Deployment lacks the input.

### 5.3. Deployment Supplies Independent Inputs

Fragment inside the container spec:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: "prod"
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
```

The Downward API places the Pod's namespace into an environment variable before Java needs to read configuration. It does not require Java to read `orders-settings` to discover the namespace. See [Expose Pod Information to Containers Through Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/).

The example assumes the Pod runs in the `training` namespace, uses a ServiceAccount permitted to read ConfigMaps as the actual client accesses them, and can reach the API server. Those prerequisites must be provisioned separately; a YAML field does not grant RBAC by itself.

### 5.4. ConfigMap Contains Only Data Needed After Locating the Source

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  namespace: training
data:
  orders.retry-count: "5"
  orders.batch-size: "50"
  orders.config-marker: "training-settings-v1"
```

These keys do not re-determine the ConfigMap name, namespace, or profile that opened the import path. `orders.config-marker` is a non-sensitive marker for the hands-on exercise.

Assuming no other source overrides them, the application expects to receive these remote values and marker. Environment variables or launch arguments can still override properties; that is a post-load precedence concern, not a cycle-breaking mechanism.

### 5.5. Input Table for the Loading Path

| Needed value | Who supplies it? | Must `orders-settings` be read first? |
| --- | --- | --- |
| Source type `kubernetes:` | `application.yaml` in the image | No |
| Kubernetes resolver | Dependency on the classpath | No |
| Name `orders-settings` | `application.yaml` in the image | No |
| Namespace `training` | Downward API via `POD_NAMESPACE` | No |
| API identity and permissions | ServiceAccount, RBAC, and client | No |
| Retries and batch size | Selected ConfigMap | Yes, because this is the target data to load |

The final row is a valid dependency: business logic needs the remote configuration. No arrow points backward from that output to a missing input of the reading step itself.

## 6. Organizing Profiles Without Self-Locking the Loading Path

A profile group can be defined in a profile-independent local document:

```yaml
spring:
  profiles:
    group:
      production:
        - k8s
        - metrics
```

The Deployment activates `production`. Member profiles can unlock matching documents, such as `application-k8s.yaml` containing the import. Thus, the unlocking inputs reside in the Deployment and an already-reachable root document.

A conditional document can also contain an import:

```yaml
spring:
  config:
    activate:
      on-profile: k8s
    import: "kubernetes:"
```

This document requires the `k8s` profile to be established through an appropriate independent path. `on-profile` is a document applicability condition, not an instruction to enable the profile.

Do not place `spring.profiles.active` inside that conditional document itself. Also do not rely on a profile-specific ConfigMap to activate the profile needed to read it.

When switching from the unconditional import in section 5 to a profile-gated import, verify local execution behavior: without the matching profile active, the application may not attempt to read Kubernetes. That can be valid intent, yet must be distinguished from a deployment missing its profile variable.

## 7. Changes That Do Not Resolve Dependency Cycles

### Raising Precedence of an Unreadable Source

There is no value from an unlocated ConfigMap to elevate in precedence. You must first open the path to the source using already-available inputs.

If a key appears only after loading, do not assume every component that already read an old value will re-run automatically. Inspect when that component reads the property.

### Adding Retries or Increasing Timeouts

Retries help when inputs are right but the API is temporarily unavailable. They do not invent a missing ConfigMap name, namespace, resolver, or identity.

### Adding `optional:` to Ignore Errors

`optional:` is meant for cases where a missing source is acceptable under that mechanism. It is not a guarantee to suppress every placeholder failure, malformed document, or connection error across every extension.

If the source holds mandatory configuration, allowing the application to start with missing or wrong defaults may merely defer the failure to a business step.

### Using `@DependsOn` or Allowing Circular Bean References

`@DependsOn` controls bean creation ordering. The issue in this lesson lies earlier, in resolving and reading Config Data. Allowing circular bean references does not supply missing inputs to the config loader.

### Setting Properties in `@PostConstruct` or `ApplicationRunner`

These hooks run after startup phases that already needed source configuration. They are suitable for verifying outcomes or performing business work, not for fixing inputs missing during import resolution.

Likewise, a `@PropertySource` added during context refresh is not a general solution for properties consumed very early.

### Mixing Legacy Bootstrap with Config Data

In the Spring Cloud Kubernetes branch used here, pick one mechanism: legacy bootstrap or `spring.config.import`. Do not add `spring-cloud-starter-bootstrap` to try forcing everything to "load earlier" while keeping the matching Config Data configuration. This limitation is noted in the [PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 8. Diagnosing with Stage-by-Stage Evidence

Before changing configuration, build a table for the missing property:

| Property | Consuming component | Expected source | Ready when needed? |
| --- | --- | --- | --- |
| `POD_NAMESPACE` | Namespace selection | Downward API | Check Pod template |
| `spring.cloud.kubernetes.config.name` | ConfigMap selection | File in image | Check exact image/launch config |
| `spring.profiles.active` | Unlock profile documents | Deployment | Check env vars or args |
| API read token | Kubernetes client | ServiceAccount or independent source | Check identity provisioning |
| `orders.batch-size` | Business bean | Selected ConfigMap | Available only after remote read |

Isolation workflow:

1. Confirm whether Config Data or legacy bootstrap is active.
2. Confirm very early inputs and profiles from launch command, Pod template, and packaged files.
3. Determine the exact name and namespace of the intended source.
4. Check resource existence, network connectivity, and RBAC.
5. After the source is read, inspect binding and precedence of business keys.

Distinguish common failure categories:

| Symptom | Investigation direction |
| --- | --- |
| Source name/namespace placeholder fails to resolve | Input resides only in unread source or Deployment lacks variable |
| Kubernetes import type unrecognized | Missing dependency/resolver or wrong import syntax |
| Expected profile is not active | Profile activation path, document containing the import |
| Searches wrong name or wrong namespace | Value present when resolver runs, unexpected defaults |
| API returns `403` | Identity and permissions; do not blame precedence |
| API times out | Connectivity or API server availability; do not blame a dependency cycle |
| Bean lacks property despite source being read | Key name, binding type, source set, or overrides |

If enabling verbose logging for the loading phase, do so in a controlled diagnostic environment and inspect what gets emitted. Log only source names, stages, and statuses; never print tokens or entire Secrets.

A successful `ApplicationRunner` can verify business markers. However, when an error occurs before the context creates the runner, the absence of runner logs does not distinguish root causes; inspect the earlier loading stage instead.

## 9. Hands-on Exercises Proving Independent Inputs

Execute the scenarios below in a learning environment with image, dependencies, and permissions prepared. The snippets are configuration to place in your practice project, not resources automatically created by this article.

### Scenario A: Complete Loading Path

Use the configuration from section 5 and ConfigMap `training/orders-settings`.

Expectations:

- Namespace comes from the Pod, not from the ConfigMap.
- The loader knows the source name before calling the API.
- After loading, the application reads `orders.config-marker`.
- No initial input resolution errors occur.

If you add a startup check, require the marker to match the prepared non-sensitive value. This distinguishes a successful remote read from starting solely with defaults.

### Scenario B: Removing the Namespace Input from the Deployment

Remove `POD_NAMESPACE` while keeping `namespace: ${POD_NAMESPACE}`. Even if you put a `POD_NAMESPACE` key inside the ConfigMap, do not treat that as a fix: resource lookup still needs that input beforehand.

The expected outcome is detecting missing input configuration; the exact message depends on the resolution mechanism and version. Restore the Downward API rather than adding an arbitrary fallback.

### Scenario C: Hiding the Import Behind an Inactive Profile

Move the import declaration into `application-k8s.yaml`. Keep the `k8s` profile solely inside the remote ConfigMap with no independent activation path.

If the application does not attempt to read remote sources, that aligns with the condition never opening. Fix it by activating the profile in the Deployment or designing an appropriate root document, then re-verify the marker.

### Scenario D: Precedence Changes While the Loading Path Stays Valid

Once source configuration works, add an environment variable:

```yaml
env:
  - name: ORDERS_RETRYCOUNT
    value: "7"
```

This name follows environment-variable binding rules for `orders.retry-count`: dots become underscores, hyphens are stripped, and letters become uppercase.

Assuming no higher-precedence source exists, retry count can be overridden to `7` while the ConfigMap is still read properly. The remote marker helps prove these two things independently: source reading succeeded and final value selection applied.

This is a precedence matter, not a loading cycle. Remove the override variable after completing the practice scenario if you want to return to the remote value.

## 10. Keeping the Input Contract Stable Across Deployments

For each application, document explicitly:

```text
Loading mechanism: Config Data
Import declaration source: application.yaml in image
Profile decided by Deployment: prod
Initial ConfigMap name: orders-settings
Initial namespace: metadata.namespace via POD_NAMESPACE
API identity: Workload's ServiceAccount
Remote data: only the designated business properties
Remote read marker: orders.config-marker
Behavior when input is missing: fail and report an appropriate error
```

ConfigMaps or Secrets can be updated after the application starts, yet Configuration Watcher does not replace upfront input design. Do not assume a refresh will alter the import mechanism, classpath, profiles, or client identity.

If you need to change source names, namespace, or authentication method, treat it as an intentional deployment configuration change: update input sources, verify permissions, and re-verify a full startup.

An operable loading path has an independent starting point, progresses forward toward business configuration, and exhibits clear failure behavior when inputs are missing. Only when you can pinpoint each property's source at the exact moment it is needed does analyzing profiles and precedence stand on solid ground.

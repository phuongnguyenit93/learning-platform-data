# Role of PropertySource and Loading Precedence

In the **Config Data Loading** chapter of the **SPRING_CLOUD_KUBERNETES** module, understanding where a value comes from is the foundation for using ConfigMaps and Secrets correctly. A Pod that starts successfully does not prove the application is using a value just updated in Kubernetes.

This lesson focuses on how Spring represents configuration sources, resolves the winning value when keys collide, and delivers that value into the application. This knowledge also helps explain configuration for DiscoveryClient, Spring Cloud LoadBalancer, health indicators, and Configuration Watcher in real deployments.

## 1. Scenario: Editing a ConfigMap Without Changing Timeout

An `orders-service` service calls a payment system. The `orders.client.timeout` key appears in multiple places:

| Where declared | Value |
| --- | --- |
| `application.yaml` packaged in the JAR | `1s` |
| ConfigMap loaded via `spring.config.import` | `2s` |
| Container environment variable `ORDERS_CLIENT_TIMEOUT` | `3s` |
| Application argument `--orders.client.timeout=4s` | `4s` |

Assuming Config Data is used, Spring Boot keeps its default precedence mechanism, and all four sources are loaded, the effective timeout is **4 seconds**. When removing the application argument, the value becomes **3 seconds**. The ConfigMap still exists, but it is not the source deciding this key.

The goal when investigating is to answer four questions:

1. Which sources were actually added into `Environment`?
2. Which source has higher precedence for the key in question?
3. What data type was the value converted to?
4. When was the component using the value created or updated?

## 2. What Is PropertySource?

`PropertySource` is Spring's abstraction for a source of key–value pairs. A source can be environment variables, JVM system properties, configuration documents, or data read from Kubernetes. `Environment` provides a unified lookup across registered sources.

For a single key, Spring searches in precedence order and uses the first value found; later sources serve only as fallbacks for keys not yet found. Values of the same key are not concatenated. This lookup mechanism is described in [Spring Framework's Environment Abstraction](https://docs.spring.io/spring-framework/reference/core/beans/environment.html).

For example, two sources contain data:

```text
High-precedence source:
orders.client.timeout = 2s

Low-precedence source:
orders.client.timeout = 1s
orders.client.base-url = https://payments.example.invalid
```

Expected result:

```text
orders.client.timeout  -> 2s
orders.client.base-url -> https://payments.example.invalid
```

The higher source shadows only the `timeout` key; it does not wipe out the entire `orders.client` group from the lower source. This illustrates scalar keys, not a general merging rule for all collections during binding.

Distinguish three concepts:

| Concept | Responsibility |
| --- | --- |
| `PropertySource` | Supplies data and identifies the source |
| `Environment` | Looks up values across the configuration source system |
| `@ConfigurationProperties` | Binds a configuration group to a typed Java object |

Switching from `@Value` to `@ConfigurationProperties` does not create a higher-precedence source. Selecting the value and converting `2s` into a `Duration` are two separate steps.

## 3. How Does Config Data Bring PropertySources into the Application?

Config Data is Spring Boot's configuration loading mechanism, not the name of a ConfigMap or a single file. `ConfigDataEnvironmentPostProcessor` loads and applies Config Data to `Environment` during the environment preparation phase. See the [API of ConfigDataEnvironmentPostProcessor](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/context/config/ConfigDataEnvironmentPostProcessor.html).

You can visualize the processing flow as follows:

```mermaid
flowchart TD
    A["Startup configuration: app name, profiles, imports"] --> B["Locate and load Config Data"]
    K["Kubernetes API: ConfigMap or Secret"] --> B
    F["Application documents and imported files"] --> B
    B --> C["PropertySources in Environment"]
    E["Environment variables, JVM properties, app arguments"] --> C
    C --> D["Look up keys by precedence"]
    D --> G["Bind and convert types"]
    G --> H["Bean or client uses configuration"]
```

The diagram describes processing relationships, not which source ranks above which.

Example import declaration in `application.yaml`:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
```

The application needs a Spring Cloud Kubernetes Config library matching its Kubernetes client and Spring Boot/Spring Cloud version set. Simply writing `kubernetes:` does not supply a loader if the dependency is missing.

Application name, namespace, and source selection must be available when the loader needs them. Do not place the target ConfigMap name exclusively inside that same ConfigMap and expect the loader to read it before knowing where to look.

Two orderings must be kept separate:

- **Loading order:** the sequence of discovering documents, processing imports, and creating sources.
- **Precedence order:** the position used to resolve a key when multiple sources supply a value.

The rule "the source read later always wins" holds only within scopes where the loading mechanism defines it that way. It does not mean a ConfigMap read last over the network beats every environment variable.

## 4. Common Precedence Order in Spring Boot

The table below goes from **highest to lowest**, limited to common sources of a JAR/container application:

| Relative precedence | Source |
| --- | --- |
| Highest in table | Application arguments `--key=value` |
| ↓ | `SPRING_APPLICATION_JSON` |
| ↓ | JVM system properties, e.g., `-Dkey=value` |
| ↓ | Process environment variables |
| ↓ | `RandomValuePropertySource`, only for `random.*` |
| ↓ | Config Data, including application documents and imports |
| ↓ | Sources from `@PropertySource` |
| Lowest in table | Default properties of `SpringApplication` |

This is not the full list for servlet containers, tests, or DevTools. The table assumes no custom code reorders sources. `@PropertySource` is added during context refresh, so it is unsuitable for controlling settings needed very early. The full order is in [Spring Boot's Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

### Distinguish JVM Arguments from Application Arguments

```bash
java -Dorders.client.timeout=5s -jar orders-service.jar --orders.client.timeout=4s
```

In this command:

- `-Dorders.client.timeout=5s` is a JVM system property because it appears before `-jar`.
- `--orders.client.timeout=4s` is passed to the Spring Boot application.
- With command-line properties enabled by default, the final value is `4s`.

If `--orders.client.timeout` is omitted, the JVM property `5s` can beat the environment variable `3s`. Appearing in the same command line does not make them the same source type.

## 5. Precedence Inside Config Data

### 5.1. Imports and the Document Declaring the Import

With Spring Cloud Kubernetes using Config Data, imported configuration has higher precedence than the document that declared the import. If a list has multiple imports, later imports take precedence over earlier imports. Environment variables, JVM properties, and application arguments can still shadow those values. This is the rule of [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Example:

```yaml
spring:
  config:
    import:
      - "file:/etc/orders/shared.yaml"
      - "file:/etc/orders/service.yaml"

orders:
  client:
    timeout: 1s
```

Suppose both files exist; `shared.yaml` sets timeout `1500ms` and `service.yaml` sets timeout `2s`. With no higher source, the result is `2s`.

Swapping the two import entries changes the outcome. Moving the `orders` key above or below the `spring` key in the same document does not create a different precedence policy.

When reading complex configurations, map out "which document imports which document." A flat list of all files cannot fully express that relationship.

### 5.2. Profile-Specific Documents and File Locations

Among default locations, Spring Boot distinguishes configuration packaged inside the JAR, configuration outside the JAR, and profile-specific variants. Within the corresponding location scope, a profile document can override the base document. Changing `spring.config.location`, adding location groups, or having multiple imports makes the loading graph more complex; check [external application configuration rules](https://docs.spring.io/spring-boot/how-to/properties-and-configuration.html).

Narrow-scope example with only two files on the classpath:

```yaml
# application.yaml
orders:
  client:
    timeout: 1s
```

```yaml
# application-prod.yaml
orders:
  client:
    timeout: 1500ms
```

If `prod` is active and no other source sets this key, the timeout is `1500ms`. Do not generalize this to "profiles always win over everything": a matching environment variable can still beat both files.

## 6. Kubernetes Does Not Create a Single Precedence Order

The same ConfigMap can reach an application through different paths:

| How data enters the container/application | How Spring sees the data |
| --- | --- |
| `env`, `envFrom`, `configMapKeyRef` | Process environment variables |
| Volume containing YAML files imported via `file:` | Config Data from files |
| Volume with one file per key imported via `configtree:` | Config Data from directory tree |
| Spring Cloud Kubernetes reading via `kubernetes:` | Kubernetes configuration source in Config Data |

Therefore, the question "does ConfigMap or environment variable have higher precedence?" requires specifying how the ConfigMap is loaded. Kubernetes supports delivering ConfigMaps via environment variables, volumes, or the API; these paths have different update characteristics. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

In the opening example, the ConfigMap is read via `kubernetes:`, while `ORDERS_CLIENT_TIMEOUT` is an environment variable. The two sources belong to two different precedence tiers.

A common design mistake is injecting the same key from the same ConfigMap into the application via both `envFrom` and Kubernetes Config Data. Operations then monitors only the Kubernetes source and forgets that the copy in the container environment still wins.

### Internal Order of ConfigMap Data

Spring Cloud Kubernetes can process plain keys, YAML/properties contents, and profile variants. Under the documented rules, plain keys take precedence over profile file contents, which take precedence over base file contents; ConfigMaps in a `sources` list also have their own order. See [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Example with `spring.application.name=orders-service`, profile `prod`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service
  namespace: learning
data:
  orders-service.yaml: |-
    orders:
      client:
        timeout: 2s
  orders-service-prod.yaml: |-
    orders:
      client:
        timeout: 2500ms
  orders.client.timeout: "3s"
```

When this source is selected and processed under the rules above:

1. Base content supplies `2s`.
2. Profile content supplies `2500ms`.
3. Plain key `orders.client.timeout` makes the ConfigMap's value become `3s`.

`3s` is just the candidate from the Kubernetes source; it must still compete with higher tiers in `Environment`.

Choose one primary representation for a group of keys. Avoid placing the same key both inside embedded YAML and at the top level of `data`, because someone editing the YAML may miss the other override layer.

### Secrets Do Not Automatically Have the Highest Precedence

Sensitivity does not determine precedence. According to [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/order_of_configMaps_and_secrets.html), when both sources are enabled in the documented integration mechanism and share a key, ConfigMaps take precedence over Secrets.

Do not apply that rule mechanically to Secrets injected as environment variables or mounted files: in those cases, evaluate the corresponding loading path.

Avoid using a ConfigMap to put placeholder values for real password keys held in a Secret. For Secrets read via API, both feature configuration and permissions must be appropriate; permission to read ConfigMaps does not imply permission to read Secrets. [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html) outlines reading options and access boundaries.

## 7. End-to-End Example: Determining Effective Timeout

This example provides configuration snippets to drop into an existing demo application, not a full deployment bundle. Prerequisites:

- A Spring Boot application with a compatible Spring Cloud Kubernetes Config dependency, such as the Fabric8 Config starter when using Fabric8.
- Namespace `learning`, the ConfigMap below, and a ServiceAccount with ConfigMap read permissions for the client mechanism in use.
- Application image packaged with the illustrative `application.yaml`.
- Legacy bootstrap is not enabled in this Config Data example.

### 7.1. Configuration Packaged in the Application

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: learning
        name: orders-service
      secrets:
        enabled: false

orders:
  client:
    timeout: 1s
    base-url: https://payments.example.invalid
```

`example.invalid` is an illustrative address; the example only observes configuration and makes no requests to a payment system.

### 7.2. ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service
  namespace: learning
data:
  orders.client.timeout: "2s"
```

### 7.3. Bean Used to Observe Values

The Java snippet below is for projects using Java with record support:

```java
package example.orders;

import java.net.URI;
import java.time.Duration;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.ConfigurableEnvironment;

@SpringBootApplication
@EnableConfigurationProperties(OrdersApplication.ClientProperties.class)
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @ConfigurationProperties(prefix = "orders.client")
    public record ClientProperties(Duration timeout, URI baseUrl) {
    }

    @Bean
    ApplicationRunner showTimeout(
            ConfigurableEnvironment environment,
            ClientProperties properties) {
        return args -> {
            System.out.println("environment timeout = "
                    + environment.getProperty("orders.client.timeout"));
            System.out.println("bound timeout = " + properties.timeout());
        };
    }
}
```

In the baseline case with no higher source, expected output:

```text
environment timeout = 2s
bound timeout = PT2S
```

`PT2S` is the `Duration` representation for two seconds. Differences in printed format do not mean the two APIs selected different sources.

### 7.4. Add an Environment Variable

The following snippet belongs to the container in the Pod template:

```yaml
env:
  - name: ORDERS_CLIENT_TIMEOUT
    value: "3s"
```

For the active key, this environment variable supplies the value for `orders.client.timeout`. When a new Pod runs with that configuration, expected output:

```text
environment timeout = 3s
bound timeout = PT3S
```

Deleting the key from the ConfigMap will not remove the environment variable declared in the Pod template.

### 7.5. Add an Application Argument

If the image entrypoint runs `java -jar ...` and forwards container arguments to Spring Boot, you can add:

```yaml
args:
  - "--orders.client.timeout=4s"
```

Then the expected timeout is `4s`, bound as `PT4S`. If the entrypoint is a script that does not forward arguments, declaring `args` alone does not prove Spring Boot received the argument. Inspect the actual launch command.

Reasoning table for independent startups:

| Sources still setting timeout | Expected value |
| --- | --- |
| Base file | `1s` |
| Base file + ConfigMap import | `2s` |
| Above two sources + environment variable | `3s` |
| Above three sources + JVM property `5s` | `5s` |
| Above four sources + application argument `4s` | `4s` |

Each row assumes no extra custom sources or test configuration. These outcomes are predictions from the precedence model, not logs from an executed run.

## 8. Observe the Winning Source Instead of Guessing

### 8.1. Inspect the PropertySource List

You can temporarily add to the runner:

```java
int position = 0;
for (var source : environment.getPropertySources()) {
    System.out.printf("%02d | %s | %s%n",
            position++,
            source.getName(),
            source.getClass().getSimpleName());
}
```

This snippet prints only source names and classes without dumping all values. It helps confirm whether Kubernetes sources appear.

The list may include adapters or composite sources. In particular, an aggregate source such as `configurationProperties` does not mean the original data came from a file with that name. Do not pick the first familiar-looking name and conclude that physical source won.

### 8.2. Use Actuator When Access Is Properly Configured

The `env` endpoint inspects the configuration environment; `configprops` shows bound configuration properties objects. They answer two different questions: "what does the environment resolve?" and "what does the configuration bean hold?"

Endpoints must be enabled and exposed appropriately with access control. Values may be masked; there is no need to turn on full Secret display just to investigate source names. See [Actuator Endpoints and data sanitization](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

For a non-sensitive property such as timeout, cross-check:

1. Effective value of the key.
2. Source name and origin location info if provided by the endpoint.
3. Active profiles.
4. Value bound into the bean.
5. Actual value used by the client if the client copied configuration at initialization.

If the first item changed while the client still uses the old value, the issue is no longer just source precedence.

## 9. Loading the Right Source Does Not Imply Dynamic Updates

There are at least three states to observe independently:

```text
Data in Kubernetes
    -> Data loaded by the application
        -> State of the running bean/client
```

Configuration Watcher can participate in triggering a refresh for a Spring Cloud application, but having a mounted file updated does not by itself cause all Spring Boot beans to change. This mechanism is explained in [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Suppose:

- The ConfigMap initially sets `orders.client.timeout=2s`.
- The container currently has `ORDERS_CLIENT_TIMEOUT=3s`.
- An operator updates the ConfigMap to `5s`.

Even if ConfigMap reading and refresh both work, the effective timeout can remain `3s` because the environment source still has higher precedence. A Watcher's job is not to invert the precedence policy.

Another case: `Environment` already returns `5s`, yet the HTTP client was built once from the old value. You need an appropriate mechanism to update or recreate the client; changing a configuration source does not automatically fix state already copied into objects.

Do not use a restart as sole proof that source ordering is right. A restart only re-reads startup configuration; if the Pod template still sets the `3s` environment variable, that value keeps winning.

## 10. Distinguish Config Data from Legacy Bootstrap

An older application may use a bootstrap context to load remote sources. When reading documentation or logs, identify which mechanism is active before applying this lesson's precedence table.

Within Spring Cloud Kubernetes, do not combine loading Kubernetes properties via legacy bootstrap with loading via `spring.config.import` in the same configuration. [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html) requires choosing one or the other.

For this lesson:

- `spring.config.import: "kubernetes:"` is the entry point used.
- Do not add a bootstrap starter to "boost precedence."
- Do not treat the order of keys in `bootstrap.yaml` as a way to fix Config Data source ordering.
- When switching mechanisms, inventory existing sources and re-check overlapping keys after the change.

The examples do not assume a single specific release train. When applying them, use a compatible Spring Boot and Spring Cloud Kubernetes version set; loader details, source class names, or supported features may differ across version lines.

## 11. Workflow When a Value Is Not as Expected

Trace a specific key, such as `orders.client.timeout`, instead of inspecting the entire configuration system at once:

| Step | What to verify | Meaning |
| --- | --- | --- |
| 1 | Key name and expected value | Avoid investigating the wrong property |
| 2 | Whether ConfigMap/Secret enters via env, file, or API | Identify the precedence tier |
| 3 | Resource name, namespace, profile, and read permissions | Confirm the source is loaded |
| 4 | Application arguments, JVM properties, environment variables | Find higher sources shadowing the value |
| 5 | Imports, profile files, plain keys, and embedded YAML | Find overrides within Config Data |
| 6 | Value in Environment vs. bound bean | Separate resolution from binding |
| 7 | Actual state of the client after updates | Separate configuration from runtime behavior |

Some common symptoms:

- **Kubernetes source missing:** check dependencies, import, resource selection, namespace, connectivity, and RBAC before analyzing precedence.
- **Source and key present, but value differs:** look for the same key in higher-precedence sources.
- **Environment value right, but type conversion fails:** check units, formatting, and Java type; do not keep changing source ordering to fix bad data.
- **Bean holds old value after refresh:** inspect bean lifecycle and how the client retains configuration.
- **Replicas use different values:** compare deployment revisions, arguments, environment variables, and when each Pod loaded configuration.

After identifying the cause, remove unnecessary duplicate declarations or clarify key ownership. For example, if operations adjusts timeout via ConfigMap, avoid keeping a fixed override in the Pod template without a specific reason.

## 12. Relation to Choosing Spring Cloud Kubernetes Features

The same reasoning applies to configuration keys for discovery, load balancing, health monitoring, or watchers: first confirm the source supplying the key, then investigate feature behavior.

Not every application running on Kubernetes needs to read configuration via the API. If the requirement is merely loading files at startup, volumes and the corresponding Config Data mechanism may already suffice. When choosing Spring Cloud Kubernetes to read the API or watch changes, clearly define the benefits, access permissions, and how new configuration reaches running components.

An operationally sound design is one where every important value has a clear path: **origin → PropertySource → Environment → bean → application behavior**. For any overridden key, you should be able to explain which source wins and why.
# Precedence Order Between Packaged Files, Kubernetes Sources, and Environment Variables

In the **Profiles and Precedence** chapter of the **Spring Cloud Kubernetes** module, a common configuration pitfall is editing a ConfigMap yet seeing the application still use the old value. The cause may be an environment variable overriding the same property. To explain the final value, you must know both **which sources were loaded** and **which source has higher precedence**.

This lesson uses `catalog-service` with the non-sensitive property `catalog.client.timeout`. The main example uses three values: `30s` in the packaged file, `12s` in the ConfigMap, and `5s` in an environment variable. Examples target **Spring Boot 3.5.x**, **Spring Cloud Kubernetes 3.3.x**, **Fabric8**, and the **Config Data** mechanism.

## 1. The Order to Remember and When It Applies

In the example using `spring.config.import: "kubernetes:"` in the packaged `application.yaml`, with no profiles or other overriding sources:

```text
High precedence
    Process environment variables
    Kubernetes source imported by application.yaml
    application.yaml packaged inside the JAR
Low precedence
```

Imported sources take higher precedence than **the document declaring the import**. Environment variables in turn take higher precedence than the Config Data group. This is a rule of the configuration loading mechanism, not because Kubernetes knows a given value is "production configuration". [Kubernetes PropertySource Precedence Rules](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#property-source-precedence).

This three-layer model comes with a condition: no command-line arguments, Java system properties, JSON config, or additional sources alter the outcome. For a typical Spring Boot application, a simplified order from lowest to highest is:

| Source | Example |
|---|---|
| Config Data | Application files and imported configuration |
| Environment variables | `CATALOG_CLIENT_TIMEOUT=5s` |
| Java system properties | `-Dcatalog.client.timeout=4s` |
| SPRING_APPLICATION_JSON | JSON containing the corresponding property |
| Command-line arguments | `--catalog.client.timeout=3s` |

This simplified table omits sources specific to servlet containers, testing, or `Environment` customization. When other sources are involved, consult the full effective order. [Spring Boot 3.5 Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

## 2. Precedence Is Resolved Per Property

Spring aggregates `PropertySource` instances into `Environment`. For a single property such as timeout, the highest-precedence source **that provides that property** determines the value read.

Suppose:

| Property | File in JAR | ConfigMap | Environment variable | Effective value |
|---|---|---|---|---|
| `catalog.client.timeout` | 30s | 12s | 5s | 5s |
| `catalog.client.retries` | 2 | 4 | Absent | 4 |
| `catalog.display.title` | Catalog | Absent | Absent | Catalog |

The environment variable for timeout does not erase other properties in the ConfigMap or packaged file. It only supplies the winning value for that corresponding key.

```mermaid
flowchart TD
    A["Need catalog.client.timeout"] --> B{"Matching environment variable exists?"}
    B -->|Yes: 5s| C["Use 5s"]
    B -->|No| D{"Loaded Kubernetes source has key?"}
    D -->|Yes: 12s| E["Use 12s"]
    D -->|No| F["Use 30s from packaged file"]
```

The diagram describes only the three example sources after they have loaded successfully. If loading from Kubernetes fails, a `fail-fast` policy can halt the application; do not equate a source-loading failure with a source merely lacking a key.

## 3. Complete Example with Packaged File and ConfigMap

### 3.1. Dependency and File in the JAR

The application needs the starter to read ConfigMaps via the API:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

The version is managed by the Spring Cloud BOM compatible with the project's Spring Boot version. Use only one Kubernetes client family.

The sample application's `src/main/resources/application.yaml` file:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: catalog-runtime
        namespace: catalog-dev
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false

catalog:
  client:
    timeout: 30s
    retries: 2
  display:
    title: Catalog
```

The example fixes a single ConfigMap and disables the Secret PropertySource for clear observation. `include-profile-specific-sources: false` avoids reading additional profile-suffixed ConfigMaps. This is not a flag that disables Spring Boot profiles.

This lesson uses Config Data; do not simultaneously enable legacy bootstrap via `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled`. [Kubernetes PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

### 3.2. Kubernetes Source

The ConfigMap stores non-sensitive data:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
  namespace: catalog-dev
data:
  catalog.client.timeout: "12s"
  catalog.client.retries: "4"
```

The namespace and ConfigMap must exist. The Pod's ServiceAccount needs read permissions suited to the client in use, typically requiring verification of both `get` and `list`. The application must be able to load the source before precedence among values inside it even comes into play.

Spring Cloud Kubernetes can expose direct ConfigMap keys or embedded configuration file contents in a `PropertySource`. In the example above, the `catalog.client.timeout` key becomes a property with the same name. [ConfigMap PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

With no higher-precedence source, the result is timeout `12s`, retries `4`, title `Catalog`.

### 3.3. Overriding with an Environment Variable

The following snippet is the `env` section of the container running the application:

```yaml
env:
  - name: CATALOG_CLIENT_TIMEOUT
    value: "5s"
```

When the new container starts with this variable, the effective timeout is `5s`. The ConfigMap still contains `12s`; that value remains a candidate in `Environment`, just not the winning one for this key.

If you change the ConfigMap to `18s` while keeping the `5s` environment variable, the timeout remains `5s` after the sources reload. For the ConfigMap to control the timeout, remove the override from the new process's environment, then execute the appropriate application update workflow.

## 4. Environment Variable Names Must Map Correctly

With standard Spring Boot configuration, convert a property name to an environment variable name in these steps: replace dots with underscores, remove dashes, and convert to uppercase.

| Property | Environment variable used during binding |
|---|---|
| `catalog.client.timeout` | `CATALOG_CLIENT_TIMEOUT` |
| `catalog.client.max-retries` | `CATALOG_CLIENT_MAXRETRIES` |
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |

Do not automatically insert underscores for every word boundary in a Java name. Specifically, camelCase field names in Java are not a direct rule for naming environment variables. [Binding from Environment Variables](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.relaxed-binding.environment-variables).

You should use canonical property names, such as `catalog.client.max-retries`, when declaring them in YAML and documenting configuration contracts.

An environment variable with an invalid value also does not mean Spring will skip it and fall back to the ConfigMap. For instance, if `catalog.client.timeout` binds to a `Duration`, `CATALOG_CLIENT_TIMEOUT=not-a-duration` can cause binding to fail; do not expect it to silently fall back to `12s`.

## 5. Kubernetes Origin Differs from Spring Precedence Layer

The same ConfigMap can reach an application through multiple paths:

| How data enters the application | What Spring sees | What determines precedence |
|---|---|---|
| Spring Cloud Kubernetes reads ConfigMap via API with Config Data | `PropertySource` from Kubernetes import | Config Data rules and import position |
| Pod uses `configMapKeyRef` to create an environment variable | Process environment variable | Environment variable precedence layer |
| Pod mounts ConfigMap as a file and Spring reads that file | Config Data from file | File/location/import position in configuration |
| Pod mounts file but Spring does not read it | No corresponding property | No source added to `Environment` |

Kubernetes supports consuming ConfigMaps via environment variables, arguments, volumes, or API reads. Therefore, the ConfigMap resource name alone does not determine the data's precedence inside Spring. [Ways to Use a ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/).

For example, instead of reading timeout directly via the API, a Pod can pull a ConfigMap key into an environment variable:

```yaml
env:
  - name: CATALOG_CLIENT_TIMEOUT
    valueFrom:
      configMapKeyRef:
        name: catalog-runtime
        key: catalog.client.timeout
```

Here, the data originates from the ConfigMap yet arrives in Spring as `CATALOG_CLIENT_TIMEOUT`. It enters the environment variable layer, not the Kubernetes import layer.

If both paths are configured simultaneously, the application has two providers of the same property at two different precedence layers. Changing the reading path must be treated as a configuration architecture change, even if the ConfigMap name stays identical.

Values in `env` and `envFrom` belong to the container's environment configuration. Inspect the actual Pod and the Java launch entrypoint, not merely variables in the deployer's terminal. [Define Environment Variables for a Container](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/).

## 6. Profiles and Import Placement Affect Config Data Sources

### 6.1. Profiles Select Additional Config, Not Above All Precedence Layers

Enabling `prod` can make Spring also read `application-prod.yaml`. That does not elevate the profile file above environment variables or command-line arguments.

`spring.profiles.active` is itself a property subject to `Environment` precedence rules. When you need to select a deployment profile, you can use:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: prod
```

Do not place `spring.profiles.active` inside a profile file itself such as `application-prod.yaml` to self-activate that file. [Spring Boot 3.5 Profiles](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html).

### 6.2. Example with Explicit Import Placement

This is an **alternative approach** to the main example:

1. Keep default values and settings selecting `catalog-runtime` in `application.yaml`.
2. Move the `spring.config.import` declaration out of that file into `application-prod.yaml`.
3. Enable the `prod` profile.
4. Keep `include-profile-specific-sources: false` so only the specified ConfigMap is read.

Contents of the packaged `application-prod.yaml`:

```yaml
spring:
  config:
    import: "kubernetes:"

catalog:
  client:
    timeout: 25s
```

In this approach:

| Source | Timeout |
|---|---|
| Packaged `application.yaml` | 30s |
| `application-prod.yaml` declaring the import | 25s |
| ConfigMap imported from the prod document | 12s |
| Environment variable, if present | 5s |

With only the three Config Data sources above, the result is `12s` because an import has higher precedence than the document declaring it. If the environment variable is added, the result becomes `5s`.

Do not generalize "profiles always beat Kubernetes" or "Kubernetes always beats every file" based solely on source names. To compare Config Data entries, identify the document declaring the import and all other loaded documents/files. With multiple locations in a single `spring.config.import`, later imported entries take higher precedence than earlier ones. [Precedence Between Imports](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#property-source-precedence).

### 6.3. Files Outside the JAR Must Be Evaluated Separately

A file mounted at `/etc/catalog/application.yaml` is not read automatically simply because it sits inside the Pod. Spring must discover it through a supported location or an import declaration.

Among Spring Boot's default locations, an application file outside the JAR can override the packaged file. However, do not lump every external file into one absolute precedence tier while ignoring import placement. With multiple locations, profiles, and imports, inspect the actual Config Data order that was constructed.

To avoid operational confusion, record the exact file paths being read and where imports are declared, rather than merely writing "config from Kubernetes".

## 7. Precedence Between ConfigMap and Secret Is a Separate Question

The main example disables Secrets to compare only three layers. If both ConfigMap and Secret `PropertySource`s are enabled simultaneously, also inspect the ordering within the Kubernetes source group.

Spring Cloud Kubernetes 3.3 documentation specifies that when both provide the same property, the value from the ConfigMap takes higher precedence than the Secret. Do not assume a Secret always wins just because its data is more sensitive. [Order of ConfigMaps and Secrets 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/order_of_configMaps_and_secrets.html).

The example uses only a non-sensitive value for illustration:

| Source | `catalog.client.timeout` |
|---|---|
| Packaged file declaring import | 30s |
| Secret PropertySource | 18s |
| ConfigMap PropertySource | 12s |
| Environment variable | 5s |

With the example's Config Data loading setup, `5s` still wins. Once the environment variable is removed, the ConfigMap beats the Secret for this key.

This rule applies to Spring Cloud Kubernetes `PropertySource`s. If a Secret is used to populate Pod environment variables, that data enters the environment variable layer as analyzed in section 5.

With real data, separate key scopes: credentials in Secrets, non-sensitive configuration in ConfigMaps. Avoid declaring the same secret property name in both sources and relying on precedence to mask one value.

## 8. Observing Effective Values and Sources Sharing a Key

Reading a ConfigMap with `kubectl` only proves what is stored in Kubernetes. It does not prove the application loaded that value or that it won in `Environment`.

The following Java snippet uses the non-sensitive timeout property for startup observation. Place the class within component scan scope:

```java
import java.time.Duration;
import java.util.Arrays;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(PrecedenceProbe.ClientProperties.class)
public class PrecedenceProbe {

    private static final Logger log =
            LoggerFactory.getLogger(PrecedenceProbe.class);

    private static final String KEY = "catalog.client.timeout";

    @Bean
    ApplicationRunner reportPrecedence(
            ConfigurableEnvironment environment,
            ClientProperties properties) {

        return args -> {
            log.info("activeProfiles={}",
                    Arrays.toString(environment.getActiveProfiles()));
            log.info("catalog.client.timeout={}", properties.timeout());

            for (PropertySource<?> source : environment.getPropertySources()) {
                if ("configurationProperties".equals(source.getName())) {
                    continue;
                }
                if (source.containsProperty(KEY)) {
                    log.info("PropertySource contains key: {}", source.getName());
                }
            }
        };
    }

    @ConfigurationProperties(prefix = "catalog.client")
    public record ClientProperties(Duration timeout) {
    }
}
```

With the `5s` environment variable, the logged `Duration` value typically formats as `PT5S`. Sources containing the key are listed in `Environment` order, making it easy to see `systemEnvironment` and the Kubernetes source both participating.

The composite `configurationProperties` source is skipped in the loop because it is a lookup helper layer rather than a raw data source. Another `PropertySource` may also wrap multiple child sources; when finer-grained tracing is needed, use origin metadata or an appropriate configuration diagnostic tool.

This sample logs only a single key known to be non-sensitive, rather than iterating and printing every value. Actuator `env` and `configprops` can assist diagnostics, but access must be secured and value masking preserved; do not expose them publicly just to debug a timeout issue. [Spring Boot 3.5 Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

If application code calls `System.getenv()` directly or reads a file manually instead of using `Environment`/binding, examine that logic separately. It can bypass the precedence order described in this lesson.

## 9. Editing a Source Does Not Guarantee the In-Use Value Changed

Three distinct questions arise when a ConfigMap changes:

1. Has the value in Kubernetes changed?
2. Has the `PropertySource` inside the process been updated?
3. Have the active beans or clients received the new value?

For example, changing the ConfigMap timeout from `12s` to `18s`:

| State | What can be observed |
|---|---|
| `PropertySource` not reloaded yet | Application still sees the previously loaded data |
| Reloaded, but `5s` env var still exists | `Environment` still selects `5s` |
| Reloaded, env var removed in new container | ConfigMap can dictate `18s` |
| `Environment` changed, but client keeps old timeout | Client behavior has not changed yet |

ConfigMaps consumed as environment variables do not auto-update inside a running container. Files from a ConfigMap volume have an update mechanism, yet the application still needs to re-read the data and apply changes. [Updating ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Similarly, Configuration Watcher or refresh does not invert precedence order. If a higher-precedence source still defines the key, updating a lower-precedence source will not make it win.

The `PrecedenceProbe` sample runs at startup rather than acting as a change watcher. To observe post-update values, follow your designed refresh or rollout workflow and verify both `Environment` and the configuration-dependent clients.

## 10. Diagnosing Unexpected Outcomes

| Symptom | Cause to check | Action |
|---|---|---|
| ConfigMap is `12s` but app uses `5s` | Environment variable with same key | Inspect `env`/`envFrom` of the actual container |
| Env var removed yet still uses `4s` | Java system property or higher source | Check how the entrypoint launches the JVM |
| `prod` enabled yet timeout differs from prod file | Another source has higher precedence | Inspect import placement and `PropertySource` list |
| Kubernetes source not seen | Missing starter/import, wrong name/namespace, permission error | Verify source loading before analyzing precedence |
| File mounted yet value unchanged | File not read by Spring | Check `location`/`import` and mount path |
| ConfigMap edited yet value remains old | `PropertySource` or bean not updated | Check refresh/rollout workflow |
| `Duration` binding fails | Winning source provides an invalid string | Fix the value in the winning source, not only in ConfigMap |
| Value in tests differs from Pod | Tests add their own precedence source | Compare configuration sources across both environments |

A Java system property looks like:

```shell
java -Dcatalog.client.timeout=4s -jar catalog-service.jar
```

`-D` precedes `-jar` because it is a JVM option. If the `5s` environment variable is still present, the `4s` system property wins in a standard environment. [System Properties and Environment Variable Ordering](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/env/StandardEnvironment.html).

An application argument looks like:

```shell
java -jar catalog-service.jar --catalog.client.timeout=3s
```

Following the simplified order at the start of this lesson, this argument overrides lower sources when default command-line argument handling is enabled.

When recording findings, capture: active profiles, canonical key name, loaded sources, winning source, and observation timestamp. For sensitive keys, record only source metadata and verification status—never record the value.

## 11. Practice: Predicting Outcomes Before Running

Use the same application image and lab ConfigMap, changing only one variable per run:

| Run | Condition | Expected timeout |
|---|---|---|
| 1 | JAR file 30s, ConfigMap 12s, no env or higher source | 12s |
| 2 | Same as run 1, add env 5s | 5s |
| 3 | ConfigMap changed to 18s, env still 5s, app reloaded sources | 5s |
| 4 | ConfigMap 18s, env removed in new container, no higher source | 18s |
| 5 | Same as run 4, add system property 4s | 4s |
| 6 | Same as run 5, add application argument 3s | 3s |
| 7 | Kubernetes source loaded but lacks timeout key; no higher source | 30s |
| 8 | Import-in-prod-file approach from section 6, ConfigMap 12s, env 5s | 5s |

In run 7, distinguish "source loaded but missing key" from "source loading failed". API errors or `fail-fast` failures must not be treated as a normal fallback to defaults.

After each run, compare your predicted value against the bound value and the list of sources containing the key. If the result differs, inspect data delivery paths and higher-precedence sources before rearranging YAML lines.

In real deployments, packaged files should hold defaults, ConfigMaps should hold environment configuration, and environment variable overrides should have an explicit purpose. A forgotten temporary override can silently render subsequent ConfigMap updates ineffective.

# Profile-Specific Configuration in Multi-Document YAML

In the **Profiles and Precedence** chapter of the **SPRING_CLOUD_KUBERNETES** module, a common requirement is keeping shared values and environment variants inside the same YAML content. For instance, `inventory-service` needs different timeouts when running locally, in production, and in production on Kubernetes.

Multi-document YAML lets you express those variants using `---`. However, three distinct concerns must be kept separate: splitting YAML documents, activating profiles, and determining which value wins when multiple sources declare the same property.

This lesson uses Spring Boot's `spring.config.activate.on-profile` syntax with Config Data. The section on reading ConfigMaps via the API targets Spring Cloud Kubernetes **5.1.0**. When applying this, choose Spring Boot, Spring Cloud, and starters from your project's compatible version matrix; do not infer project versions from the examples.

## 1. One Physical File, Multiple Logical Documents

A single `application.yaml` file can contain multiple YAML documents:

```yaml
inventory:
  client:
    timeout: 2s
---
spring:
  config:
    activate:
      on-profile: "dev"
inventory:
  client:
    timeout: 5s
```

There are two documents:

- The first document has no profile condition and supplies shared values.
- The second document is selected only when the `dev` condition matches.

When the `dev` profile is active, the timeout in this example is `5s`. When `dev` is inactive and no other source overrides it, the timeout is `2s`.

The `---` separator by itself only splits documents. It does not mean "the next part is dev", does not create a profile, and does not guarantee that the data following it will be used by Spring.

Property names must also stay consistent. Two documents both declaring `inventory.client.timeout` are two candidates for the same setting; they do not create two separate HTTP clients.

## 2. Complete Example: Shared, dev, prod, and prod on Kubernetes

Illustrative `application.yaml` contents:

```yaml
spring:
  application:
    name: inventory-service

inventory:
  client:
    base-url: "http://localhost:8091"
    timeout: 2s
  audit-enabled: false

---
spring:
  config:
    activate:
      on-profile: "dev"

inventory:
  client:
    timeout: 5s

---
spring:
  config:
    activate:
      on-profile: "prod"

inventory:
  client:
    base-url: "https://inventory.example"
    timeout: 800ms
  audit-enabled: true

---
spring:
  config:
    activate:
      on-profile: "prod & kubernetes"

inventory:
  client:
    base-url: "http://inventory-api:8080"
    timeout: 500ms
```

`inventory.*` are custom business properties defined by the application. The application must bind and consume them; writing `timeout` in YAML does not automatically configure every HTTP client.

The addresses are illustrative. `inventory-api` assumes a Service matching Pod DNS resolution, not proof that the Service already exists.

### Which Documents Get Selected?

| Active profiles | Selected documents | Expected Base URL | Expected Timeout | Audit |
| --- | --- | --- | --- | --- |
| No explicit profile declared | Shared | `http://localhost:8091` | `2s` | `false` |
| `dev` | Shared, dev | `http://localhost:8091` | `5s` | `false` |
| `prod` | Shared, prod | `https://inventory.example` | `800ms` | `true` |
| `prod,kubernetes` | Shared, prod, prod & kubernetes | `http://inventory-api:8080` | `500ms` | `true` |
| `dev,prod` | Shared, dev, prod | `https://inventory.example` | `800ms` | `true` |

This table assumes only the illustrative content determines these keys and no other source overrides them. When no explicit profile is declared, Spring still has a default profile mechanism; do not read the first row as meaning Spring has no concept of profiles at all.

In the `prod,kubernetes` row:

1. The shared section provides all initial values.
2. The `prod` document replaces URL, timeout, and audit.
3. The final document replaces URL and timeout.
4. Audit remains `true` because the final document does not redeclare that key.

A conditional document is not a standalone configuration file that must redeclare the entire tree. Unchanged keys can still be resolved from the shared section or another source.

Having both `dev` and `prod` active simultaneously is valid as an expression, though rarely the deployment intent. Do not rely on profile names to assume two environments are mutually exclusive.

## 3. Understanding the "Later Document Wins" Rule Properly

For files processed by **Spring Boot Config Data**, documents are evaluated in file order; an activated later document can override keys from an earlier document. See [Working With Multi-Document Files](https://docs.spring.io/spring-boot/4.0/reference/features/external-config.html#features.external-config.files.multi-document).

In the example, the `prod & kubernetes` document does not win because its expression is "more specific". It wins overlapping keys because it appears after the other matching documents in this layout.

If you move the `prod` document below the `prod & kubernetes` document, `prod`'s `800ms` timeout can override `500ms`. There is no rule that automatically ranks expressions with more conditions ahead of expressions with fewer conditions.

### Scope of That Statement

There are two separate orderings:

| Scope | Question to resolve |
| --- | --- |
| Within a single YAML content | Which documents match and how are they combined? |
| Across `PropertySource`s | Does a value from file, import, environment, or command line have higher precedence? |

A YAML line at the bottom of a file does not automatically beat environment variables or command-line arguments.

In addition, do not assume every loader processes multi-document YAML identically to Spring Boot. In Spring Cloud Kubernetes 5.1.0, the API-reading path's [ProfileActivationAwareYamlPropertiesFactoryBean](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ProfileActivationAwareYamlPropertiesFactoryBean.java) separates shared documents from profile-conditional documents, applying shared documents before conditional ones.

Therefore, do not rely on a trick of placing a shared document at the end to override profiles when switching between the API loader and Boot-loaded files. Laying out **shared section first, profile-specific sections afterward** as in the example keeps intent clear and avoids depending on this difference.

The `dev,prod` order in a profile list is not a general rule for reversing the order of documents within the same YAML. For the two profile documents in the example, the `prod` document still sits after `dev`. Do not extrapolate this observation to the order of `application-dev.yaml`, `application-prod.yaml`, or other imported sources.

## 4. Activating Profiles vs. Setting Document Conditions

These two properties have distinct roles:

| Property | Role |
| --- | --- |
| `spring.profiles.active` | Requests activation of the specified profiles |
| `spring.config.activate.on-profile` | Condition controlling whether a configuration document is selected |

Example:

```yaml
spring:
  config:
    activate:
      on-profile: "prod"
```

The snippet above means "select this document when `prod` matches". It does not mean "enable `prod`".

### Activating at Application Launch

With the packaged demo application using `application.yaml` from section 2:

```powershell
java -jar inventory-service.jar --spring.profiles.active=dev
java -jar inventory-service.jar --spring.profiles.active=prod,kubernetes
```

These are two alternative runs for comparison, not a requirement to run both simultaneously.

In the container configuration of a Deployment:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: "prod,kubernetes"
```

This fragment belongs inside the target container, not under the Deployment's `metadata`.

A namespace named `prod`, a label `environment=prod`, or a ConfigMap name ending in `-prod` does not automatically activate the Spring `prod` profile. There is also no universal rule that running on Kubernetes automatically activates a Spring profile named `kubernetes`.

Spring Boot provides a separate `on-cloud-platform` condition for documents processed by Config Data. Platform conditions and Spring profile names are two different mechanisms; whether a remote-content loader supports them must be verified separately.

### Avoid Activation Loops Inside Conditional Documents

With Spring Boot Config Data, `spring.profiles.active` and `spring.profiles.default` may only be placed in profile-independent documents. `spring.profiles.include` and profile group definitions must obey corresponding constraints as well. See [Profiles](https://docs.spring.io/spring-boot/4.0/reference/features/profiles.html).

Do not write:

```yaml
# Illustrates an invalid configuration with Spring Boot Config Data.
spring:
  config:
    activate:
      on-profile: "prod"
  profiles:
    active: "kubernetes"
```

If you need a set of profiles enabled together, define a group in the shared section:

```yaml
spring:
  profiles:
    group:
      production:
        - prod
        - kubernetes
```

Then activate `production` at launch time. Do not place this group definition inside a profile-conditional document itself.

For the ConfigMap-via-API example in a later section, profiles are supplied from the launch environment. That lets the loader know the active profile set before selecting ConfigMap data.

## 5. Profile Expressions and Data Types to Watch

Explicit expressions can be used:

| `on-profile` value | Condition |
| --- | --- |
| `"dev"` | `dev` profile matches |
| `"prod & kubernetes"` | Both `prod` and `kubernetes` match |
| `"prod | staging"` | At least one of `prod` or `staging` matches |
| `"!prod"` | `prod` does not match |

`"!prod"` matches every case where `prod` is absent; it does not mean "for `dev` only".

When combining `&` and `|`, use parentheses to define grouping, for example `"(prod | staging) & kubernetes"`. Expression rules are documented in [Spring Framework Profiles](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/env/Profiles.html).

Wrap expressions in quotes so they remain unambiguous YAML strings. In particular, prevent a leading `!` or `&` from being parsed as YAML tag or anchor syntax.

### Lists Do Not Auto-Append Across Profiles

For settings bound by Spring Boot as a `List`, a higher-precedence list replaces a lower-precedence list rather than appending elements. Example independent of section 2:

```yaml
inventory:
  regions:
    - north
    - central
---
spring:
  config:
    activate:
      on-profile: "dev"
inventory:
  regions:
    - sandbox
```

When `dev` is active, the expected list is `[sandbox]`, not `[north, central, sandbox]`. See [Merging Complex Types](https://docs.spring.io/spring-boot/4.0/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.merging-complex-types).

When moving content to another loader, verify how that loader combines structures and constructs `PropertySource`s. For list-based settings, declare the complete desired list in the override section so intent stays easy to inspect.

Values like `800ms` and `2s` only become durations when the consuming component or binding mechanism parses them into the appropriate type. Multi-document YAML selects which configuration value is chosen; it does not verify that the HTTP client applied the timeout.

## 6. Putting Multi-Document YAML Inside a ConfigMap

There are two YAML layers to distinguish:

1. The Kubernetes resource YAML, containing `apiVersion`, `kind`, `metadata`, and `data`.
2. The application YAML string stored inside a key under `data`.

Example using a file-like key named after the application:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-settings
  namespace: training
data:
  inventory-service.yaml: |-
    inventory:
      client:
        base-url: "http://localhost:8091"
        timeout: 2s
      audit-enabled: false

    ---
    spring:
      config:
        activate:
          on-profile: "dev"
    inventory:
      client:
        timeout: 5s

    ---
    spring:
      config:
        activate:
          on-profile: "prod"
    inventory:
      client:
        base-url: "https://inventory.example"
        timeout: 800ms
      audit-enabled: true

    ---
    spring:
      config:
        activate:
          on-profile: "prod & kubernetes"
    inventory:
      client:
        base-url: "http://inventory-api:8080"
        timeout: 500ms
```

Kubernetes stores `data.inventory-service.yaml` as a plain string. It does not pick the `prod` document based on namespace or labels. Storing file-formatted data in a ConfigMap is covered in [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

The `---` markers inside the `|-` block are indented along with the string contents. Once fetched as a string or mounted as a file, they act as application YAML document separators.

Conversely, a `---` at the top level of the manifest splits two Kubernetes resources. Placing it at the wrong indentation changes structural meaning, not merely formatting.

Use a literal block scalar `|` or `|-` to preserve line breaks. Do not substitute a folded block `>` when the content must retain YAML structure and document separators.

### Path A: Spring Cloud Kubernetes Reads the ConfigMap via the API

Prerequisites for the example:

- A compatible Config starter, such as `spring-cloud-starter-kubernetes-fabric8-config` from an aligned BOM.
- The client can authenticate to the Kubernetes API.
- The ServiceAccount has permissions matching the requests the client/version actually performs.
- The `training` namespace and `inventory-settings` ConfigMap already exist.
- Profiles are supplied from the launch environment.

Configuration packaged inside the application so the loader knows which source to look up:

```yaml
spring:
  application:
    name: inventory-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: inventory-settings
        namespace: training
        include-profile-specific-sources: false
        use-name-as-prefix: false
      secrets:
        enabled: false
      discovery:
        enabled: false
```

Container configuration:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: "prod,kubernetes"
```

These two fragments illustrate application and container configuration, not a complete Deployment. Do not place the source name or import configuration exclusively inside the very ConfigMap that has not been located yet.

Names in the example serve distinct roles:

| Value | Role |
| --- | --- |
| `inventory-service` | `spring.application.name` |
| `inventory-settings` | ConfigMap resource name |
| `inventory-service.yaml` | Data key holding YAML, matching the application name |
| `prod`, `kubernetes` | Active Spring profiles |

`include-profile-specific-sources: false` prevents looking up additional profile-named resources in this example. It does not disable evaluating `on-profile` inside the YAML string.

`use-name-as-prefix: false` keeps keys usable as `inventory.client.timeout`. If source-name prefixing is enabled, recheck the property names your application reads.

[Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html) explains resource selection and YAML key handling. The 5.1.0 matcher comparing `on-profile` against the environment's active profiles lives in [PropertySourceUtils](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/PropertySourceUtils.java).

Do not combine Config Data imports with legacy bootstrap to reload the same source twice. Requirements for the import path are documented in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

This example only needs configuration loading. DiscoveryClient, Spring Cloud LoadBalancer, Secret reading, and Configuration Watcher are not prerequisites for understanding or using these profile documents.

### Path B: Mounting Contents as a File for Spring Boot

You can use the same ConfigMap to materialize `application.yaml` and let Spring Boot read it with Config Data. In that case, the process does not need to call the ConfigMap API itself just to read that file.

Addition to the Pod template:

```yaml
spec:
  template:
    spec:
      containers:
        - name: inventory-service
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "prod,kubernetes"
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "file:/etc/inventory-config/"
          volumeMounts:
            - name: inventory-config
              mountPath: /etc/inventory-config
              readOnly: true
      volumes:
        - name: inventory-config
          configMap:
            name: inventory-settings
            items:
              - key: inventory-service.yaml
                path: application.yaml
```

This is also a fragment to integrate into an existing Deployment. `SPRING_CONFIG_ADDITIONAL_LOCATION` adds a config directory; the trailing `/` indicates it is a directory to search for config files.

On this path, the application sees `/etc/inventory-config/application.yaml`. The original key name inside the ConfigMap no longer has to be guessed by Boot because `items.path` maps it explicitly.

When practicing Path B, do not keep `spring.config.import: "kubernetes:"` just to reload the exact same data. Comparing the two paths in separate configurations avoids unintentionally creating duplicate sources for the same keys.

Injecting the whole YAML string into an environment variable via `envFrom` does not tell Spring to parse that string into documents and business keys. Choose a supported loading mechanism.

## 7. Profile Sections Are Still Subject to Source Precedence

On the API path using Config Data import, imported values take higher precedence than the document declaring the import. Higher-precedence sources such as environment variables and command-line arguments can still override values from the import. See [Property source precedence](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#_property_source_precedence).

Suppose `prod,kubernetes` is active and there are no other external sources:

```text
inventory.client.timeout = 500ms
```

If the container additionally has:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: "prod,kubernetes"
  - name: INVENTORY_CLIENT_TIMEOUT
    value: "300ms"
```

then the expected effective value is `300ms`.

With the demo application using standard Config Data and command-line properties still enabled:

```powershell
java -jar inventory-service.jar --spring.profiles.active=prod,kubernetes --inventory.client.timeout=250ms
```

The command-line value `250ms` has higher precedence than files/imports and environment variables in the example.

| Condition | Expected timeout |
| --- | --- |
| Documents from section 2 only, `prod,kubernetes` active | `500ms` |
| Add environment variable `INVENTORY_CLIENT_TIMEOUT=300ms` | `300ms` |
| Add command-line `--inventory.client.timeout=250ms` | `250ms` |

Other values continue to resolve from their respective per-key sources. The entire `prod & kubernetes` document is not discarded just because one timeout key is overridden.

If your deployment adds profile-specific files, multiple ConfigMaps, Config Server, Secret sources, or custom `PropertySource` code, account for all of those sources too. The table above does not replace checking the actual environment.

Do not treat "ConfigMap always beats local" as a rule independent of the loading mechanism. Config Data and legacy bootstrap organize sources differently.

## 8. Verifying Using Non-Sensitive Configuration Keys

You can place the following class in a package scanned by the Spring application:

```java
import java.util.Arrays;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
class ProfileConfigurationReport {

    @Bean
    ApplicationRunner reportProfileConfiguration(Environment environment) {
        return args -> {
            System.out.println(
                    "activeProfiles=" +
                    Arrays.toString(environment.getActiveProfiles()));

            String[] keys = {
                    "inventory.client.base-url",
                    "inventory.client.timeout",
                    "inventory.audit-enabled"
            };

            for (String key : keys) {
                System.out.println(key + "=" + environment.getProperty(key));
            }
        };
    }
}
```

This snippet reads exactly three demo keys known to contain no credentials. It does not dump the entire `Environment` and does not expose management endpoints on its own.

With `prod,kubernetes` active and no external overrides, the expected output is:

```text
activeProfiles=[prod, kubernetes]
inventory.client.base-url=http://inventory-api:8080
inventory.client.timeout=500ms
inventory.audit-enabled=true
```

This is the expected output for the illustration, not output captured from a live cluster run.

When no active profile is explicitly set, `getActiveProfiles()` may return an empty array even though the default profile mechanism still exists. Do not conclude the application is broken merely from `activeProfiles=[]`.

### An Explainable Verification Sequence

1. Confirm the library version and loading path: Boot-loaded files or ConfigMap API.
2. Confirm the actual active profile set from the startup being inspected.
3. Confirm the right namespace, ConfigMap, data key, or mount path.
4. Use the table in section 2 to determine which documents should match.
5. Check the effective demo keys.
6. If a value differs from expectations, look for a higher-precedence source and its origin if tooling provides it.
7. Check the business component actually using the setting, such as the HTTP client's timeout.

Reading the ConfigMap directly only proves the resource data exists. It does not prove the application loaded the right source or used the value from the intended document.

If using Actuator to inspect sources, expose only necessary endpoints with proper access controls. Never write Secrets, tokens, or sensitive configuration into logs or reports while investigating precedence.

## 9. Common Mistakes When Writing Multi-Document YAML

| Error or symptom | Cause to inspect | Resolution |
| --- | --- | --- |
| `prod` section is not selected | `prod` not activated, profile typo, or wrong activation key | Check effective profiles and `on-profile` |
| `dev` section also applies outside `dev` | Missing condition after `---` | Add the condition to the right document |
| Both `dev` and `prod` take effect | Both profiles are active | Fix activation intent; do not rely on names for mutual exclusion |
| Last key in file does not win | Another source has higher precedence or loader uses different rules | Inspect `PropertySource`s and loading mechanism |
| Profile looks right yet keys are missing | Wrong data filename, prefix, mount path, or ConfigMap not loaded | Inspect the entire delivery chain |
| YAML fails when adding a new Spring block | Duplicate mapping key inside one document or bad indentation | Merge keys under the same document |
| ConfigMap content gets split into another resource | `---` escaped the string block | Indent `---` properly inside `data` |
| Parser accepts YAML yet activation behaves wrongly | Legacy syntax or different loader than assumed | Match the exact version and loader |
| List loses base elements | List was replaced by override section | Declare the full desired list |
| ConfigMap edited yet running process unchanged | No suitable reload mechanism in place | Use a rollout or supported refresh workflow |

Within a single document, do not declare two separate `spring:` keys expecting the parser to merge them. You may repeat `spring:` across different documents because they are separated by `---`.

Older examples may use `spring.profiles: production` to select documents. With modern Spring Boot Config Data, use `spring.config.activate.on-profile` per the [Config Data Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-Config-Data-Migration-Guide). Do not mix legacy and modern syntax without checking how the loader handles them.

Syntactically valid YAML alone is not enough. Standard `@PropertySource` is not a loader that supports multi-document YAML and profile activation the way Config Data does. Use the application's proper configuration mechanism.

## 10. Keeping Profile Design Clear in Kubernetes Deployments

Place shared settings first, give each variant an explicit condition, and keep override keys intentional. Add a new document only when it represents a configuration condition worth explaining.

Profiles are a configuration-selection mechanism, not a security boundary. Anyone permitted to read the ConfigMap can read the entire string, including production documents not selected in their Pod. Never store passwords or tokens in a YAML section and rely on profiles to hide them.

Likewise, do not treat editing `SPRING_PROFILES_ACTIVE` in a Deployment as an instant profile switch for all running processes. Changing the Pod template must roll out new instances. For profile-conditional beans, determine the profile set when creating the `ApplicationContext` rather than assuming a refresh notification will reorganize the entire application.

Configuration Watcher can support a purpose-built configuration update path; it does not replace defining profiles and precedence rules. DiscoveryClient, LoadBalancer, and health checks also do not decide which YAML document wins.

An explainable configuration value should answer four questions: **where the content was loaded from, which profiles are active, which documents matched, and which source ultimately supplied the effective value**. Once all four can be answered, multi-document YAML becomes a verifiable way to organize configuration for one application across multiple environments.

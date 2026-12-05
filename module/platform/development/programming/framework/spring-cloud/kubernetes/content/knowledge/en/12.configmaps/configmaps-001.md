# ConfigMap Data Structure and Actual Data Types

In the **ConfigMap** chapter of the **Spring Cloud Kubernetes (SPRING_CLOUD_KUBERNETES)** module, the first thing to distinguish is the data type stored by Kubernetes and the data type used by the Java application. A value `"20"` in a ConfigMap can become an `Integer` in the application, but that does not mean Kubernetes has an integer configuration field.

This lesson focuses on the `data` structure, how values are represented, and the path from a ConfigMap to Spring. The section on reading ConfigMaps via API uses **Spring Cloud Kubernetes 3.3.3 with the Fabric8 client** as the illustrative baseline; it does not mix the Config Data mechanism with legacy bootstrap. Features such as DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher only need to be added when an actual deployment has corresponding requirements.

## 1. `data` is a string-to-string map

The core structure can be visualized as follows:

~~~text
ConfigMap
├── metadata
│   ├── name
│   └── namespace
├── data: Map<String, String>
└── binaryData: binary data
~~~

In the Kubernetes API definition, `Data` has type `map[string]string`; every key and every value in this field is a string. This structure is expressed directly in the [Kubernetes ConfigMap definition](https://github.com/kubernetes/api/blob/v0.34.0/core/v1/types.go#L7417).

A complete example of a ConfigMap containing direct properties:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: cm-types-lab
data:
  app.orders.enabled: "true"
  app.orders.max-items: "20"
  app.orders.timeout: "3s"
  app.orders.tenant-code: "00123"
  app.orders.allowed-regions: "vn-south,vn-north"
  app.orders.routing-weights.standard: "80"
  app.orders.routing-weights.express: "20"
  app.orders.message: "Order is being processed"
  app.orders.metadata-json: '{"channel":"web","level":2}'
~~~

At the Kubernetes layer:

| Key in `data` | Value content | Type stored in `data` |
| --- | --- | --- |
| `app.orders.enabled` | `true` | String |
| `app.orders.max-items` | `20` | String |
| `app.orders.timeout` | `3s` | String |
| `app.orders.tenant-code` | `00123` | String |
| `app.orders.allowed-regions` | `vn-south,vn-north` | String |
| `app.orders.metadata-json` | `{"channel":"web","level":2}` | String containing JSON text |

Quotes in the YAML manifest determine how the parser interprets the value; the quotes surrounding `"20"` do not become part of the stored string. In the JSON example, the outer single quotes belong to YAML syntax, while the inner double quotes belong to the JSON content.

`metadata.name` is the name of the ConfigMap object. `app.orders.max-items` is a data key inside that object. These two types of names have different roles and are not interchangeable.

## 2. Why can a syntactically valid YAML manifest still have type errors?

YAML can represent numbers, booleans, mappings, and sequences. However, the `ConfigMap.data` schema only accepts string values. A document can be syntactically valid YAML yet fail to conform to the Kubernetes resource schema.

### 2.1. Direct numbers and booleans must be represented as strings

The following snippet is an **incorrect example**, not to be used as a deployment manifest:

~~~yaml
data:
  app.orders.enabled: true
  app.orders.max-items: 20
~~~

The parser can read `true` as a boolean and `20` as a number. Against the `data` field of a ConfigMap, those are not the string values that this field requires.

Proper representation:

~~~yaml
data:
  app.orders.enabled: "true"
  app.orders.max-items: "20"
~~~

This applies when using manifest generation tools: you must inspect the final manifest that the tool submits to Kubernetes. Providing a number as a template input does not mean the tool will automatically convert the output into a string matching `data`.

### 2.2. Do not place mappings or sequences directly as values of `data`

Incorrect example with a mapping:

~~~yaml
data:
  app.orders:
    max-items: 20
    enabled: true
~~~

Incorrect example with a list:

~~~yaml
data:
  app.orders.allowed-regions:
    - vn-south
    - vn-north
~~~

Neither is a `Map<String, String>`. You can convert them into flat keys with string values or place the entire YAML inside a multiline string, as shown in section 4.

### 2.3. Kubernetes key rules differ from Spring property name rules

Keys in `data` use letters, digits, `-`, `_`, and `.`. For example, `app.orders.max-items` is a valid key name. Characters such as `[`, `]`, or `/` do not belong to this character set; see the [data field description in the ConfigMap API](https://kubernetes.io/docs/reference/kubernetes-api/core/config-map-v1/).

Therefore, do not put the following key directly into `data`:

~~~yaml
data:
  "app.orders.allowed-regions[0]": "vn-south"
~~~

Quotes only keep the key name as a string; they do not make `[0]` characters valid under Kubernetes key rules.

If you need a simple list, you can use a comma-separated string and let Spring Boot bind it to a list. If you need a list of objects or nested structures, use embedded YAML so that indexed keys are generated after the application reads the content.

### 2.4. Identifiers should be kept as strings

A value like `00123` may be a customer code, not a number for arithmetic. Maintain both conditions:

- The manifest or embedded YAML content represents the value as `"00123"`.
- The target Java property has type `String`.

Merely adding quotes in YAML while binding to `Integer` still causes the application to receive a number and lose the meaning of the leading zeros. Choosing the Java type must follow the business semantics.

## 3. Three representation layers on the path to the application

A ConfigMap entering Spring typically passes through the following layers:

~~~mermaid
flowchart LR
    A["YAML Manifest"] --> B["Kubernetes: data holds strings"]
    B --> C["Read direct keys or parse embedded file"]
    C --> D["Spring PropertySource and Environment"]
    D --> E["Binder converts to Java types"]
    E --> F["Validation checks values"]
~~~

Example with `app.orders.max-items`:

| Layer | What exists |
| --- | --- |
| Manifest | YAML value written as `"20"` |
| ConfigMap API | String `20` |
| Direct property added to Spring | Source value is string `20` |
| Querying `Environment` without requesting a type | Result is `String` |
| Binding to `Integer maxItems` | Result is integer `20` |
| Business validation | Determines whether 20 falls within allowed limits |

`Environment.getProperty(key)` returns a string; the overload accepting `Class<T>` can return the value converted to the target type. Two different calls do not prove that Kubernetes stores two different types. See [Spring Framework PropertyResolver](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/env/PropertyResolver.html).

Two concepts should also be separated:

- **Successful type conversion:** the text `20` can be converted to `Integer`.
- **Valid value:** the number 20 satisfies the limits and rules of the application.

The text `abc` cannot be converted to an integer. The text `-1` can be converted, yet it is still invalid if the application requires a positive number.

## 4. A string in `data` can contain an entire YAML file

Instead of many flat keys, you can store a configuration file inside a string value:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: cm-types-lab
data:
  order-service.yaml: |-
    app:
      orders:
        enabled: true
        max-items: 20
        timeout: 3s
        tenant-code: "00123"
        allowed-regions:
          - vn-south
          - vn-north
        routing-weights:
          standard: 80
          express: 20
        message: "Order is being processed"
        metadata-json: '{"channel":"web","level":2}'
~~~

This is **an alternative** to the ConfigMap in section 1. There is no need to create two ConfigMaps with the same name to run simultaneously.

### 4.1. YAML is interpreted twice for two different purposes

First, the Kubernetes tooling reads the outer manifest. Thanks to `|-`, the value of `data["order-service.yaml"]` is a multiline string. Kubernetes does not turn the `app`, `orders`, or `allowed-regions` parts inside the string into structure of the ConfigMap resource.

Next, Spring Cloud Kubernetes recognizes the content as a YAML file and parses that string. At that point, the numbers, booleans, lists, and mappings inside participate in creating properties for Spring.

Therefore:

~~~yaml
data:
  enabled: true
~~~

and:

~~~yaml
data:
  order-service.yaml: |-
    enabled: true
~~~

are not equivalent in terms of the type of the direct value in `data`. The first snippet has a boolean value at the outer layer; the second snippet has a string value containing YAML text.

### 4.2. Nested structures are flattened into property paths

After the content is parsed, the property paths received by the application can be visualized as:

~~~text
app.orders.enabled
app.orders.max-items
app.orders.timeout
app.orders.tenant-code
app.orders.allowed-regions[0]
app.orders.allowed-regions[1]
app.orders.routing-weights.standard
app.orders.routing-weights.express
app.orders.message
app.orders.metadata-json
~~~

The square brackets here are part of the property paths generated inside Spring. They are not keys submitted directly in `ConfigMap.data`, so they do not violate the key rules in section 2.

In Spring Cloud Kubernetes 3.3.3, the YAML parser can preserve scalar values such as numbers or booleans in the property map and flatten lists into indexed paths. Do not infer that every internal value of a `PropertySource` is always a `String` simply because data entering the Kubernetes API is a string. This handling can be seen in [ProfileActivationAwareYamlPropertiesFactoryBean in v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ProfileActivationAwareYamlPropertiesFactoryBean.java).

For business code, rely on the target type contract of `@ConfigurationProperties` rather than depending on internal Java classes of the YAML parser.

### 4.3. Choosing the right multiline string syntax

For an embedded YAML file:

- `|` preserves line breaks; typically keeps a single trailing newline.
- `|-` preserves line breaks and strips the trailing newline.
- `>` is the folded style, which can turn line breaks into spaces according to YAML rules.

Configuration content with indentation and multiline structure should use the literal style `|` or `|-`. Do not switch to `>` just to make the manifest shorter. Literal, folded, and chomping rules are described in the [YAML 1.2.2 specification](https://yaml.org/spec/1.2.2/#chapter-8-block-style-productions).

The indentation of the file content must be deeper than the `order-service.yaml` key. An inner YAML file with an indentation error may still be accepted by Kubernetes, because to Kubernetes it is just a string; the error will surface during parsing inside the application.

## 5. An embedded properties file is also a string

A minimal example using the properties format:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: cm-types-lab
data:
  order-service.properties: |-
    app.orders.enabled=true
    app.orders.max-items=20
    app.orders.timeout=3s
    app.orders.tenant-code=00123
    app.orders.allowed-regions=vn-south,vn-north
~~~

This sample only illustrates the format and does not yet include all properties of the full application in section 7.

The properties format uses its own rules. For example:

~~~properties
app.orders.max-items=20
~~~

differs from:

~~~properties
app.orders.max-items="20"
~~~

On the second line, the double quotes belong to the property value; they are not automatically stripped like quotes surrounding a YAML scalar. Do not copy the manifest's quoting style verbatim into properties content and expect type conversion to remain the same.

The properties processing path in Spring Cloud Kubernetes goes through `java.util.Properties`, while the YAML path uses a separate parser; see [PropertySourceUtils in v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/PropertySourceUtils.java). For non-ASCII characters or localized text, check the encoding of both reading paths; do not assume all properties and YAML loaders share the same rules.

A string containing JSON does not automatically become a Java object just because it has `{` and `}` characters. For example, `app.orders.metadata-json` can still bind to `String`. To turn it into a JSON model, the application must choose and execute an appropriate parsing step.

## 6. Embedded file recognition and the difference between object names and key names

Suppose the application has:

~~~yaml
spring:
  application:
    name: order-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: order-settings
        namespace: cm-types-lab
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false
~~~

Three names to distinguish:

| Component | Value in example | Purpose |
| --- | --- | --- |
| `spring.application.name` | `order-service` | Application name; participates in rules for selecting embedded file names |
| `spring.cloud.kubernetes.config.name` | `order-settings` | Name of the ConfigMap object to look up |
| Key in `data` | `order-service.yaml` | Data entry name containing file content |

If mounted as a volume, the key `order-service.yaml` can also become a filename. If read via the API by Spring Cloud Kubernetes, there is no need to create a physical file in the container for the parser to read that content.

### 6.1. When a ConfigMap has only a single file key

In Spring Cloud Kubernetes 3.3.3, when `data` contains exactly one entry and the key name ends with `.yaml`, `.yml`, or `.properties`, that entry is processed as the corresponding file type, even if its name differs from the application name.

Example:

~~~yaml
data:
  custom-settings.yaml: |-
    app:
      orders:
        max-items: 20
~~~

### 6.2. Adding a key can change recognition behavior

If changed to:

~~~yaml
data:
  custom-settings.yaml: |-
    app:
      orders:
        max-items: 20
  owner: "training"
~~~

then `data` no longer has only a single entry. With `spring.application.name=order-service`, you can no longer rely on the "single file with any name" exception to guarantee that `custom-settings.yaml` will be read. You need to follow the naming convention, such as `order-service.yaml` in this example.

The entry count condition and name filtering logic are implemented in [SourceDataEntriesProcessor in v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SourceDataEntriesProcessor.java). This is loader behavior, not a naming rule enforced by Kubernetes.

### 6.3. Avoid declaring the same property in multiple places within one ConfigMap

Minimal example:

~~~yaml
data:
  order-service.yaml: |-
    app:
      orders:
        max-items: 20
  app.orders.max-items: "25"
~~~

According to the processing order documented for Spring Cloud Kubernetes 3.3, direct properties take precedence over duplicate values in embedded files; this example yields an effective value of 25. Do not use the line order visible in the manifest to infer overrides. See [ConfigMap PropertySource processing rules](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

When learning data structures, choose one representation for the same group of properties. This approach makes determining the source of a value simpler.

## 7. From text data to a typed Java model

With both complete approaches in section 1 and section 4, the application can share a single configuration contract.

### 7.1. Dependencies and sample prerequisites

Use Java 17 or higher, Spring Boot 3.x, and a Spring Cloud BOM compatible with Spring Cloud Kubernetes 3.3.3. Main dependencies in the example:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

This is a dependency snippet to integrate into a project whose versions are already managed by a BOM, not a complete build file. When running in a cluster, the Pod needs a ServiceAccount with permission to read ConfigMaps in the `cm-types-lab` namespace. With the Fabric8 3.3.3 reading path, pay attention to `list` permission rather than only `get` by name.

If you choose to read mounted files via Spring Boot instead of the API, the dependency and permission requirements of the application will differ. There is no need to enable Secret reading, discovery, or change watching just to learn how to bind these values.

### 7.2. Configuration model

~~~java
package example.orders;

import java.time.Duration;
import java.util.List;
import java.util.Map;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.orders")
public record OrderSettings(
        @NotNull Boolean enabled,
        @NotNull @Min(1) @Max(100) Integer maxItems,
        @NotNull Duration timeout,
        @NotBlank String tenantCode,
        @NotEmpty List<@NotBlank String> allowedRegions,
        @NotEmpty Map<String, @Min(0) Integer> routingWeights,
        @NotBlank String message,
        @NotBlank String metadataJson) {

    @AssertTrue(message = "app.orders.timeout must be positive")
    public boolean isTimeoutPositive() {
        return timeout == null
                || (!timeout.isNegative() && !timeout.isZero());
    }
}
~~~

Notable choices:

- `Boolean` and `Integer` paired with `@NotNull` help detect missing values; this avoids letting primitive defaults mask absence.
- `String tenantCode` preserves the semantics of the code `00123`.
- `Duration timeout` represents a duration; the `3s` representation explicitly states the unit.
- `List<String>` is for allowed regions, and `Map<String, Integer>` is for named weights.
- `metadataJson` has type `String`; `@NotBlank` only checks non-emptiness and does not prove the string is valid JSON.
- `@AssertTrue` validates a positive duration. `@NotNull` is responsible for detecting a missing duration.

Spring Boot performs conversion when binding `@ConfigurationProperties`, including duration formats with units; see [Properties Conversion and Converting Durations](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.conversion).

### 7.3. Registering configuration and observing returned types

~~~java
package example.orders;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }

    @Bean
    ApplicationRunner showConfigTypes(
            Environment environment,
            OrderSettings settings) {

        return args -> {
            String text = environment.getRequiredProperty(
                    "app.orders.max-items");
            Integer number = environment.getRequiredProperty(
                    "app.orders.max-items", Integer.class);

            System.out.printf(
                    "text=%s (%s), number=%d (%s)%n",
                    text, text.getClass().getSimpleName(),
                    number, number.getClass().getSimpleName());

            System.out.printf(
                    "tenant=%s, timeout=%s, regions=%s%n",
                    settings.tenantCode(),
                    settings.timeout(),
                    settings.allowedRegions());

            System.out.printf(
                    "metadataJsonType=%s%n",
                    settings.metadataJson().getClass().getSimpleName());
        };
    }
}
~~~

With the full data from this lesson and no higher-priority source overriding it, the expected observed output is:

~~~text
text=20 (String), number=20 (Integer)
tenant=00123, timeout=PT3S, regions=[vn-south, vn-north]
metadataJsonType=String
~~~

This is the expected output for learners to verify against, not a claim that Kubernetes stores `Duration` or `Integer`. The conversion happens in Spring and the Java property types.

### 7.4. Target type comparison table

| Input representation | Target Java type | Expected result |
| --- | --- | --- |
| String `true` | `Boolean` | `true` |
| String `20` | `Integer` | `20` |
| String `3s` | `Duration` via Boot Binder | 3-second duration |
| String `00123` | `String` | Preserves `00123` |
| Comma-separated string | `List<String>` via Boot Binder | Two elements in the example |
| Embedded YAML with sequence | `List<String>` | List from indexed paths |
| Keys `routing-weights.standard` and `routing-weights.express` | `Map<String, Integer>` | Map with two keys and two numbers |
| String containing JSON | `String` | Remains JSON text |
| String `abc` | `Integer` | Type conversion error |
| String `-1` | `Integer` with `@Min(1)` | Conversion succeeds, validation fails |

For a complex structure, prefer embedded YAML over a JSON string that requires an extra decoding step, provided the application's property model can express that structure.

## 8. `binaryData` is not a way to declare numbers or booleans

`binaryData` is intended for binary bytes, such as non-UTF-8 content. In JSON/YAML manifests, binary values are represented in Base64. Keys in `data` and `binaryData` must not overlap.

Example with both fields:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: auxiliary-config
  namespace: cm-types-lab
data:
  description: "Sample data"
binaryData:
  sample.bin: "AAECAw=="
~~~

Do not move `app.orders.max-items` to `binaryData` just because Java wants an `Integer`. Item count is still text configuration; Spring converts the type after reading.

ConfigMap is for non-sensitive data and has a 1 MiB data size limit. Do not use Base64 as a way to protect passwords or tokens. Rules regarding text data, binary data, size limits, and intended scope are in the [ConfigMaps documentation](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 9. Same `data`, different consumption methods

### 9.1. Reading directly via API

Spring Cloud Kubernetes reads the ConfigMap and exposes properties to Spring. The configuration in section 6 illustrates this path. If an embedded file key is used, the loader parses the content according to the corresponding recognition rules.

A `Forbidden` error here relates to API permissions. Changing `"20"` to `20` in the manifest will not fix access permissions and may introduce a schema error as well.

### 9.2. Injecting a key as an environment variable

A specific key can be mapped to a container environment variable:

~~~yaml
env:
  - name: APP_ORDERS_MAXITEMS
    valueFrom:
      configMapKeyRef:
        name: order-settings
        key: app.orders.max-items
~~~

This is a container configuration snippet. Kubernetes selects the value of the key; the environment variable name is declared separately. Spring Boot has relaxed binding rules to map environment variable names to application properties.

A dotted ConfigMap key does not automatically turn into the uppercase environment variable name the application expects. Nor should you pass an entire embedded YAML string as a single environment variable and expect it to automatically split into all child properties.

### 9.3. Mounting as a file

If a ConfigMap is mounted as a volume, each key is mapped to a file according to the volume configuration. For example, the key `order-service.yaml` may appear at `/etc/order-config/order-service.yaml`. The file content remains the stored YAML string.

Spring Boot can read that file with:

~~~yaml
spring:
  config:
    import: "file:/etc/order-config/order-service.yaml"
~~~

Having the file inside the container does not mean Spring automatically loads the right path. Conversely, reading via the API does not require a corresponding mounted file.

If the key is `app.orders.max-items`, a typical mount creates a file bearing that exact key name; dots in the name do not create an `app/orders/max-items` directory tree. Consumption via environment variables and volumes is illustrated in [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/).

## 10. Inspecting the right data layer during practice

The commands below are guidelines for a learner's lab environment. They are only meaningful after the namespace, manifest, and sample application have been prepared.

### 10.1. Validating the outer manifest

With the manifest saved as `order-settings.yaml` in the practice environment:

~~~shell
kubectl apply --dry-run=server -f order-settings.yaml
~~~

The `cm-types-lab` namespace must exist and the user running the command must have appropriate permissions. Server-side dry-run helps detect resource schema or admission errors, but it does not check Java types or business rules inside the application.

In particular, invalid YAML inside `data["order-service.yaml"]` can still pass this step because it is a valid string according to the ConfigMap schema.

### 10.2. Observing API data as JSON

After the ConfigMap has been created:

~~~shell
kubectl get configmap order-settings --namespace=cm-types-lab -o json
~~~

With the direct-properties approach, the `data` section must display JSON string values. For example:

~~~json
{
  "app.orders.enabled": "true",
  "app.orders.max-items": "20",
  "app.orders.tenant-code": "00123"
}
~~~

This is a data excerpt, not the full API response.

In PowerShell, you can observe the value type after parsing JSON:

~~~powershell
$configMap = kubectl get configmap order-settings --namespace=cm-types-lab -o json | ConvertFrom-Json
$configMap.data.'app.orders.max-items'.GetType().FullName
~~~

The expected result for the direct-properties approach is `System.String`.

With the embedded YAML approach, replace the inspection line with:

~~~powershell
$configMap.data.'order-service.yaml'.GetType().FullName
~~~

The result is still `System.String`. The API does not contain `app.orders.allowed-regions[0]` entries at the `data` layer; those paths are only created during content parsing inside the application.

### 10.3. Matching errors to the right processing layer

| Symptom | Layer to check first | Resolution |
| --- | --- | --- |
| Manifest rejected for non-string value | Outer YAML and ConfigMap schema | Represent direct numbers/booleans as strings |
| Key containing `[0]` rejected | `data` key naming rules | Use embedded YAML or a Binder-compatible string |
| ConfigMap created, but app fails YAML parsing | Embedded file content | Check indentation, syntax, and the exact file being read |
| Missing expected properties after adding `owner` key | Embedded file recognition | Check single-key exception and application-based naming |
| `Integer` binding fails on `abc` | Spring type conversion | Fix the value, not the Kubernetes schema |
| Value `-1` rejected | Application validation | Fix the value according to business constraints |
| Code `00123` loses leading zeros | Representation and target type | Keep as string across both YAML and Java |
| API returns `Forbidden` | ServiceAccount and RBAC | Check Pod's ConfigMap read permissions |
| Value in app differs from ConfigMap just inspected | Read scope and config precedence | Check namespace, source name, profile, and overriding sources |
| ConfigMap changed, but bean retains old value | Application update mechanism | Determine appropriate restart/rollout or refresh strategy |

Kubernetes saving a change does not prove that the Java bean has received the update. Configuration Watcher and refresh are separate decisions; you do not need to add them to verify the structure and initial binding in this lesson.

When verifying results, observe both the effective value and the target type used by the application. A `Running` Pod status is not enough to prove that the ConfigMap has the right name, right content, and was bound to the right type.

## 11. Choosing a representation for configuration groups

| Need | Suitable representation | Point to keep clear |
| --- | --- | --- |
| A few independent numbers, flags, and strings | Flat keys in `data` | Every direct value is a string |
| Simple list of strings | Comma-separated string or embedded YAML | Know the application's list conversion rules |
| List of objects and nested structures | One embedded YAML file | Structure lives inside the string, not directly under `data` |
| Application already uses properties | Embedded properties file | Follow the loader's quoting, escaping, and encoding rules |
| Content must be read verbatim | A string value or mounted file | Do not assume the loader will parse internal structure |
| Non-UTF-8 bytes | `binaryData` or suitable storage mechanism | Do not use for representing ordinary scalars |
| Passwords or tokens | Secret or appropriate secret management system | Do not store in a ConfigMap just because it is Base64-encoded |

Before deploying a configuration, you should be able to determine:

- The type of each value directly under `data`.
- Which keys are direct properties and which keys are file content requiring parsing.
- The object name and namespace the application looks up.
- The desired Java type, measurement unit, and rules for missing or empty values.
- Places that can override the same property.
- How to detect type conversion errors, out-of-range data, and unloaded configurations.

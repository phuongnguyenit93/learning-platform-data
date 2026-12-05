# Placeholders and Default Values

In the **Profiles and Precedence** chapter of the **SPRING_CLOUD_KUBERNETES** module, placeholders allow Spring configuration to reference values coming from environment variables, ConfigMaps, Secrets, or other properties.

Default values are helpful when an application can genuinely operate with a fallback choice. Yet they can also mask deployment errors: a misspelled variable name, missing configuration source, or missing credential while the application still starts up using an inappropriate value.

This lesson shows how to read placeholder expressions accurately, pinpoint where fallbacks apply, and verify behavior when configuration is missing, empty, or wrongly typed. Examples use Java 17 or later and Spring Boot 3.x; when integrating into a Spring Cloud Kubernetes application, continue using your project's compatible Boot/Cloud version matrix.

## 1. Spring Placeholder Syntax

Basic forms:

```text
${property-name}
${property-name:default-value}
```

Example in `application.yaml`:

```yaml
partner:
  host: "${PARTNER_HOST:partner-gateway}"
  port: "${PARTNER_PORT:8080}"
  base-url: "http://${partner.host}:${partner.port}"
```

If `PARTNER_HOST` and `PARTNER_PORT` are absent from loaded configuration sources, the URL is derived from the fallback values. A placeholder can sit inside a larger string and can reference another property. [Property Placeholders in Spring Boot](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.property-placeholders).

| Expression | When the key has no value to resolve |
| --- | --- |
| `${demo.label}` | No fallback declared |
| `${demo.label:guest}` | Uses the string `guest` |
| `${demo.label:}` | Uses the empty string |
| `${demo.limit:20}` | Uses the text `20`, which the consumer may then type-convert |
| `${partner.url:http://partner-gateway:8080}` | Uses the entire URL as the fallback |
| `${PRIMARY_LABEL:${SECONDARY_LABEL:guest}}` | Tries primary source, then secondary source, finally `guest` |

The `:` after the key name separates the fallback part. Additional `:` characters inside the URL in the example remain part of the default value.

Quote YAML strings containing placeholders, especially when they include URLs, braces, or content easily misinterpreted by YAML.

### Use Canonical Property Names When Referencing

For application properties, prefer lowercase kebab-case names such as `${demo.retry-count:3}`. Spring Boot recommends this form to support property-name matching.

Do not guess environment variable names merely by inserting underscores. By Boot's canonical rules, `demo.retry-count` maps to `DEMO_RETRYCOUNT`: dots become underscores, hyphens are removed.

An explicit alias like `${REQUEST_LIMIT:20}` means the application intentionally looks up the key `REQUEST_LIMIT`; that name is part of the example's configuration contract, not auto-generated from `demo.limit`.

## 2. Placeholders Resolve After Selecting the Winning Source

Suppose configuration contains:

```yaml
demo:
  limit: "${REQUEST_LIMIT:20}"
```

To understand `demo.limit`, separate two steps:

1. Determine the effective value for key `demo.limit` across configuration sources and precedence.
2. If the selected value contains placeholders, resolve the references inside it.

Examples of independent cases:

| Input sources | `demo.limit` received by consumer |
| --- | --- |
| Above YAML, no `REQUEST_LIMIT` | `20` |
| Above YAML plus `REQUEST_LIMIT=35` | `35` |
| Above YAML, `REQUEST_LIMIT=35`, plus env `DEMO_LIMIT=50` | `50` per standard Boot source precedence |
| Command-line `--demo.limit=70` and no higher special source | `70` |

In the `DEMO_LIMIT=50` case, the environment variable source directly supplies the logical key `demo.limit`; the application does not need to evaluate the YAML expression that would resolve to `35`.

A placeholder fallback is neither a new property source nor does it carry higher precedence than other sources. It is simply a fallback branch at the point where that expression is resolved.

### Fallbacks Do Not Search for the "Next Valid Value"

If a higher-precedence source supplies an empty string or a wrongly typed string, Spring does not automatically skip it to find a nicer value in a lower source.

Similarly, if reading a ConfigMap fails due to RBAC or a required import directory is missing, the application can fail before reaching placeholder resolution. Writing `:20` cannot fix access errors or broken source setup.

## 3. Missing, Empty, and Wrongly Typed Values Behave Differently

Consider:

```yaml
demo:
  banner: "${DISPLAY_LABEL:guest}"
  limit: "${REQUEST_LIMIT:20}"
```

| Input | Resolution or consumption outcome |
| --- | --- |
| `DISPLAY_LABEL` absent | `banner` uses `guest` |
| `DISPLAY_LABEL=""` | `banner` is the empty string |
| `DISPLAY_LABEL="   "` | `banner` contains whitespace |
| `REQUEST_LIMIT` absent | Fallback value is `20` |
| `REQUEST_LIMIT=abc` and consumer expects `int` | Type conversion fails |
| `REQUEST_LIMIT=0` and consumer requires positive number | Type conversion succeeds; business validation must reject |

Default placeholder behavior does not mean "use the fallback if the string is blank or invalid". You must add explicit validation or normalization if your configuration contract requires treating blank strings as absent values.

Do not copy Bash shell syntax `${NAME:-guest}` expecting identical behavior in Spring. With standard Spring placeholder syntax, everything after `:` is the fallback; the `-` can become a literal character of the fallback value.

### Nested Placeholders

```yaml
demo:
  owner: "${PRIMARY_OWNER:${TEAM_OWNER:unassigned}}"
```

This forms an explicit priority chain: `PRIMARY_OWNER`, then `TEAM_OWNER`, then `unassigned`. If `PRIMARY_OWNER` is set to an empty string, it can still block falling through to `TEAM_OWNER`.

Keep reference chains short and traceable. Avoid self-references or cycles:

```yaml
demo:
  first: "${demo.second}"
  second: "${demo.first}"
```

There is no termination point for resolving the two properties above. Adding a fallback in one spot does not guarantee all reference cycles have been eliminated.

## 4. Kubernetes Stores Data; Spring Resolves Placeholders

A ConfigMap can contain literally:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: placeholder-example
data:
  application.yaml: |-
    demo:
      banner: "${DISPLAY_LABEL:from-config-default}"
```

Kubernetes stores the string and can mount that string as a file. Replacing `${DISPLAY_LABEL:...}` with a value is Spring's job when the document is loaded and the property is consumed.

Merely having a key named `application.yaml` inside a ConfigMap is not enough for Spring to read it. A delivery and loading path is needed:

| Deployment approach | What is required before placeholders can be used |
| --- | --- |
| Mount ConfigMap as a file | Mount at the right path and configure Spring Boot to search or import it |
| ConfigMap via Spring Cloud Kubernetes API | Appropriate starter, import config, source selection, and RBAC |
| Secret as a config volume | Mount, file read permissions, and a loader such as `configtree` or file import |
| Value via env | The container must receive the matching environment variable |

Spring Cloud Kubernetes uses `spring.config.import: "kubernetes:"` for Config Data; this is a source-loading step, not another placeholder syntax. [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

### Distinguishing Expression Layers

| Syntax | Typical processor |
| --- | --- |
| `${demo.label:guest}` | Spring placeholder during configuration resolution |
| `#{...}` in `@Value` | Spring Expression Language |
| `$(VAR_NAME)` in supported Kubernetes fields | Kubernetes variable expansion per its rules |
| `${NAME:-guest}` in a Bash script | The shell executing that script |

Do not treat every dollar-sign expression in a manifest as a Spring or shell expression. For instance, plain `kubectl apply` does not substitute every `${...}` inside ConfigMap content with variables from your terminal. An external templating tool or script may pre-process manifests, but that is a separate step.

Kubernetes also has its own env reference mechanism, with syntax and support scope distinct from Spring. [Define Environment Variables for a Container](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/).

## 5. Lab: Observing Fallbacks, Empty Strings, and Type-Conversion Errors

This lab uses a minimal Spring Boot web application and a mounted ConfigMap. No Kubernetes API calls from Java are required. You need a lab cluster, permissions to create a Namespace/ConfigMap/Deployment, and a real image containing the app.

The filenames below are files you create while practicing. The image should not pre-bake the test variables `DISPLAY_LABEL`, `REQUEST_LIMIT`, or `DEMO_BANNER`.

### 5.1. Inspection Application

Web dependency, with version managed by the Spring Boot parent/BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
```

File `src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: placeholder-demo
```

File `PlaceholderDemoApplication.java`:

```java
package com.example.placeholder;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class PlaceholderDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(PlaceholderDemoApplication.class, args);
    }
}
```

File `PlaceholderViewController.java` in the same package:

```java
package com.example.placeholder;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PlaceholderViewController {

    private final String banner;
    private final int limit;
    private final String clientTag;
    private final Environment environment;

    public PlaceholderViewController(
            @Value("${demo.banner:consumer-default}") String banner,
            @Value("${demo.limit:20}") int limit,
            @Value("${demo.client-tag:from-injection}") String clientTag,
            Environment environment) {
        if (limit < 1) {
            throw new IllegalArgumentException("demo.limit must be positive");
        }
        this.banner = banner;
        this.limit = limit;
        this.clientTag = clientTag;
        this.environment = environment;
    }

    @GetMapping("/lab/placeholders")
    public Map<String, Object> view() {
        return Map.of(
                "banner", banner,
                "limit", limit,
                "clientTag", clientTag,
                "clientTagInEnvironment",
                environment.getProperty("demo.client-tag", "<absent>")
        );
    }
}
```

The constructor receives the resolved string and converted `int`. The positivity check is enforced explicitly rather than being implied by having fallback `20`.

All properties returned by the endpoint are non-sensitive lab data. Do not expand the endpoint to return tokens or the entire environment.

### 5.2. Namespace, ConfigMap, and Deployment

File `namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: placeholder-lab
```

File `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: placeholder-demo-files
  namespace: placeholder-lab
data:
  application.yaml: |-
    demo:
      banner: "${DISPLAY_LABEL:from-config-default}"
      limit: "${REQUEST_LIMIT:20}"
```

File `deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: placeholder-demo
  namespace: placeholder-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: placeholder-demo
  template:
    metadata:
      labels:
        app: placeholder-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/training/placeholder-demo:1.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "file:/etc/placeholder-demo/"
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: configuration
              mountPath: /etc/placeholder-demo
              readOnly: true
      volumes:
        - name: configuration
          configMap:
            name: placeholder-demo-files
```

Replace the placeholder image with your real image, runnable as UID 10001 and pullable by the cluster. The additional location ends with `/` so Spring Boot searches for configuration files inside it.

This lab reads a volume, so no ServiceAccount token is mounted for Java. If adding Spring Cloud Kubernetes features that call the API, such as DiscoveryClient or API-based ConfigMap loading, design authentication and RBAC separately for that variant.

### 5.3. Observing Default Values

Once your real image is ready, run in the lab environment:

```shell
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f deployment.yaml
kubectl -n placeholder-lab rollout status deployment/placeholder-demo --timeout=180s
kubectl -n placeholder-lab get pods -l app=placeholder-demo
```

Wait until the application finishes starting its HTTP server. Open a separate terminal for `port-forward`:

```shell
kubectl -n placeholder-lab port-forward deployment/placeholder-demo 8080:8080
```

From another terminal:

```shell
curl http://localhost:8080/lab/placeholders
```

With the exact lab configuration sources and no other overrides, the expected output is:

```json
{
  "banner": "from-config-default",
  "limit": 20,
  "clientTag": "from-injection",
  "clientTagInEnvironment": "<absent>"
}
```

Two distinct fallback layers are visible here:

- `demo.banner` already exists in YAML. The expression inside uses the fallback `from-config-default` because `DISPLAY_LABEL` is missing. The annotation fallback `consumer-default` is not used.
- `demo.client-tag` does not exist in any source. The annotation supplies `from-injection` to the constructor parameter, yet does not register a new key into `Environment`.

### 5.4. Supplying a Real Value and an Empty Value

Add an environment variable:

```shell
kubectl -n placeholder-lab set env deployment/placeholder-demo DISPLAY_LABEL=cluster-label
kubectl -n placeholder-lab rollout status deployment/placeholder-demo --timeout=180s
```

Reconnect `port-forward` to the new Pod and call the endpoint; `banner` is expected to be `cluster-label`.

Next, set the variable to an empty string:

```shell
kubectl -n placeholder-lab set env deployment/placeholder-demo DISPLAY_LABEL=
kubectl -n placeholder-lab rollout status deployment/placeholder-demo --timeout=180s
```

After reconnecting to the new Pod, `banner` is expected to be `""`, not `from-config-default` or `consumer-default`. The lab controller accepts an empty banner specifically to demonstrate this behavior.

Remove the test variable to return to the missing-key state:

```shell
kubectl -n placeholder-lab set env deployment/placeholder-demo DISPLAY_LABEL-
kubectl -n placeholder-lab rollout status deployment/placeholder-demo --timeout=180s
```

### 5.5. Present Value with Invalid Type

Try:

```shell
kubectl -n placeholder-lab set env deployment/placeholder-demo REQUEST_LIMIT=abc
kubectl -n placeholder-lab get pods -l app=placeholder-demo
```

The new Pod is expected to fail bean initialization because `abc` cannot be converted to `int`. It does not fall back to `20`.

Inspect the new Pod's logs, replacing `POD_NEW` with the exact Pod name:

```shell
kubectl -n placeholder-lab logs POD_NEW -c app
```

During a failed rollout, the old Pod may still be serving traffic. Do not use a response from the old Pod to conclude that `abc` was accepted.

Recover by removing the variable:

```shell
kubectl -n placeholder-lab set env deployment/placeholder-demo REQUEST_LIMIT-
kubectl -n placeholder-lab rollout status deployment/placeholder-demo --timeout=180s
```

If you test the value `0`, numeric conversion succeeds yet the constructor rejects it because `demo.limit` must be positive. Those two failures happen at two different stages.

## 6. Defaults in Annotations, in `Environment`, and During Binding

A system should clearly establish who owns default values instead of repeating a magic number in multiple places.

| Declaration style | Scope of the default |
| --- | --- |
| YAML `demo.limit: 20` | Property value inside a configuration source |
| YAML `demo.limit: "${REQUEST_LIMIT:20}"` | Fallback inside the expression producing `demo.limit` |
| `@Value("${demo.limit:20}")` | Fallback at this injection point |
| `environment.getProperty("demo.limit", Integer.class, 20)` | Fallback for this single API call |
| `@DefaultValue("20")` on constructor binding | Fallback for the bound property on the configuration object |

### `Environment` Does Not Inherit Defaults from Elsewhere

Example:

```java
int limit = environment.getProperty("demo.limit", Integer.class, 20);
String token = environment.getRequiredProperty("partner.api-token");
```

The first call returns a default when no key can be resolved; the second requires the property to exist and throws if not found. Neither replaces range validation or non-blank string checks. [PropertyResolver API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/env/PropertyResolver.html).

If two consumers write `@Value("${demo.limit:20}")` and `@Value("${demo.limit:30}")`, when the key is absent they can receive two different values. That is one reason to consolidate a feature's configuration contract in a single place.

### `@DefaultValue` for `@ConfigurationProperties`

With Spring Boot, an example of constructor binding is:

```java
package com.example.placeholder;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

@ConfigurationProperties(prefix = "worker")
public record WorkerProperties(
        @DefaultValue("20") int batchSize
) {
}
```

Register this type with `@EnableConfigurationProperties(WorkerProperties.class)` on a configuration class or via configuration property scanning. When `worker.batch-size` is absent, the bound object has `batchSize = 20`.

Key points to remember:

- `@DefaultValue` is used only when the property is not found; an existing yet empty property is not automatically treated as missing.
- The annotation value must be a constant; it does not resolve placeholder expressions such as `${OTHER_SIZE:20}`.
- Defaults on the configuration object are not automatically written back into `Environment`.

The first two constraints are documented in [DefaultValue API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/bind/DefaultValue.html). Therefore, another consumer using `${worker.batch-size}` still needs its own source or fallback; do not expect the record's default to become global configuration.

## 7. Choosing Fallbacks According to the Operational Contract

| Configuration category | Typically appropriate decision |
| --- | --- |
| Display labels with no business impact | Can have an explicit default value |
| Batch sizes or timeouts | Can have a default if validated and suited to expected load |
| System addresses used only on developer machines | Place fallback inside appropriate `dev` configuration |
| Mandatory credentials | Missing or blank must be caught; never use a dummy token to continue |
| Tenant identifiers or data-processing targets | Require explicit declaration if a default could pick the wrong target |

Defaults should not be a way to make every configuration mistake vanish. If a mandatory dependency is unconfigured, starting successfully against the wrong target can be harder to detect than a clean startup failure.

### Required Properties and Blank-String Validation

An example bean for a real application:

```java
package com.example.placeholder;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

@Component
public class PartnerAccess {

    private final String apiToken;

    public PartnerAccess(@Value("${partner.api-token}") String apiToken) {
        if (!StringUtils.hasText(apiToken)) {
            throw new IllegalArgumentException(
                    "partner.api-token must not be blank"
            );
        }
        this.apiToken = apiToken;
    }
}
```

This is a separate supplementary example, not a bean to add to section 5's lab when no credentials are provisioned there. In a default Spring Boot app, when this bean is instantiated, an unresolvable required placeholder fails; if the value is an empty string or whitespace-only, the constructor check rejects it.

Spring Boot configures the default placeholder resolver for `@Value`. If an application customizes resolution or uses plain Spring, verify the specific setup. [Using @Value](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/value-annotations.html).

A placeholder sitting in YAML that is not yet consumed by any component is not guaranteed to have been checked as required. Contracts must be enforced at bind time, bean creation, or validation when required.

For larger property sets, prefer `@ConfigurationProperties` with validation to check types and structured constraints. Distinguish missing-value errors from empty-string errors, format errors, and business-rule errors.

### Profile-Specific Defaults

Example in `dev` configuration:

```yaml
partner:
  base-url: "${PARTNER_BASE_URL:http://localhost:9090}"
```

In `prod` configuration, you can require explicit provision:

```yaml
partner:
  base-url: "${PARTNER_BASE_URL}"
```

Activate the right profile and ensure required properties are verified by consumers. Profiles select documents; placeholders resolve references inside the selected values. Fallbacks do not activate profiles and do not switch Kubernetes namespaces.

Never place a developer-machine fallback inside a shared document if a production application might accidentally fall back to it.

## 8. Placeholders Do Not Replace Configuration Update Mechanisms

The value injected into a `final` field of the lab controller is the value at bean-creation time. Editing the ConfigMap or referenced source afterward does not rewrite that field automatically.

When deploying with Spring Cloud Kubernetes, evaluate separately how data sources update, whether refresh is enabled, and whether beans/clients can swap settings inside a running process. Configuration Watcher, if used, still requires proper configuration and permissions; placeholder syntax does not create change-watching behavior by itself.

For container environment variables, editing the source ConfigMap/Secret also does not update the environment of a running process. For volumes, files can update, yet beans already holding values have their own lifecycle. [ConfigMaps and Update Behavior](https://kubernetes.io/docs/concepts/configuration/configmap/).

Therefore, inspect both the source value and the value the consumer is actually using, especially when a default was used at startup.

## 9. Diagnosing Along the Resolution Chain

When a fallback appears unexpectedly, trace the expression backward:

1. Identify the key the consumer requests, such as `demo.limit`.
2. Find the effective source for that key; a higher-precedence source may bypass the YAML expression altogether.
3. Check whether the selected value references another key, such as `REQUEST_LIMIT`.
4. Verify whether the referenced key was injected into the container and exists in a source Spring reads.
5. Distinguish absent keys from present-but-empty keys.
6. Inspect type conversion, validation, and bean lifecycle.

| Symptom | Cause to evaluate |
| --- | --- |
| Always receives `20` even after setting the variable | Wrong variable name, wrong container, key not loaded, or observing an old Pod |
| Receives empty string instead of fallback | Key exists with an empty value |
| Receives a leading hyphen before the fallback | Accidentally used shell syntax `:-` |
| App fails upon receiving `abc` | Fallbacks do not handle type-conversion failures |
| Consumer gets a default yet `Environment` reports missing | Default lives at injection/binding site, not a global source |
| ConfigMap exists yet placeholder still unresolved | Not mounted/imported, wrong namespace/source name, or missing API permissions |
| Circular reference error | Placeholder chain has no termination |
| Pod starts yet credentials are invalid | May have hit an inappropriate fallback or lacked validation |

Verify using non-sensitive properties or configuration version identifiers. Avoid printing tokens, passwords, or all environment variables just to hunt down a key-name typo.

A sound configuration contract documents which keys are required, which have fallbacks, whether empty values are allowed, data types, and business constraints. On Kubernetes, add the delivery path and redeployment/refresh strategy so resolved values reliably reach consumers.

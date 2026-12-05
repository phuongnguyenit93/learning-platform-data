# Tracing Overriding Sources When the Effective Value Differs from Expectations

## 1. From "The ConfigMap Looks Right" to an Evidence-Backed Conclusion

A ConfigMap sets timeout to 1,500 ms, yet the application bean receives 7 seconds. Editing the ConfigMap again may not change the outcome because a launch argument is overriding that property. In other cases, `Environment` already sees the new value while the consumer still holds data copied during initialization.

In the `SPRING_CLOUD_KUBERNETES` module, this lesson in the **Profiles and Precedence** chapter focuses on pinpointing the exact source determining a value, tying evidence to the exact Pod, and distinguishing property overrides from binding differences or consumer lifecycles. ConfigMaps, Secrets, and profiles are inputs to the investigation; DiscoveryClient, Spring Cloud LoadBalancer, Pod health, and Configuration Watcher are relevant only when the actual data path passes through them.

Examples use Java 17, Spring Boot 3.2, and Spring Cloud Kubernetes 3.1, loading Kubernetes `PropertySource`s via Config Data. Dependencies must belong to a compatible BOM. All logs and outputs in this lesson represent expected results for the sample dataset, not evidence from a run on your cluster.

A useful conclusion should answer:

- Which key is being investigated, and where does the expected value come from?
- Which process is being observed, in which namespace and Pod?
- Which winning source currently supplies that key, and does `origin` pinpoint an exact location?
- Do the bound bean and the actual consumer use that same result?
- After fixing the overriding source, does the new instance report the expected value?

## 2. Separate Three Observation Layers Before Editing Configuration

```mermaid
flowchart TD
    JAR[Configuration files in JAR] --> ENV[Environment and source order]
    K8S[Loaded ConfigMap or Secret] --> ENV
    PROC[Environment variables, JVM properties, application args] --> ENV
    ENV --> BIND[Binding and type conversion]
    BIND --> BEAN[ConfigurationProperties bean]
    BEAN --> CONSUMER[Consumer, client, or copied value]
```

| Observation layer | Direct question | Limitation |
| --- | --- | --- |
| `Environment` / configuration sources | From which source is the key currently resolved? | Does not prove the bean was recreated or the consumer used that value |
| Spring-managed bean | What is the value after binding and type conversion? | A consumer may hold a copy or maintain its own config |
| Consumer handling requests | What value does the business code path actually use? | One correct consumer does not represent all replicas or all clients |

If `Environment` and the bean are both wrong in the same direction, look first for an overriding source. If `Environment` is right yet the bean or consumer differs, examine load timing, bean creation, client configuration, and update mechanisms. This is an investigation heuristic, not a rule claiming every symptom has a single cause.

Before comparing values, normalize types and units. The string `1500ms` and a `Duration` printed as `PT1.5S` represent the same value; seeing two differently formatted strings does not prove an override occurred.

## 3. Precedence Order to Know in This Scenario

For a typical Boot application using this lesson's Config Data path, the following sources stand in order from highest to lowest:

| Source | Example for `checkout.timeout` |
| --- | --- |
| Application command-line arguments | `--checkout.timeout=7s` |
| `SPRING_APPLICATION_JSON` | Timeout property inside JSON passed at launch |
| Java system properties | `-Dcheckout.timeout=6s` |
| OS environment variables | `CHECKOUT_TIMEOUT=9s` |
| Config Data | Config files and imported Kubernetes data |

This table selects sources common to this lesson and does not replace the full list covering tests, servlet containers, or custom configuration. The official rules live in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config).

For a typical scalar key, a value in a lower-precedence source can still exist while being shadowed by a higher-precedence source. You do not need to delete it from the ConfigMap to explain why the application receives a different value.

Within the Kubernetes group, specific rules also apply: source list order, profile-specific sources, prefixes, and key collisions between ConfigMaps and Secrets. The 3.1 docs state that ConfigMaps have higher precedence than Secrets on colliding properties; do not assume data from a Secret always wins. See [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/order_of_configMaps_and_secrets.html).

Do not apply the Config Data table to a system loading remote properties via legacy bootstrap without checking the actual configuration. Before explaining ordering, know which loading path the application uses.

## 4. Creating a Reproducible Override Case

### 4.1. Four Distinct Values for the Same Key

The sample application has the following settings:

| Location | Declared value | Normalized value |
| --- | --- | --- |
| `application.yml` in JAR | `3s` | 3 seconds |
| ConfigMap `checkout-runtime` | `1500ms` | 1.5 seconds |
| Container environment variable | `9s` | 9 seconds |
| Application args | `7s` | 7 seconds |

The deployment team intends to use the ConfigMap, yet two overrides in the Pod template make the effective value differ from expectations. Distinct values are chosen so the winning source stands out clearly; if every source wrote `1500ms`, comparing values would not identify the origin.

### 4.2. Dependencies and Application Configuration

Assume the application already includes `spring-boot-starter-web`. Add the following dependencies with versions governed by dependency management:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

The example uses the Fabric8 family and requires only the config starter. Do not add discovery or load balancing to troubleshoot an overridden key, and do not combine both Kubernetes client families in the same example.

`application.yml` packaged with the application:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enableApi: true
        name: checkout-runtime
        namespace: override-lab
        includeProfileSpecificSources: false
        fail-fast: true
      secrets:
        enabled: false

checkout:
  timeout: 3s
```

This configuration is for the in-cluster hands-on exercise. Do not run this example as-is on a machine without Kubernetes access and mistake a connection error for a precedence bug. Import and source selection are described in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config.html).

Profile-specific sources are disabled so the diagnostic profile does not trigger lookups for extra suffixed ConfigMaps beyond the baseline dataset. The 3-second value is an intentional fallback for observation; if you only see `3` without checking sources, you might miss that the ConfigMap never participated.

### 4.3. Practice Environment Manifest

Save the practice manifest, for example as `override-lab.yaml`. Replace the placeholder image with a real image containing the application. The image must forward the `args` entries below as Spring Boot application arguments.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: override-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-runtime
  namespace: override-lab
data:
  checkout.timeout: "1500ms"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-app
  namespace: override-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-config-reader
  namespace: override-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-config-reader
  namespace: override-lab
subjects:
  - kind: ServiceAccount
    name: checkout-app
    namespace: override-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-service
  namespace: override-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout-service
  template:
    metadata:
      labels:
        app: checkout-service
    spec:
      serviceAccountName: checkout-app
      containers:
        - name: app
          image: registry.example.com/learning/checkout-service:override-lab
          args:
            - "--checkout.timeout=7s"
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: config-trace
            - name: CHECKOUT_TIMEOUT
              value: "9s"
          ports:
            - containerPort: 8080
```

The Role serves only the initial ConfigMap read in the lab namespace. There are no Secrets API, discovery, or watch requirements in this run. The ConfigMap being visible under your `kubectl` account does not prove the application's ServiceAccount read it.

## 5. Inspecting Sources with Actuator While Keeping Values Masked

### 5.1. Enable Only the Needed Diagnostic Capabilities

Place in `application-config-trace.yml`:

```yaml
management:
  server:
    port: 9091
    address: 127.0.0.1
  endpoints:
    web:
      exposure:
        include: "health,env,configprops"
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

The management port listens only on loopback inside the Pod; this lesson creates no Service or Ingress for it. Keep any existing authentication/authorization mechanisms your app already enforces, and use appropriate administrative access. Exposing an endpoint and allowing unmasked values are two separate decisions.

`show-values: never` keeps values masked. Seeing `******` in JSON does not mean the application bound six asterisks. This policy is explained in [Actuator: Sanitize Sensitive Values](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/actuator.html#actuator.endpoints.sanitization).

### 5.2. Bind the Observation Session to a Specific Pod

After preparing the image and manifest:

```powershell
kubectl apply -f .\override-lab.yaml
kubectl -n override-lab get pods -l app=checkout-service -o wide

$podName = 'REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n override-lab get pod $podName -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName,IMAGE:.spec.containers[*].image,START:.status.startTime'
kubectl -n override-lab port-forward pod/$podName 19091:9091
```

Keep the `port-forward` terminal open. In another terminal:

```powershell
$details = Invoke-RestMethod -Uri 'http://127.0.0.1:19091/actuator/env/checkout.timeout'
$details.property.source
$details.activeProfiles
$details.propertySources |
    Where-Object { $null -ne $_.property } |
    Select-Object name, @{Name='origin'; Expression={$_.property.origin}}
```

This command displays only sources and origins for the specific key under investigation, without requesting the entire `Environment`. If the endpoint returns 401/403 or is not exposed, resolve access settings first; do not interpret that as proof the key is missing.

### 5.3. Reading the Right Fields in the Response

In the baseline, look for:

- `property.source`: expected to be `commandLineArgs`.
- `propertySources`: sources in precedence order, where multiple sources supplying the key may appear.
- `propertySources[].property.origin`: specific location or origin if provided by the runtime.
- `activeProfiles`: confirms the observed session uses the expected profile set.

An illustrative, abbreviated JSON excerpt:

```json
{
  "property": {
    "source": "commandLineArgs",
    "value": "******"
  },
  "propertySources": [
    {
      "name": "commandLineArgs",
      "property": { "value": "******" }
    },
    {
      "name": "systemEnvironment",
      "property": { "value": "******" }
    }
  ]
}
```

The complete schema is documented in [Actuator Web API: Environment](https://docs.spring.io/spring-boot/docs/3.2.12/actuator-api/htmlsingle/#env). Do not hardcode expectations for a guessed Kubernetes `PropertySource` name or origin string; names and metadata can vary by client, version, and loading mode.

An origin may be absent. Do not invent line/column numbers or a ConfigMap `resourceVersion` if the output does not provide them. Source names are evidence of the resolution path; origin detail determines how far back you can trace.

### 5.4. Cross-Check the Bean, Do Not Stop at `Environment`

Query the bean's prefix:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:19091/actuator/configprops/checkout' |
    ConvertTo-Json -Depth 12
```

In the response, locate the context and bean with prefix `checkout`; inspect `properties` and `inputs`, including `origin` when present. Do not guess a fixed bean ID and assume it holds across every application.

Because values remain masked, the endpoint mainly verifies the bound bean and binding inputs. To confirm the concrete timeout number of our non-sensitive dataset, use the Java observation snippet in the next section. `configprops` also does not replace checking a consumer that may hold its own copy.

## 6. Tracing a Key Through Spring Boot's API

### 6.1. Sample Bean and Consumer

Create the configuration type and register it in the application:

```java
package example.checkout;

import java.time.Duration;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "checkout")
public record CheckoutProperties(@NotNull Duration timeout) {
}
```

```java
package example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(CheckoutProperties.class)
public class CheckoutApplication {
    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
```

The consumer below merely illustrates an object holding a snapshot and performs no HTTP calls:

```java
package example.checkout;

import java.time.Duration;
import org.springframework.stereotype.Component;

@Component
public class CheckoutConsumer {
    private final Duration timeoutInUse;

    public CheckoutConsumer(CheckoutProperties properties) {
        this.timeoutInUse = properties.timeout();
    }

    public Duration timeoutInUse() {
        return timeoutInUse;
    }
}
```

### 6.2. List Only Sources Containing the Key Under Investigation

`ConfigurationPropertySources` provides sources adapted by Spring Boot for configuration-properties binding. Using canonical keys such as `checkout.timeout` traces the binding path instead of scanning every environment variable name with string matching.

Create `ConfigTraceConfiguration.java` in the same package:

```java
package example.checkout;

import java.util.Arrays;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.context.properties.source.ConfigurationProperty;
import org.springframework.boot.context.properties.source.ConfigurationPropertyName;
import org.springframework.boot.context.properties.source.ConfigurationPropertySource;
import org.springframework.boot.context.properties.source.ConfigurationPropertySources;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.core.env.PropertySource;

@Configuration(proxyBeanMethods = false)
@Profile("config-trace")
public class ConfigTraceConfiguration {
    private static final Logger log =
        LoggerFactory.getLogger(ConfigTraceConfiguration.class);
    private static final String KEY = "checkout.timeout";

    @Bean
    ApplicationRunner traceCheckoutTimeout(
            Environment environment,
            CheckoutProperties properties,
            CheckoutConsumer consumer) {
        return args -> {
            ConfigurationPropertyName name = ConfigurationPropertyName.of(KEY);
            int rank = 0;

            for (ConfigurationPropertySource source
                    : ConfigurationPropertySources.get(environment)) {
                ConfigurationProperty candidate = source.getConfigurationProperty(name);
                if (candidate == null) {
                    continue;
                }

                rank++;
                Object underlying = source.getUnderlyingSource();
                String sourceName = underlying instanceof PropertySource<?> ps
                    ? ps.getName()
                    : source.getClass().getSimpleName();

                log.info(
                    "CONFIG_CANDIDATE key={} rank={} first={} source={} origin={}",
                    KEY, rank, rank == 1, sourceName,
                    candidate.getOrigin() == null ? "<unknown>" : candidate.getOrigin()
                );
            }

            log.info(
                "CONFIG_SNAPSHOT key={} profiles={} resolvedText={} "
                    + "beanTimeout={} consumerTimeout={} candidates={}",
                KEY, Arrays.toString(environment.getActiveProfiles()),
                environment.getProperty(KEY), properties.timeout(),
                consumer.timeoutInUse(), rank
            );
        };
    }
}
```

The APIs used in this example are documented at [ConfigurationPropertySources](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/source/ConfigurationPropertySources.html), [ConfigurationPropertySource](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/source/ConfigurationPropertySource.html), and [ConfigurationProperty](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/source/ConfigurationProperty.html).

The code avoids calling `toString()` on source objects or entire candidates so source contents are not accidentally logged. Only the fixture's timeout, a pre-selected non-sensitive property, has its value printed. Never turn this snippet into an arbitrary logger for every key, especially passwords, tokens, or connection strings.

### 6.3. Interpreting Baseline Output

Observed output should show application args as the first candidate source and a matching snapshot:

```text
CONFIG_CANDIDATE key=checkout.timeout rank=1 first=true source=commandLineArgs origin=...
CONFIG_SNAPSHOT key=checkout.timeout profiles=... resolvedText=7s beanTimeout=PT7S consumerTimeout=PT7S candidates=...
```

`...` marks runtime-dependent fields, not literal strings to match verbatim. The candidate list can still reveal the environment variable, ConfigMap, and JAR file trailing behind.

`first=true` identifies the first source providing the key in the observed source chain. It does not prove another consumer or another instance holds the same snapshot. This code runs at startup; it is not an endpoint monitoring future changes.

If you only iterate `environment.getPropertySources()` directly in another tool, you may see the `configurationProperties` wrapper or a `CompositePropertySource`. A wrapper is not a new Kubernetes resource and is not enough to identify the final origin. Unwrap underlying sources or use the adapted API as shown in the example.

## 7. Tracing Back from the Winning Source to Launch Configuration

Once you know `commandLineArgs` won, inspect the exact key in the observed Pod:

```powershell
$podName = 'REPLACE-WITH-ACTUAL-POD-NAME'
$pod = kubectl -n override-lab get pod $podName -o json | ConvertFrom-Json
$container = $pod.spec.containers | Where-Object { $_.name -eq 'app' }

$container.args | Where-Object { $_ -like '--checkout.timeout=*' }
$container.env |
    Where-Object { $_.name -eq 'CHECKOUT_TIMEOUT' } |
    Select-Object name, value, valueFrom |
    ConvertTo-Json -Depth 6
```

Print only the fields relevant to this lesson's non-sensitive key. `PodSpec` shows declared container settings; defaults baked into an image entrypoint or environment variables injected via other launch paths must be cross-checked against process evidence. Do not assume `args` in the manifest always captures every JVM and application argument.

| Observed winning source | Where to trace back |
| --- | --- |
| `commandLineArgs` | Pod `args`, entrypoint script, IDE args, or run configuration |
| `spring.application.json` | `SPRING_APPLICATION_JSON` input or equivalent property, inspecting only authorized fields |
| `systemProperties` | JVM `-D` flags, launcher config, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` |
| `systemEnvironment` | Pod `env`, `envFrom`, ConfigMap/Secret key references, and process environment |
| Config Data files | Active profiles, actual file paths, external files outside JAR, imports, and running artifact |
| Kubernetes `PropertySource` | Resource kind, source name, namespace, profile-specific sources, prefixes, and read permissions |

If the application uses `envFrom`, Kubernetes picks the later source on colliding variable names, while explicit `env` entries override matching names from `envFrom`. That precedence happens at container environment construction; Spring then resolves its own `PropertySource`s afterward. See [Kubernetes Pod API](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

A value can have two origin layers: Spring reports `systemEnvironment`, while kubelet populated that variable from a Secret. Do not call it a Spring Cloud Kubernetes Secrets `PropertySource` if the application actually receives the data via an environment variable.

## 8. Fixing and Verifying One Cause at a Time

### 8.1. Peeling Back the Example's Overrides

Change the manifest one step at a time rather than editing every source simultaneously and assuming you found the root cause:

| Step | Change | Expected winning source | Expected timeout |
| --- | --- | --- | --- |
| A | Keep baseline | Application args | 7 seconds |
| B | Remove `--checkout.timeout=7s` from `args`, keep env var | `systemEnvironment` | 9 seconds |
| C | Also remove `CHECKOUT_TIMEOUT` env var, keep ConfigMap | Kubernetes ConfigMap `PropertySource` | 1.5 seconds |

After each Pod template edit:

```powershell
kubectl apply -f .\override-lab.yaml
kubectl -n override-lab rollout status deployment/checkout-service --timeout=120s
kubectl -n override-lab get pods -l app=checkout-service -o wide
```

Pick the new Pod, record its UID, reopen `port-forward` if needed, and verify both sources and snapshot. In step C, the conclusion is only complete when the winning source matches the chosen ConfigMap and the converted value is 1.5 seconds. Seeing the right number without checking the source could miss an identical-value copy coming from elsewhere.

Editing a ConfigMap alone does not necessarily create a new Pod. When testing a different ConfigMap dataset in a lesson that does not deploy refresh, trigger a fresh startup explicitly:

```powershell
kubectl -n override-lab rollout restart deployment/checkout-service
```

This is how this lesson creates a verification run, not a claim that every system must restart whenever a property changes.

### 8.2. Testing When a Higher-Precedence Source Holds Invalid Data

Change the baseline's application argument to `--checkout.timeout=very-fast`. Binding to `Duration` is expected to fail. Do not expect the framework to skip the higher-precedence value and try `9s` from the environment variable or `1500ms` from the ConfigMap.

When the application fails to finish starting, Actuator may not be ready yet. In that case, collect the original binding error, key name, source/origin (if logged), and the exact container logs from that run. Do not wait for an unreachable endpoint to prove the error happened.

### 8.3. Fixing the Source That Owns the Override

If the override resides in manifests managed by a deployment tool, fix the configuration source managed by that tool and redeploy via the system's workflow. A manual edit on a Pod or generated resource can be reverted on the next reconciliation pass.

Do not raise the ConfigMap timeout to 7 seconds just to make results look consistent when the true expectation is 1.5 seconds. Decide which source is allowed to own the key and remove or fix unintended overrides.

## 9. Cases Requiring a Wider Trace Path

### 9.1. Right Profile, Wrong File or Resource

Check the active profile set of the exact process. Profile-specific files, files outside the JAR, or profile-specific Kubernetes sources can contribute different values. A Kubernetes namespace does not automatically select a business profile, and a resource name does not guarantee the right environment.

With multiple ConfigMaps, check `sources`, declaration order, and prefixes. With embedded YAML data, check which document/file is processed rather than spotting one plausible-looking key in a manifest. These mechanisms are described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

If you edited a file in the code repository yet the image was not rebuilt and rolled out, the running process may still read the old copy. Anchor investigations to the actual image and Pod UID, not just the Deployment name.

### 9.2. Placeholders Add Another Link in the Origin Chain

Suppose the value is declared as:

```yaml
checkout:
  timeout: "${REQUEST_TIMEOUT:1500ms}"
```

The source providing `checkout.timeout` may be a file or ConfigMap holding that expression, yet the resolved value also depends on `REQUEST_TIMEOUT`. Trace the placeholder's inputs as well, including the default after `:`, rather than assuming the final value was a literal in the first source.

The trace code in section 6 follows only one chosen key; it does not build the full placeholder dependency tree. When extending diagnostic tooling, restrict observable keys and metadata so secret values referenced by placeholders are never printed.

### 9.3. `Environment` and Beans/Consumers Out of Sync in Time

After a configuration update, compare all three layers at a recorded timestamp. A bean instantiated manually with `new`, a client initialized from an old value, or a copied field can diverge from the current `Environment` with no extra overriding source involved.

The example's `@ConfigurationProperties` record serves startup loading. Spring Cloud Commons 4.1 documentation notes that such records are not refreshed; do not assume editing a ConfigMap updates an already-injected record. See [Environment Changes and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.1/spring-cloud-commons/application-context-services.html).

Configuration Watcher can emit change notifications per deployment setup, yet does not prove consumers received the new data or make a lower-precedence source beat a higher one. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/spring-cloud-kubernetes-configuration-watcher.html).

### 9.4. Lists, Maps, and Default Values

The scalar key in this lesson is only a starting point. When binding a list or complex object, inspect the entire structure consumed; do not extrapolate the whole list from one matching element. When a bean defines defaults or Java field initializers, populated fields do not prove an external source was loaded.

If multiple sources declare a key yet the bean still differs from all expected values, check conversion, defaults, validators, and bean construction before adding yet another override.

## 10. Recording Conclusions and Limits of Evidence

### 10.1. Investigation Record Template for Non-Sensitive Properties

For the baseline, an investigation record might look like this; fill in instance details and timestamps from the actual run:

```text
KEY=checkout.timeout
EXPECTED_VALUE=PT1.5S
EXPECTED_SOURCE=ConfigMap checkout-runtime in override-lab
OBSERVED_ENVIRONMENT=7s
OBSERVED_BEAN=PT7S
OBSERVED_CONSUMER=PT7S
WINNING_SOURCE=commandLineArgs
OVERRIDE_LOCATION=container app, args --checkout.timeout=7s
POD_UID=<observed UID>
IMAGE=<actual image>
OBSERVED_AT=<observation timestamp>
NEXT_ACTION=remove args override and check CHECKOUT_TIMEOUT next
```

Never use this template to record tokens or passwords. For sensitive keys, record the source, presence status, permitted validation results, and relevant metadata instead of secret values.

Current ConfigMap metadata describes the resource only at query time. Its current `resourceVersion` does not prove a bean bound from that exact version; include load timestamps, available origins, or telemetry designed into the system.

### 10.2. Rapid Isolation Table

| Observation | Next investigation step |
| --- | --- |
| ConfigMap is right, winning source is `commandLineArgs` | Check process application args and where launch config is managed |
| Winning source is `systemEnvironment` | Trace Pod `env`, `envFrom`, and the exact variable's key reference |
| Source is an unexpected file outside the JAR | Check config locations, profiles, mounts, and imports |
| Expected ConfigMap source is missing | Check imports, namespace, `name`/`sources`, read permissions, and profiles |
| Value looks right yet `origin` is absent | Keep claims bounded; do not guess line/column or resource version |
| `Environment` differs from bean | Check timing, binding mechanism, and bean lifecycle |
| Bean is right yet client uses another value | Inspect the client itself, startup copies, and consumer-specific config |
| Only one replica is wrong | Compare Pod UID, image, args, env, and start time across instances |
| Endpoint shows value as `******` | That is sanitization; check source/origin and permitted checks |
| Binding error prevents endpoint from starting | Use the root error and logs from the exact container/run |

An investigation concludes when you have identified the key, the overriding source, where the override is declared, and the value the consumer actually uses—followed by evidence on the matching instance that the fix restored expected behavior. A `Running` Pod, an existing ConfigMap, or a single successful refresh alone cannot substitute for that chain of evidence.

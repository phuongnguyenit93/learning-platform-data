# ConfigMap Is Not Loaded or Is Overridden by Another Source

In the **Troubleshooting** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson addresses situations where a ConfigMap already exists in Kubernetes, yet the Spring application still uses defaults, another environment's values, or stale values.

The goal is to determine **which value is currently effective, which source supplies it, and why the intended source does not win**. After this lesson, you can:

- Distinguish errors finding/reading a ConfigMap from key-mapping errors and precedence errors.
- Check the exact namespace, ServiceAccount, RBAC, and configuration-loading mechanism.
- Reproduce a scenario where an environment variable overrides a ConfigMap and then prove the fix.
- Distinguish startup loading from runtime configuration updates while the application is running.

Examples use Spring Boot 3.5 and Spring Cloud Kubernetes 3.3 with the **Config Data** mechanism. Projects need a Spring Cloud BOM compatible with Spring Boot; the dependency snippets below do not manage versions on their own. When applying to another branch, check documentation for that exact version, especially for bootstrap and reload settings.

## 1. Break the Incident into Four Layers

Do not start by editing every ConfigMap or restarting the entire namespace. Trace a single non-sensitive key, such as `demo.banner`.

```mermaid
flowchart TD
    A["ConfigMap in the right cluster and namespace"] --> B["Can the loading mechanism read the resource?"]
    B --> C["Does the content produce the exact Spring key?"]
    C --> D["Which source wins in the Environment?"]
    D --> E["Do beans and app behavior use that value?"]
```

| Layer | Evidence needed | Example causes |
| --- | --- | --- |
| Find and read | Resource name, namespace, API call logs, Pod permissions | Wrong name, wrong namespace, missing config starter, missing permissions |
| Turn into properties | Actual key appearing in the config source | Wrong embedded file name, malformed YAML, added prefix |
| Select value | Winning source and competing sources containing the key | Environment variable, JVM flag, CLI arg, or another ConfigMap |
| Apply to app | Value inside beans and processing output | Bean holds old value, missing refresh, calling a different Pod |

A successful `kubectl get configmap` only proves the account running `kubectl` can read the object. It does not prove the application loaded that object.

## 2. Identify the Configuration Delivery Path Before Checking

A ConfigMap can enter an application through multiple paths. The same content traveling via different paths produces different configuration sources and update behavior.

| Path | Clue in deployment manifest | What to inspect |
| --- | --- | --- |
| Spring Cloud Kubernetes reads API | Config starter and `spring.config.import: "kubernetes:"` | Name, namespace, API, ServiceAccount, and RBAC |
| Kubernetes injects as env vars | `env[].valueFrom.configMapKeyRef` or `envFrom` | Variable name, mapping to Spring key, and container creation time |
| Kubernetes mounts as files | `volumes[].configMap`, `volumeMounts` | Mount path and Spring Boot configuration to read files |

Mounting files does not automatically create a Spring Cloud Kubernetes source. For a file `/etc/app-config/application.yaml`, Boot can read it with `spring.config.import: "file:/etc/app-config/application.yaml"`. If each file holds a single value, `configtree:/etc/app-config/` is a better fit; do not use config tree expecting Boot to parse a multi-property YAML file. See [Spring Boot import and configuration tree mechanisms](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

If you only need file mounts and restarts on configuration changes, consider using standard Kubernetes and Spring Boot capabilities. `DiscoveryClient`, Spring Cloud LoadBalancer, and Configuration Watcher are not prerequisites for reading ConfigMaps at startup.

## 3. Build a Baseline Reference Configuration with Config Data

The examples below use:

- Namespace: `learning`.
- Application and Deployment: `catalog-service`.
- Container: `app`.
- ConfigMap: `catalog-service`.
- ServiceAccount: `catalog-config-reader`.
- Test key: `demo.banner`.

### 3.1. Dependencies and Startup Configuration

In a Spring Boot application with proper dependency management, add:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

A discovery starter does not substitute for a config starter. The example chooses Fabric8; do not simultaneously add the Kubernetes Java Client config starter just to troubleshoot. The starter list and corresponding permission needs are in [Spring Cloud Kubernetes ServiceAccount documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html).

Place the source lookup configuration in `application.yaml` packaged with the application:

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
        enable-api: true
        name: catalog-service
        namespace: learning
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false

demo:
  banner: from-jar
```

`from-jar` serves as a diagnostic control marker. Disabling profile-specific sources keeps the lab focused on a single ConfigMap; production applications can deliberately re-enable it.

Information needed to locate the ConfigMap must be available **before** reading the ConfigMap: in packaged config, environment variables, or startup arguments. Do not place `spring.config.import` solely inside the ConfigMap itself and expect the application to discover it.

With this setup, choose Config Data and remove legacy bootstrap if the project has it enabled. Do not combine `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true` with the `spring.config.import` path. This restriction is noted in the [3.3 branch PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

`fail-fast: true` surfaces source-loading failures at startup. It does not replace mandatory validation for individual business keys. The application needs its own validation if missing configuration must be treated as an error.

### 3.2. Lab Kubernetes Resources

Save the manifest below in your lab environment. Replace `IMAGE_DA_BUILD` with the image containing the exact application from section 3.3 and the configuration above; this is a placeholder, not a prebuilt image.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-config-reader
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: catalog-config-reader
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-reader
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-service
  namespace: learning
data:
  application.yaml: |-
    demo:
      banner: from-configmap-v1
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: learning
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      serviceAccountName: catalog-config-reader
      containers:
        - name: app
          image: IMAGE_DA_BUILD
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /demo/banner
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 5
```

This Role is only for reading ConfigMaps in the `learning` namespace; it does not grant Secret permissions, resource mutations, or cluster-wide reads. `list` is included for read paths whose client issues list queries. If the system uses watch, identify the watching component and grant matching permissions to that component itself. Role/RoleBinding structure is documented in [Kubernetes RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The readiness probe here only serves the demo. HTTP 200 proves the app responds, not that `demo.banner` came from the right source; inspect the returned body as well.

### 3.3. Application Observing One Safe Key

The class below exposes a test endpoint and prints candidate sources containing `demo.banner` on startup. Place it in the application's root package or use it directly as the main class.

```java
package vn.example.k8sconfig;

import java.util.Arrays;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class ConfigMapDemoApplication {

    private final ConfigurableEnvironment environment;

    public ConfigMapDemoApplication(ConfigurableEnvironment environment) {
        this.environment = environment;
    }

    public static void main(String[] args) {
        SpringApplication.run(ConfigMapDemoApplication.class, args);
    }

    @GetMapping("/demo/banner")
    public String banner() {
        return environment.getProperty("demo.banner", "<missing>");
    }

    @Bean
    ApplicationRunner reportConfig(ConfigurableEnvironment env) {
        return args -> {
            String key = "demo.banner";
            System.out.println("activeProfiles="
                    + Arrays.toString(env.getActiveProfiles()));
            System.out.println("effective " + key + "=" + env.getProperty(key));

            for (PropertySource<?> source : env.getPropertySources()) {
                if ("configurationProperties".equals(source.getName())) {
                    continue;
                }
                if (source.getProperty(key) != null) {
                    System.out.println("candidate source=" + source.getName());
                }
            }
        };
    }
}
```

The program only prints the value of the known demo key and the names of candidate sources. The composite `configurationProperties` source is skipped so the binding adapter layer is not mistaken for an independent data source. Remaining candidate sources print in their existing `Environment` order; do not alter that order when troubleshooting. The source-list API is documented at [ConfigurableEnvironment](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/env/ConfigurableEnvironment.html).

The endpoint reads `Environment` on every call, making it convenient to distinguish source data from values captured by a bean at creation time. Use demo endpoints only for non-sensitive data and remove diagnostic code after the lab.

### 3.4. Verify the Baseline Result

Commands in this lesson use PowerShell on a machine with `kubectl`. After applying the manifest with the updated image:

```powershell
kubectl -n learning rollout status deployment/catalog-service
kubectl -n learning get pods -l app=catalog-service -o wide

$podName = kubectl -n learning get pods -l app=catalog-service -o jsonpath='{.items[0].metadata.name}'
kubectl -n learning logs $podName -c app --tail=200
kubectl -n learning port-forward pod/$podName 18080:8080
```

Keep the port-forward terminal open. In a second terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/demo/banner'
```

The expected output is `from-configmap-v1`. Logs should show this effective value and a corresponding Kubernetes source. Exact source names can vary across clients and versions; do not build workflows dependent on one fixed source-name string.

## 4. Collect Evidence from the Exact Pod

In a failing system, record the cluster context, namespace, and Pod before making changes:

```powershell
kubectl config current-context
kubectl -n learning get deployment catalog-service -o wide
kubectl -n learning get pods -l app=catalog-service -o wide
kubectl -n learning get configmap catalog-service -o yaml
```

For ConfigMaps containing lots of data, fetch only metadata and the exact key to inspect:

```powershell
kubectl -n learning get configmap catalog-service -o jsonpath='{.metadata.resourceVersion}'
kubectl -n learning get configmap catalog-service -o go-template='{{ index .data "application.yaml" }}'
```

Do not assume from a manifest in Git that the running Pod received that exact revision. Inspect both the desired Deployment state and the live Pod:

```powershell
kubectl -n learning get deployment catalog-service -o yaml
kubectl -n learning get pod $podName -o yaml
kubectl -n learning get pod $podName -o jsonpath='{.spec.serviceAccountName}'
kubectl -n learning logs $podName -c app --tail=200
```

Pay attention to `command`, `args`, `env`, `envFrom`, `volumeMounts`, `volumes`, and `serviceAccountName`. Do not share raw outputs if the manifest holds sensitive values in environment variables.

If the container restarted:

```powershell
kubectl -n learning logs $podName -c app --previous --tail=200
kubectl -n learning describe pod $podName
```

`--previous` is only useful if logs from the prior container run remain. Pod Events often expose mount errors or container startup failures; Spring API-read errors must be found in application logs.

## 5. Branch A: ConfigMap Never Reaches the Environment

### 5.1. Check Name and Namespace First

In this example, the target name is pinned via `spring.cloud.kubernetes.config.name`. When no custom name is configured, check `spring.application.name`; do not assume the Kubernetes Deployment or Service name automatically becomes the ConfigMap name.

A source's namespace can be set on each `sources` entry or globally. When omitted, namespace resolution also depends on client settings and ServiceAccount files in the Pod. Reading a ConfigMap in another namespace also requires permissions in that target namespace. See [namespace resolution order](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html).

Build a verification table for the active case:

| Item | Expected example | Where to verify |
| --- | --- | --- |
| Cluster | Current test cluster | `kubectl` context and where the Pod actually runs |
| Source namespace | `learning` | Effective configuration used to initialize client/source |
| ConfigMap name | `catalog-service` | `config.name` or each `config.sources` entry |
| Application name | `catalog-service` | Startup config; do not infer from Deployment name |
| Profiles | None in base lab | Pod active-profiles log |
| ServiceAccount | `catalog-config-reader` | Pod `spec.serviceAccountName` |

### 5.2. Check Permissions Using the Application's Identity

```powershell
kubectl auth can-i get configmaps/catalog-service -n learning --as=system:serviceaccount:learning:catalog-config-reader
kubectl auth can-i list configmaps -n learning --as=system:serviceaccount:learning:catalog-config-reader
```

These commands use impersonation; the account running `kubectl` must be allowed to impersonate. If the API denies impersonation, the result cannot answer what the ServiceAccount is allowed to do. Ask an admin to check with appropriate privileges instead of immediately concluding the app lacks permissions. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Read the error before editing Roles:

| Symptom | Investigation direction |
| --- | --- |
| `403 Forbidden` | Identity was recognized but lacks permission for the called verb, resource, or namespace |
| `401 Unauthorized` | Token/credentials were not accepted |
| `404 Not Found` reading a named resource | Cross-check name and namespace; verify you are querying the right cluster |
| Timeout, DNS, or TLS error | Pod-to-API-server connectivity, CA, endpoint, and network policy |
| No Kubernetes loading activity seen | Starter, import, enabled flags, and activation conditions |

Do not grant `cluster-admin` to silence a 403 error. Identify the actual request in logs, such as the client running `list configmaps` in `learning`, then fix the exact Role and RoleBinding.

For the API-read path, also inspect ServiceAccount credential mounts and `automountServiceAccountToken`. For kubelet-mounted ConfigMap paths, the app needs no API permissions just to read mounted files; those two cases do not share the same RBAC requirements.

### 5.3. Inspect the Loading Mechanism and Startup Errors

If names and permissions are both right, check effective configuration:

- Is the config dependency actually packaged in the running artifact/image?
- Does `spring.config.import` contain `"kubernetes:"` in the active loading path?
- Are `spring.cloud.kubernetes.enabled`, `config.enabled`, or `config.enable-api` disabled by another source?
- Is the application mixing legacy bootstrap with Config Data?
- Do logs warn that source loading failed while the application kept running on defaults?

You can temporarily enable diagnostic loggers after reproducing in a diagnostic environment:

```yaml
logging:
  level:
    org.springframework.boot.context.config: TRACE
    org.springframework.cloud.kubernetes: DEBUG
```

Place logger configuration in a source the application definitely reads. Do not put it solely inside the ConfigMap that fails to load. TRACE/DEBUG levels can generate heavy logs; keep them only during investigation and scrub output before sharing.

Do not treat `optional:kubernetes:` and `fail-fast` as the same mechanism. `optional:` governs how Config Data handles optional locations; `config.fail-fast` controls behavior when loading Kubernetes sources encounters an error. Do not use "the app is still running" as proof the source loaded successfully.

## 6. Branch B: Resource Read Successfully, but Expected Key Is Missing

### 6.1. Distinguish Flat Keys from Embedded Files

Both representations below target the `demo.banner` property.

Flat key form:

```yaml
data:
  demo.banner: "from-flat-key"
```

Embedded file form:

```yaml
data:
  application.yaml: |-
    demo:
      banner: from-embedded-yaml
```

In the second form, there are two YAML layers: the Kubernetes manifest and the YAML document inside the `application.yaml` string. Applying the manifest successfully does not prove the inner document is valid or produces the right key.

Check subtle but common mistakes:

| Observed content | What to cross-check |
| --- | --- |
| `demo.baner` | Typo compared to `demo.banner` |
| `demoBanner` at YAML root | Different structure from `demo.banner` |
| `banner` indented under another branch | Parsed key differs from expected |
| Embedded file with arbitrary name among multiple `data` entries | Do not assume every key ending in `.yaml` is parsed |
| `data` contains raw number/boolean | ConfigMap `data` values must be strings; quote them |
| Using `envFrom` with an `application.yaml` entry | There is no automatic step parsing YAML into individual business env vars |

In Spring Cloud Kubernetes loading, check file-naming rules for application name, `application.*` files, profiles, and the special single-file-key case. To reduce variables, the example uses only `application.yaml` as in section 3. Processing rules are documented in [ConfigMap PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

### 6.2. Check Prefixes and Profiles

The configuration below explicitly renames properties after loading:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        sources:
          - name: catalog-service
            namespace: learning
            explicit-prefix: catalog
```

Here, the resulting key is `catalog.demo.banner`. If code still reads `demo.banner`, getting the default value is consistent with the prefix config. Similarly, check `use-name-as-prefix` when properties appear prefixed by the ConfigMap name.

For profiles, separate two questions:

1. Was a profile-specific embedded document selected?
2. Was a profile-specific ConfigMap added to the source list?

Those are two separate mechanisms. In a real case, record active profiles and all involved sources. In this lab, `include-profile-specific-sources: false` only omits profile-specific secondary ConfigMaps; do not treat that flag as disabling all Spring Boot profile behavior.

## 7. Branch C: ConfigMap Loaded, but Another Source Wins

### 7.1. Read Precedence Order at the Right Layer

With the Config Data path in this lesson, common sources have descending precedence:

| Relative precedence | Source | Example with same key |
| --- | --- | --- |
| Higher | Application command-line arguments | `--demo.banner=from-cli` |
| Next | `SPRING_APPLICATION_JSON` | JSON containing `demo.banner` |
| Next | Java system properties | `-Ddemo.banner=from-jvm` |
| Next | OS environment variables | `DEMO_BANNER=from-env` |
| Lower than the above | Config Data | Packaged documents, external files, and imports |

This is an excerpt for typical application troubleshooting; tests, servlet containers, and custom sources can alter the picture. Check [Spring Boot PropertySource order](https://docs.spring.io/spring-boot/reference/features/external-config.html) and live Pod data.

Within Config Data, imported sources can override the document declaring the import; multiple imports also have their own ordering rules. Therefore, never apply "ConfigMap always beats application.yaml" to every layout. Know where the ConfigMap is imported and what other documents are processed at higher priority. The [current Kubernetes PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html) explains this relationship with Config Data.

Places easily overlooked when hunting for an overriding source:

- Container `env` or `envFrom`, including values sourced from another ConfigMap.
- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, entrypoint scripts, and `-D` arguments.
- `args` containing `--demo.banner=...`.
- `SPRING_APPLICATION_JSON`.
- External config files outside the image, Config Server, or another import.
- `EnvironmentPostProcessor` or custom code registering a `PropertySource`.

`JAVA_OPTS` only takes effect if the Java launch script uses it; do not assume the JVM automatically reads every variable containing `JAVA`.

If you need to inspect container environment, read only relevant variables and only when the image contains the tool:

```powershell
kubectl -n learning exec $podName -c app -- printenv DEMO_BANNER
```

Minimal images may omit `printenv`. In that case, use the Pod manifest and approved diagnostic tools; a missing executable error does not prove the variable is absent. Also do not treat `kubectl exec -- env` as a full list of Spring sources: JVM flags, CLI args, Config Data, and custom sources live outside its output.

### 7.2. Check Conflicts Within a ConfigMap and Across Sources

Intentional conflict example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-service
  namespace: learning
data:
  application.yaml: |-
    demo:
      banner: from-embedded-yaml
  demo.banner: "from-flat-key"
```

In 3.3 branch processing, the flat key can override the same key inside an embedded document. Avoid maintaining the same property in both forms. When multiple sources exist:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        namespace: learning
        sources:
          - name: catalog-common
          - name: catalog-service
```

With this explicitly named and ordered source list, a later source can override matching keys from an earlier source. Do not extend that assumption to a guaranteed ordering among ConfigMaps matched by labels. When selecting by labels, avoid overlapping keys or use explicit prefixes.

If ConfigMap and Secret sources are both enabled, also review how the two interact. The 3.3 branch documents ConfigMaps taking higher precedence than Secrets when both define the same key; that is no reason to store secret data in a ConfigMap. See [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/order_of_configMaps_and_secrets.html). The lab disables Secret sources to keep the test scope clear.

### 7.3. Use Actuator When the System Already Has a Protected Diagnostic Channel

For applications with Actuator installed and authorized endpoint access:

- `GET /actuator/env/demo.banner`: inspect source details for a specific key.
- `GET /actuator/configprops`: cross-check bound `@ConfigurationProperties` beans.

Source and origin explain configuration, whereas returned values may be sanitized. The string `******` does not mean the property is missing. Also distinguish an unexposed endpoint, an unauthenticated request, and a genuinely absent property.

Do not enable full unsanitized value display just to check one key. Endpoints, access control, and sanitization are described in [Actuator endpoints documentation](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html); per-key response structure is in the [env endpoint API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/env.html).

In a lab without Actuator, the `/demo/banner` endpoint and logs from section 3 still suffice to demonstrate the override scenario.

## 8. Hands-On: Environment Variable Overrides ConfigMap

Only run the mutating commands below against the lab Deployment from section 3. Stop the old port-forward session before replacing the Pod.

### 8.1. Introduce an Intentional Override

```powershell
kubectl -n learning set env deployment/catalog-service DEMO_BANNER=from-env
kubectl -n learning rollout status deployment/catalog-service
kubectl -n learning get pods -l app=catalog-service -o wide
```

Once the rollout finishes, grab the new Pod name. For a single-replica lab, use:

```powershell
$podName = kubectl -n learning get pods -l app=catalog-service --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}'
kubectl -n learning logs $podName -c app --tail=200
kubectl -n learning port-forward pod/$podName 18080:8080
```

If an old Pod is still terminating, check Pod age and ReplicaSet before selecting; in multi-replica systems select the Pod explicitly rather than assuming the first item is newest.

Call the endpoint again in the second terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/demo/banner'
```

Expected results:

- The endpoint returns `from-env`.
- The ConfigMap still contains `from-configmap-v1`.
- Logs list both `systemEnvironment` and the Kubernetes source among candidates containing the key.

The evidence-backed conclusion is **the ConfigMap was loaded, but the environment variable has higher precedence**. Editing the ConfigMap repeatedly will not eliminate that winning source.

### 8.2. Remove the Exact Overriding Source

Stop port-forward, remove the variable from the Deployment template, and wait for rollout:

```powershell
kubectl -n learning set env deployment/catalog-service DEMO_BANNER-
kubectl -n learning rollout status deployment/catalog-service
kubectl -n learning get pods -l app=catalog-service -o wide
```

Pick the new Pod and reopen port-forward as above. The endpoint should revert to `from-configmap-v1`.

If deployed via Helm or GitOps, fix the declarative source producing this variable too. Direct changes via `kubectl` can be overwritten on the next sync. This is why both the live Pod and managed deployment config must be checked.

## 9. Branch D: ConfigMap Changed, but Application Still Uses Old Value

This is a question about **update timing**, distinct from failing to read the source initially.

| Consumption method | After ConfigMap edit | What to verify next |
| --- | --- | --- |
| `env` or `envFrom` | Existing container environment keeps old value | Recreate Pod to pick up the new variable |
| Standard ConfigMap volume | Files update via kubelet sync mechanism | Actual file on disk and application's reload step |
| Mounted using `subPath` | That mount does not receive ConfigMap updates | Mount design or Pod recreation |
| Spring Cloud Kubernetes API read at startup | Successful initial load does not imply live refresh | Configured refresh/restart mechanism |
| Source refreshed, bean keeps copy | Environment and bean state can diverge | Binding, bean lifecycle, and previously created resources |

Update rules for env, volumes, and `subPath` are documented in Kubernetes [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/). Fresh files on disk alone do not prove Spring re-read them.

Configuration Watcher is an optional component for detecting changes and triggering the configured update flow. If used, inspect watched namespaces, selection labels, app mappings, Watcher permissions, and the refresh/Bus call path. Watcher does not eliminate precedence order: an environment variable `DEMO_BANNER` can still win after refresh. See [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

When investigating stale values, separate:

1. Is the new value already in the ConfigMap object?
2. Have the file or Spring property source picked up the update?
3. What does `Environment` return?
4. Which values are held by beans and dependent resources?
5. Are requests hitting the exact Pod you inspected?

A `@Value` field injected when a bean is created does not recompute itself merely because a file changed. Config beans, caches, thread pools, or connection clients may require specific refresh handling. Do not trigger refresh on every resource without understanding their lifecycles.

To create a control test in a lab **without Watcher configured**, update the banner in the ConfigMap to `from-configmap-v2`, then recreate the Pod with a controlled rollout:

```powershell
kubectl -n learning rollout restart deployment/catalog-service
kubectl -n learning rollout status deployment/catalog-service
kubectl -n learning get pods -l app=catalog-service -o wide
```

Stop the old port-forward, pick the new Pod, and re-check the endpoint/logs. With the env var removed and the new ConfigMap read, the expected output is `from-configmap-v2`.

Restarting serves as a control check and a valid deployment option where appropriate. It is not a substitute for finding root cause if the system is designed to live-reload automatically.

## 10. Quick Evidence-Driven Troubleshooting Table

| Observation | Working hypothesis | Targeted next step |
| --- | --- | --- |
| `kubectl` reads ConfigMap, app gets 403 | Operator permissions differ from Pod permissions | Check ServiceAccount and RoleBinding in source namespace |
| Pod reports missing config file | Mount read path is broken | Compare mount path with import path; do not start with app RBAC |
| No Kubernetes source in diagnostic logs | Loading path may not be active | Check image, starter, import, and enabled flags |
| Kubernetes source exists but lacks key | Key naming or parsing needs checking | Inspect embedded files, prefixes, profiles, and `sources` list |
| ConfigMap source has key, `systemEnvironment` has it too | Source precedence competition | Inspect env vars and effective value |
| API ConfigMap is new, app still uses old value | Update flow not yet proven active | Check env/volume/API, refresh, and bean lifecycle |
| Some requests see new value, others see old | Pods may hold different config revisions | Inspect individual Pods and rollout progress |
| Disabling fail-fast lets Pod start | Loading failure may be masked | Re-read original error; do not treat Running as config verification |
| Fixed via `kubectl`, then bug returns | Declarative source may overwrite live edits | Check Helm/GitOps or managing controller |

## 11. Criteria to Close the Investigation

An investigation should only be closed with evidence covering the full cause-and-fix chain:

- Confirmed the right cluster, namespace, Pod, image, and ServiceAccount.
- Identified whether the app receives config via API, environment variables, or mounted files.
- Confirmed the exact ConfigMap name, parsed key, and relevant active profiles.
- Identified the source providing the effective value; if overridden, identified the winning source.
- Fixed the declarative source causing the issue and verified on the post-change Pod.
- Verified application behavior rather than relying solely on Running/Ready status.
- Confirmed how the next configuration change will be applied: refresh or rollout.
- Removed temporary diagnostic hooks and kept read permissions scoped to features actually in use.

Example short closing note for the lab case:

> New catalog-service Pod in namespace learning loads ConfigMap catalog-service. The initial demo.banner value was from-env because the Deployment declared DEMO_BANNER. After removing the variable in the deployment source and rolling out, the new Pod endpoint returns from-configmap-v1. No RBAC changes or Watcher additions were needed to resolve this override root cause.

The most important evidence is the chain from **Kubernetes object → Spring source → effective value → behavior on the exact Pod**. That chain identifies which Spring Cloud Kubernetes feature is actually needed and fixes the exact source causing the incident.

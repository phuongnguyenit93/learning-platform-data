# Handling Missing, Empty, or Malformed ConfigMaps

## Objectives and Scope

In the **ConfigMap** chapter of the **SPRING_CLOUD_KUBERNETES** module, a Spring application can only serve correctly when it receives complete and valid configuration. The mere existence of a ConfigMap in Kubernetes is not enough to guarantee that: the source might hold no data, contain a broken YAML string, or supply values that cannot be converted to the types the application needs.

This lesson shows how to classify errors, configure an appropriate failure policy, and recover configuration through a controlled test sequence. You will distinguish:

- No ConfigMap exists at the target name and namespace being queried.
- The ConfigMap exists, yet holds no useful data.
- The Kubernetes manifest is valid, yet the nested configuration content inside has syntax errors.
- The content parses cleanly, yet has missing keys, wrong types, or business constraint violations.

The primary example uses ConfigMaps via the Kubernetes API at startup. Secrets, DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher do not need to be enabled to handle these errors. In production deployments, enable only the Spring Cloud Kubernetes features that serve your application's actual needs.

## 1. Identify which layer the error belongs to

~~~mermaid
flowchart TD
    A[ConfigMap Manifest] --> B{Does Kubernetes accept the resource?}
    B -->|No| C[Fix outer YAML or resource schema]
    B -->|Yes| D{Can app find and read the source?}
    D -->|No| E[Check name, namespace, RBAC, and network path]
    D -->|Yes| F{Is recognizable configuration data present?}
    F -->|No| G[Check data, key names, and additional sources]
    F -->|Yes| H{Does content parse successfully?}
    H -->|No| I[Fix YAML or properties content syntax]
    H -->|Yes| J{Do binding and validation succeed?}
    J -->|No| K[Fix key, type, or value constraints]
    J -->|Yes| L[Confirm effective configuration and application readiness]
~~~

Each layer requires its own evidence. An error message at the end of startup often wraps multiple causes; read the `Caused by` chain and find the root error rather than looking only at the outermost exception name.

| Case | Can Kubernetes accept it? | Where the issue is typically detected |
| --- | --- | --- |
| Outer manifest YAML is malformed | No | Manifest parsing tool |
| `data` value type violates schema | No | Kubernetes resource validation or admission |
| Source with target name does not exist | No corresponding object | Kubelet or API loader, depending on integration path |
| `data: {}` | Yes | Loader returns empty data or app config validation step |
| `application.yaml` is an empty string | Yes | Parse step or post-parse check for useful data |
| Nested YAML has syntax errors | Possibly yes | Configuration parser inside the application |
| `page-size: "abc"` | Yes | Binding to numeric type |
| `page-size: 0` with minimum required 1 | Yes | Business validation |

Kubernetes treats both `data` and `binaryData` as optional fields. Successfully creating a ConfigMap does not mean the application received its required keys. See [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 2. Distinguish a missing ConfigMap from permission denied

Before editing content, confirm the exact name and namespace:

~~~powershell
kubectl -n cm-recovery-lab get configmap catalog-runtime
kubectl -n cm-recovery-lab get configmap catalog-runtime -o yaml
~~~

Three outcomes have different meanings:

- **NotFound:** no object exists at the queried name and namespace under that query path.
- **Forbidden:** the calling identity lacks permission to perform the operation; you cannot conclude from this that the source does not exist.
- **Object found:** proceed to inspect keys in `data` and actual contents.

Operator commands use the identity from kubeconfig, whereas the application inside the Pod typically uses a ServiceAccount. An operator being able to read a ConfigMap does not prove the application can read it.

With an account allowed to impersonate, you can verify corresponding permissions:

~~~powershell
kubectl auth can-i get configmaps -n cm-recovery-lab --as=system:serviceaccount:cm-recovery-lab:configmap-reader
kubectl auth can-i list configmaps -n cm-recovery-lab --as=system:serviceaccount:cm-recovery-lab:configmap-reader
~~~

Rely on the output only when the account running the command has impersonation permissions. Also cross-check the exact resource and verb denied in application logs.

The loading path also determines where errors surface:

| ConfigMap provisioning path | How a missing mandatory source may manifest |
| --- | --- |
| Volume or environment reference in PodSpec | Kubelet may fail to start the container |
| Spring Cloud Kubernetes reading via API | Container runs Java, yet source lookup or Spring initialization fails |
| Spring Boot importing a mounted file | Check both the mount step and Config Data location reading |

If a Pod reference is not marked optional and a mandatory source or key does not exist, the Pod may fail to start. Read Events to separate mount or environment setup failures from errors inside Spring. This rule is documented in [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/).

## 3. Three kinds of "empty" are not the same

### 3.1. ConfigMap with no entries in data

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
  namespace: cm-recovery-lab
data: {}
~~~

The resource exists, yet provides no business properties. Inspect the actual object currently stored on the API; an update operation that failed to remove old keys can make you think you tested empty data when it is not actually empty.

### 3.2. File entry present, yet file content is empty

~~~yaml
data:
  application.yaml: ""
~~~

Here a key exists, yet contains no useful configuration inside. A file containing only whitespace or comments also will not produce the properties the application needs. Processing details can differ by parser and version; the ultimate criterion remains whether required keys hold valid values.

### 3.3. Business key present, yet value is empty

~~~yaml
data:
  catalog.title: ""
  catalog.page-size: "25"
  catalog.config-revision: "lab-r1"
~~~

`catalog.title` exists, yet an empty string may be invalid for business logic. A whitespace-only string must also be checked if a non-blank title is required.

Checking "key exists" does not replace checking "value is acceptable." Likewise, a default value for a missing property does not automatically solve the case where the property is present but holds an empty string.

## 4. Two YAML layers and the limits of dry-run

The following example has a valid outer manifest, yet the string inside `application.yaml` is missing the closing bracket of a list:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
  namespace: cm-recovery-lab
data:
  application.yaml: |-
    catalog:
      title: "Catalog lab"
      page-size: [25
      config-revision: "lab-bad-yaml"
~~~

Kubernetes treats everything after `|-` as a string. It does not know that the application intends to parse that string as Spring YAML configuration. Thus, the resource may be accepted while the application fails when parsing the content.

If the manifest is saved in `catalog-runtime.yaml` in the practice environment:

~~~powershell
kubectl apply --dry-run=server -f catalog-runtime.yaml
~~~

This command validates the API's resource processing via dry-run; it does not substitute for parsing nested content with the application's actual library. Custom admission controllers may add their own checks, but you should not assume the standard ConfigMap schema validates inner configuration YAML.

Some easily confused mistakes:

- Wrong indentation can produce valid YAML that turns a key into a different property path.
- A typo like `catalog.page-szie` is simply another property, not necessarily a syntax error.
- The string `"abc"` is valid YAML; the error occurs when binding to a number.
- `.properties` syntax differs from YAML; a line without `=` is not necessarily a parser error.
- Renaming the file key does not guarantee the content is ignored. In the illustrative branch, a single entry ending in `.yaml`, `.yml`, or `.properties` can be processed as a configuration file even without being named `application`.

Entry recognition and processing logic is shown in [SourceDataEntriesProcessor — source tag v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SourceDataEntriesProcessor.java).

## 5. Configuring an application with an explicit policy

### 5.1. Version scope and dependencies

The example uses Java 17 or higher, Spring Boot matching the project's Spring Cloud BOM, and **Spring Cloud Kubernetes 3.3.x with Fabric8**. With other versions or implementations, verify missing-source behavior and exception handling for the exact version deployed.

Dependencies for the practice web application:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
~~~

The application uses Config Data import and does not simultaneously enable legacy bootstrap for the same feature. Use compatible dependency management instead of mixing individual versions manually.

### 5.2. Local policy before reading sources

~~~yaml
spring:
  application:
    name: configmap-recovery-demo
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: catalog-runtime
        namespace: cm-recovery-lab
        include-profile-specific-sources: false
        use-name-as-prefix: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false

logging:
  level:
    org.springframework.cloud.kubernetes: DEBUG
~~~

Keep source lookup configuration and failure policy where they can be read before the ConfigMap. Disable retry during the test run so content errors are clearly observed; retrying reads on the same corrupted data does not fix syntax on its own.

`fail-fast: true` causes source reading or processing errors to surface during startup per the loader's mechanism. The documentation describes this property at [ConfigMap PropertySource — 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

However, **fail-fast is not a complete check of existence and business content**. In the illustrative branch, there is a code path that returns empty data when a source is not found; not every missing ConfigMap case turns into a read exception. See [NamedSourceData — tag v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/NamedSourceData.java).

### 5.3. Valid baseline source

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
  namespace: cm-recovery-lab
data:
  application.yaml: |-
    catalog:
      title: "Catalog lab"
      page-size: 25
      config-revision: "lab-r1"
~~~

In this example, `page-size: 25` sits **inside the YAML string**, so it can carry a numeric type when parsed. If placing `catalog.page-size` directly under `data`, use a string value like `"25"` per the ConfigMap schema.

## 6. Blocking missing, blank, wrong-type, and out-of-range data

Declare a validated configuration type:

~~~java
package example.configrecovery;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "catalog")
public record CatalogProperties(
        @NotBlank String title,
        @NotNull @Min(1) @Max(200) Integer pageSize,
        @NotBlank String configRevision) {
}
~~~

Register the configuration type in the startup class:

~~~java
package example.configrecovery;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableConfigurationProperties(CatalogProperties.class)
public class ConfigRecoveryApplication {
    private static final Logger log =
            LoggerFactory.getLogger(ConfigRecoveryApplication.class);

    public static void main(String[] args) {
        SpringApplication.run(ConfigRecoveryApplication.class, args);
    }

    @Bean
    ApplicationRunner configurationMarker(CatalogProperties properties) {
        return args -> log.info(
                "CONFIG_BOUND revision={} title={} pageSize={}",
                properties.configRevision(), properties.title(),
                properties.pageSize());
    }
}
~~~

Constraints address each scenario:

| Data | Expected outcome |
| --- | --- |
| Missing `catalog.page-size` | `@NotNull` blocks missing mandatory value |
| `catalog.title` empty or whitespace-only | `@NotBlank` blocks contentless value |
| `page-size: "abc"` | Binding to `Integer` fails before range evaluation |
| `page-size: 0` or `201` | Range validation fails |
| All values present and valid | Bean is created; post-binding marker can be logged |

Using `Integer` in the example cleanly represents an absent value as `null`. If you use only `@Min` without `@NotNull` on a wrapper numeric field, a `null` value is not blocked by that constraint.

Spring Boot supports `@ConfigurationProperties` validation when the configuration type is registered and annotated with `@Validated` alongside a suitable validation implementation. See [Externalized Configuration — ConfigurationProperties Validation](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Expected success marker:

~~~text
CONFIG_BOUND revision=lab-r1 title=Catalog lab pageSize=25
~~~

This marker shows the bean was bound and checked against the constraints above. Continue confirming the application finishes starting up and the new Pod reaches readiness; a single log line does not represent overall application health.

## 7. Avoid letting fallbacks mask the test

Validation applies to configuration **after effective sources are merged**. If the same keys exist in environment variables, startup arguments, or other sources, a ConfigMap missing data can still leave valid values behind.

Before testing failures, make sure there are no overrides like `CATALOG_TITLE`, `CATALOG_PAGESIZE`, and `CATALOG_CONFIGREVISION`, and no default values for these three keys in the test run's local file.

Distinguish two policies:

| Configuration nature | Appropriate handling |
| --- | --- |
| Value required for correct operation | Require valid value and fail startup when unmet |
| Optional value with accepted default | Declare default explicitly and verify when source is absent |
| Value with environment-based fallback | Record environment, replacement source, and usage bounds |

Config Data `optional:` or `optional: true` on a Kubernetes reference only affects its respective loading path. It does not fix broken YAML and does not supply business values on its own. Also do not treat omitting `optional:` from `kubernetes:` as a complete check for every mandatory key.

If fail-fast is disabled and the loader ignores parse errors, local values may allow the application to keep running. Choose that path only when fallback is intentional, observable, and satisfies business requirements; do not use it as a way to hide a broken configuration.

## 8. Preparing the lab environment for verification

Assume the `cm-recovery-lab` namespace is already created, with a single-replica `configmap-recovery-demo` Deployment, Pod label `app=configmap-recovery-demo`, and an image containing the code and configuration above. The Deployment uses the `configmap-reader` ServiceAccount, authenticated to the API.

RBAC for the loading path in this example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: configmap-reader
  namespace: cm-recovery-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: cm-recovery-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: configmap-reader
  namespace: cm-recovery-lab
subjects:
  - kind: ServiceAccount
    name: configmap-reader
    namespace: cm-recovery-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: configmap-reader
~~~

With another implementation or reading mode, verify the actual API permissions. There is no need to grant Secret permissions or cluster-admin permissions to troubleshoot these ConfigMap content errors.

Start with a valid ConfigMap and confirm a successful startup. Do not enable Configuration Watcher or reload during the test sequence; each data sample is tested with a fresh Pod to avoid confusing old state.

### 8.1. Replace all data to avoid leftover keys

The commands below are for **PowerShell 7** in the lab environment. The function uses JSON Patch to set the entire `data` field of the test ConfigMap, even if that field does not yet exist:

~~~powershell
function Set-LabConfigData {
    param([Parameter(Mandatory)][AllowEmptyCollection()][hashtable]$ConfigData)

    $patchOperations = @(
        @{
            op = 'add'
            path = '/data'
            value = $ConfigData
        }
    )
    $patchJson = ConvertTo-Json -InputObject $patchOperations -Depth 10 -Compress

    kubectl -n cm-recovery-lab patch configmap catalog-runtime --type=json --patch $patchJson
    if ($LASTEXITCODE -ne 0) {
        throw 'Cannot update lab ConfigMap.'
    }
}

$goodYaml = @'
catalog:
  title: "Catalog lab"
  page-size: 25
  config-revision: "lab-r1"
'@
~~~

The ConfigMap must exist before calling the function. In JSON Patch, an `add` operation on an object member replaces that member's value if it already exists. Thus, here it replaces the entire `data` map rather than merging key by key with old data.

Do not use a merge patch `{"data":{}}` and assume old entries were deleted: merging an empty object can leave old contents intact. After every change, read back the resource. Differences between patch types are covered in [Update API Objects in Place Using kubectl patch](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/update-api-object-kubectl-patch/).

### 8.2. Observation workflow after each change

~~~powershell
kubectl -n cm-recovery-lab get configmap catalog-runtime -o yaml
kubectl -n cm-recovery-lab rollout restart deployment/configmap-recovery-demo
kubectl -n cm-recovery-lab get pods -l app=configmap-recovery-demo -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount'
~~~

Wait for the new Pod to be created and grab its exact Pod name from the output. Replace `POD_NAME` in the inspection commands with the actual name:

~~~powershell
kubectl -n cm-recovery-lab logs POD_NAME --timestamps --tail=300
kubectl -n cm-recovery-lab describe pod POD_NAME
~~~

If the container restarted and logs from the previous run are available:

~~~powershell
kubectl -n cm-recovery-lab logs POD_NAME --previous --timestamps --tail=300
~~~

With multiple containers, specify the application container with `-c`. Record the Pod UID, timestamp, and restart count so multiple startups are not mixed up.

`rollout status` can wait a long time or report failure when a test configuration is intentionally invalid. Collect logs from the new Pod rather than waiting for a failing rollout to succeed. An old Pod remaining Ready during a rolling update does not prove the new Pod accepted the configuration.

## 9. Test runs and recovery steps

### Run A — Valid baseline

~~~powershell
Set-LabConfigData -ConfigData @{ 'application.yaml' = $goodYaml }
~~~

Follow the startup and observation workflow above. Expect `CONFIG_BOUND revision=lab-r1`, right title and pageSize, and the application completing startup.

### Run B — Nonexistent source name

Keep the valid ConfigMap intact for recovery, while having the application look up a nonexistent name in the lab namespace:

~~~powershell
kubectl -n cm-recovery-lab get configmap catalog-runtime-missing
kubectl -n cm-recovery-lab set env deployment/configmap-recovery-demo SPRING_CLOUD_KUBERNETES_CONFIG_NAME=catalog-runtime-missing
~~~

The first command should confirm NotFound; if the resource already exists, the test condition is not set up properly. `set env` modifies the Pod template and triggers a new rollout, so no extra restart is needed solely to apply this override.

Expect the application to fail startup due to missing mandatory values. Depending on implementation, the error may come from the loader or from binding/validation after an empty source. Not every version is required to emit the exact same NotFound message in Java logs.

Restore the packaged configuration name:

~~~powershell
kubectl -n cm-recovery-lab set env deployment/configmap-recovery-demo SPRING_CLOUD_KUBERNETES_CONFIG_NAME-
~~~

Verify the recovery rollout before moving to the next data sample.

### Run C — ConfigMap with empty data

~~~powershell
Set-LabConfigData -ConfigData @{}
~~~

Read back the resource and create a new Pod. The resource still exists, yet `catalog.*` keys are not provided by this source. With fallbacks removed from the test, the application must fail mandatory configuration checks.

Kubernetes may omit displaying the `data` field when the map is empty; what to confirm is that no old entries remain. Do not merely check whether the resource exists.

### Run D — Empty configuration file

~~~powershell
Set-LabConfigData -ConfigData @{ 'application.yaml' = '' }
~~~

Observe the fresh load. Distinguish a parser rejecting the content in your running version from a parser returning an empty property set. In either case, the test must not be considered successful when mandatory values are missing.

### Run E — Malformed inner YAML syntax

~~~powershell
$badYaml = @'
catalog:
  title: "Catalog lab"
  page-size: [25
  config-revision: "lab-bad-yaml"
'@

Set-LabConfigData -ConfigData @{ 'application.yaml' = $badYaml }
~~~

The API can still accept the patch operation because the value is a string. When the new Pod loads the source, expect a parser error to be thrown under the fail-fast policy. No configuration bean success marker appears.

If the error message includes line or column numbers, determine whether it points to the nested YAML string or the outer manifest. The first line of the payload does not necessarily share the same line number as the resource manifest.

### Run F — Blank string in a required key

~~~powershell
$blankTitleYaml = @'
catalog:
  title: "   "
  page-size: 25
  config-revision: "lab-blank-title"
'@

Set-LabConfigData -ConfigData @{ 'application.yaml' = $blankTitleYaml }
~~~

The YAML is valid and the value can bind to String, yet `@NotBlank` must block a whitespace-only title. This is a validation error, not a YAML syntax error.

### Run G — Wrong type or out-of-range value

Example that cannot bind to a number:

~~~powershell
$wrongTypeYaml = @'
catalog:
  title: "Catalog lab"
  page-size: "abc"
  config-revision: "lab-wrong-type"
'@

Set-LabConfigData -ConfigData @{ 'application.yaml' = $wrongTypeYaml }
~~~

Expect a type conversion error when constructing `CatalogProperties`. To test range validation separately, replace the `page-size` value with `0` inside a valid YAML payload and use a different revision. Here parsing and conversion can succeed, yet the value violates `@Min(1)`.

To test a missing key independently, create a payload keeping title and revision while omitting `page-size`. Expect `@NotNull` to block the missing value; do not change multiple factors simultaneously if you want to pinpoint the exact cause.

### Run H — Recovering the valid baseline

~~~powershell
kubectl -n cm-recovery-lab set env deployment/configmap-recovery-demo SPRING_CLOUD_KUBERNETES_CONFIG_NAME-
Set-LabConfigData -ConfigData @{ 'application.yaml' = $goodYaml }
kubectl -n cm-recovery-lab get configmap catalog-runtime -o yaml
kubectl -n cm-recovery-lab rollout restart deployment/configmap-recovery-demo
kubectl -n cm-recovery-lab rollout status deployment/configmap-recovery-demo
~~~

Check the new Pod and logs showing revision `lab-r1`. The outcomes above are **expected test outcomes**, not measurements pre-executed inside a cluster.

## 10. Reading results and fixing the right root cause

| Observation | Meaning to check | Remediation |
| --- | --- | --- |
| No Java logs; Events report missing ConfigMap or key | Container may be blocked from starting by mandatory Pod reference | Create the right source/key or fix the reference; evaluate whether optionality fits |
| Logs show Forbidden | Permission or identity error | Fix ServiceAccount/RoleBinding and exact API verbs |
| Source exists, yet properties are missing | Empty data, wrong key, profile, prefix, or source not processed as expected | Re-read payload, verify source selection config and property names |
| YAML scanner/parser error | Selected content cannot be parsed | Fix payload with valid syntax; keep fail-fast for mandatory data |
| Conversion or binding error | Value does not match target type | Fix data type or configuration model per defined contract |
| Constraint violation | Data binds, yet violates constraints | Fix value within business limits |
| Still seeing old values after editing | Process has not reloaded or is reading another source | Check new Pod, revision, overrides, and config update path |
| Deployment still serves despite new Pod failing | Old replica may still be running | Inspect individual Pods, ReplicaSets, and revisions, not just overall service status |

For deterministic errors like broken YAML or wrong property names, fix the source or restore a known-good configuration. Retries and restarts only repeat failing reads if the underlying data remains broken.

For transient API connection errors, bounded retries may be appropriate, but that is a separate policy from accepting empty configuration. Keep mandatory-value checks enabled even when retries are enabled.

If using immutable ConfigMaps (`immutable: true`), do not use the data-patching workflow from this lab. Create a new versioned resource and update references through the appropriate deployment workflow instead of trying to mutate locked data.

## 11. After fixing the source, confirm all replicas use the right configuration

Successfully updating the ConfigMap object does not mean all Spring processes are already using the new data. This startup API-loading exercise requires fresh Pods or an explicitly designed refresh mechanism.

If using volumes, projected data may update after some delay, yet Spring does not automatically rebind every bean just because a file changed. If using container environment variables, existing values also do not automatically update when the ConfigMap changes. Account for these limits of each provisioning path before concluding a fix had no effect.

Configuration Watcher can participate in a notification and refresh workflow once the application is configured appropriately. It does not replace parsers, validation, or starting a context that never succeeded. Do not widen permissions or enable extra features just to mask an initial configuration error.

When confirming recovery, record for each replica:

- Pod name and UID, application image/version, startup timestamp.
- Selected configuration source along with namespace and effective revision.
- Non-sensitive verification values bound successfully.
- Ready status from the application's health checks.
- Absence of temporary overrides or broken test payloads from earlier runs.

A revision inside the payload is an observation aid, not proof of origin on its own if the same property can be overridden. Combine it with reviewing deployment config and actual source data.

## 12. Completion criteria

You have mastered this topic when you can demonstrate:

1. Clearly distinguishing missing source, permission denied, empty data, and empty values as separate situations.
2. Separating a valid Kubernetes manifest from parseable inner configuration content.
3. Catching missing keys, blank strings, wrong types, and out-of-range values at the appropriate layer.
4. Explaining why fail-fast and optionality do not replace business validation.
5. Reading the exact logs and Events of a failing run without confusing them with an old Pod or another restart.
6. Restoring a valid source and confirming effective configuration on the serving replicas.

A sound workflow ends with proof that the application is running with accurate and complete configuration, not merely that the ConfigMap was saved in Kubernetes.

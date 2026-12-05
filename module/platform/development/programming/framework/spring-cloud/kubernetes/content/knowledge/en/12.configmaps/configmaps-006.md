# Selecting ConfigMaps by Label When Supported

## Objectives and Scope

In the **ConfigMap** chapter of the **SPRING_CLOUD_KUBERNETES** module, label-based source selection lets a Spring application pull a group of configurations without hardcoding each ConfigMap name. For example, a catalog application in the dev environment can read both UI settings and pagination limits belonging to the same runtime group.

A key condition is that the Spring Cloud Kubernetes version, client implementation, and loading path in use must support this selection mode. Having label selectors in Kubernetes does not mean every integration library provides the same configuration syntax.

After this lesson, you will be able to:

- Verify support conditions before using label selectors.
- Declare labels on ConfigMaps and selection criteria in the application.
- Verify selected sources, excluded sources, and actual values entering the Spring Environment.
- Handle empty match sets, duplicate keys, additional named sources, and RBAC permissions.
- Distinguish startup configuration selection from change tracking with Configuration Watcher.

This practice lesson only requires loading ConfigMaps via the Kubernetes API. Secrets, DiscoveryClient, and Spring Cloud LoadBalancer serve other needs of the module; there is no need to enable them to select ConfigMaps by label.

## 1. Labels select a set of resources

A ConfigMap can carry the following labels:

~~~yaml
metadata:
  name: catalog-core-dev
  labels:
    app: catalog
    environment: dev
    config-set: runtime
~~~

The corresponding selector in this lesson is:

~~~text
app=catalog,environment=dev,config-set=runtime
~~~

Conditions combine with **AND**: a resource must have all three key-value pairs. Resources carrying additional labels can still match. Labels live in `metadata.labels` on the ConfigMap itself; attaching the same labels to a Pod does not automatically select the ConfigMap.

Labels do not enforce uniqueness. A selector can match zero, one, or multiple resources in the queried namespace. General Kubernetes rules are covered in [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

In the illustrative Spring Cloud Kubernetes configuration, `labels` is a map of equality pairs. Do not treat it as a place to enter arbitrary Kubernetes selector expressions, such as `in`, `notin`, or `matchExpressions`, unless your library version documents that capability.

~~~mermaid
flowchart LR
    A[Spring Application] --> B[ConfigMap Loader]
    B --> C[Namespace cm-label-lab]
    C --> D{Matches all labels?}
    D -->|Yes| E[Read and merge data]
    D -->|No| F[Excluded from label-selected set]
    E --> G[Spring Environment]
    G --> H[Bind and validate application values]
~~~

Exclusion from the label set does not guarantee a resource cannot be loaded via another path, such as an explicitly declared named source.

## 2. Verify support before writing configuration

Record four details of the deployed application:

| Detail | What to verify |
| --- | --- |
| Version | Actual Spring Cloud Kubernetes branch and Spring Cloud BOM in use |
| Implementation | Fabric8, Kubernetes Java Client, or another integration path |
| Loading method | Config Data import, legacy bootstrap, or mounted files |
| Properties | Does that version support `config.sources[].labels` and related options? |

The examples below use **Spring Cloud Kubernetes 3.3.x with Fabric8 and Config Data import**. This is an illustrative baseline with documented support for label-based ConfigMap lookup, not a requirement to upgrade or downgrade every application. See [ConfigMap PropertySource — version 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

For other branches, consult the documentation for your exact version and test with a trial ConfigMap carrying a distinct marker key. An application still starting after adding an unfamiliar property does not prove that property is supported or applied.

If the current loading method only reads mounted files, a labels map under Kubernetes API settings will not change the mounted files. When support is unconfirmed, use a named ConfigMap list as shown at the end of this lesson.

## 3. Preparing a dataset with both matched and excluded cases

Assume the practice namespace `cm-label-lab` exists. Create the following four ConfigMaps in that namespace. All data consists of illustrative values containing no credentials.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-core-dev
  namespace: cm-label-lab
  labels:
    app: catalog
    environment: dev
    config-set: runtime
    component: core
data:
  catalog.title: "Catalog DEV"
  lab.probe.core: "core-dev-v1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-limits-dev
  namespace: cm-label-lab
  labels:
    app: catalog
    environment: dev
    config-set: runtime
    component: limits
data:
  catalog.page-size: "25"
  lab.probe.limits: "limits-dev-v1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-core-prod
  namespace: cm-label-lab
  labels:
    app: catalog
    environment: prod
    config-set: runtime
data:
  lab.probe.prod: "prod-must-not-load"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-core-dev
  namespace: cm-label-lab
  labels:
    app: billing
    environment: dev
    config-set: runtime
data:
  lab.probe.foreign: "billing-must-not-load"
~~~

Expected result set:

| ConfigMap | Matches selector? | Reason |
| --- | --- | --- |
| `catalog-core-dev` | Yes | Has app, environment, and config-set |
| `catalog-limits-dev` | Yes | Matches all three conditions; extra component label does not break match |
| `catalog-core-prod` | No | Environment is prod |
| `billing-core-dev` | No | App is billing |

The two matching ConfigMaps use distinct business keys so the test does not depend on override ordering. Each source has its own marker key; excluded sources also have distinct keys to detect unexpectedly broad loading.

In the lab namespace, do not create a ConfigMap named `label-config-demo`, which is the application name used in the next section. This helps control the default name-based lookup path explained below.

## 4. Configuring the application to read by label

### 4.1. Dependencies and import

A standard Spring Boot web project with a startup class, using dependency management compatible with the chosen Spring Cloud Kubernetes branch. Maven example:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
~~~

Choose one implementation for this feature; do not add both client starters simultaneously just to look up ConfigMaps by label.

Declare in the application's local configuration, such as `application.yaml` packaged with the application:

~~~yaml
spring:
  application:
    name: label-config-demo
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        namespace: cm-label-lab
        fail-fast: true
        include-profile-specific-sources: false
        use-name-as-prefix: false
        retry:
          enabled: false
        sources:
          - labels:
              app: catalog
              environment: dev
              config-set: runtime
      secrets:
        enabled: false
      discovery:
        enabled: false

logging:
  level:
    org.springframework.cloud.kubernetes: DEBUG
~~~

Settings specifying namespace, selector, and error handling must be available before reading ConfigMaps. Do not place them solely inside the target source itself.

This lesson uses Config Data and does not also enable legacy bootstrap for the same feature. These two loading mechanisms should be chosen explicitly according to [Kubernetes PropertySource implementations — 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

Setting `include-profile-specific-sources: false` in the example isolates the label-selection path on the illustrative branch. If using another version, verify support for this option on label sources; do not assume every branch behaves identically. Also, the `environment: dev` label does not automatically activate the `dev` Spring profile.

### 4.2. Controlling additional loading paths

Do not assume adding `labels` always eliminates every name-based lookup. In Spring Cloud Kubernetes 3.3.3, the source normalization step can produce both a name-based source, using the default name from the application, and a label-based source. This behavior is visible in [ConfigMapConfigProperties at tag v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigMapConfigProperties.java).

Therefore, for this test run:

- Declare only one `sources` element containing the labels to test.
- Ensure no ConfigMap named `label-config-demo` supplies data via the default name.
- Do not declare other mounted or imported sources containing the test's `catalog.*` and `lab.probe.*` keys.
- Do not supply the same values via environment variables or higher-priority arguments.

If logs show a name-based source was attempted but empty, that differs from an out-of-selector ConfigMap whose data was loaded. Compare the actual source names and values rather than demanding that logs never mention the application name.

When a configuration has both `name` and `labels`, check how that version normalizes the two fields. Do not assume they form an `name equals X AND matches labels` condition; they can produce additional sources.

## 5. Granting permissions scoped to the namespace

The application needs to authenticate with the Kubernetes API and have permission to read ConfigMaps. With the Fabric8 3.3 reading path in this lesson, data can be fetched at the namespace level and filtered; `list` permission must therefore be considered alongside `get`.

Illustrative RBAC for the practice namespace:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: label-config-reader
  namespace: cm-label-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: label-config-reader
  namespace: cm-label-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: label-config-reader
  namespace: cm-label-lab
subjects:
  - kind: ServiceAccount
    name: label-config-reader
    namespace: cm-label-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: label-config-reader
~~~

The practice Deployment must use `serviceAccountName: label-config-reader`. Add `watch` permission only when a feature is actually enabled and requires it; a startup-only loading test does not need to become a watcher deployment exercise.

If the operator account has impersonation permission, test:

~~~powershell
kubectl auth can-i list configmaps -n cm-label-lab --as=system:serviceaccount:cm-label-lab:label-config-reader
kubectl auth can-i get configmaps -n cm-label-lab --as=system:serviceaccount:cm-label-lab:label-config-reader
~~~

The expected output is `yes`. If the command is rejected on impersonation, verify using a sufficiently privileged account; that rejection is not yet a conclusion about the application's permissions.

**Labels are data-selection criteria, not authorization boundaries.** The Role above allows reading ConfigMaps in the namespace according to the granted verbs. Having the application select only `app=catalog` does not revoke the ServiceAccount's ability to read billing's ConfigMaps in that namespace. Use namespaces and RBAC to organize appropriate boundaries; RBAC rules are documented at [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Permission to edit labels must also be governed: changing a label can cause a ConfigMap to join the configuration set read by the application on its next load.

## 6. Verifying in the Spring Environment

Inside a package scanned by the Spring Boot application, add a verification class dedicated to the lab:

~~~java
package example.labels;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class LabelSelectionProbe implements ApplicationRunner {
    private static final Logger log =
            LoggerFactory.getLogger(LabelSelectionProbe.class);

    private final Environment environment;

    public LabelSelectionProbe(Environment environment) {
        this.environment = environment;
    }

    @Override
    public void run(ApplicationArguments args) {
        String title = environment.getRequiredProperty("catalog.title");
        Integer pageSize = environment.getRequiredProperty(
                "catalog.page-size", Integer.class);
        String core = environment.getRequiredProperty("lab.probe.core");
        String limits = environment.getRequiredProperty("lab.probe.limits");
        boolean prodPresent = environment.containsProperty("lab.probe.prod");
        boolean foreignPresent =
                environment.containsProperty("lab.probe.foreign");

        if (!"Catalog DEV".equals(title) || pageSize != 25
                || !"core-dev-v1".equals(core)
                || !"limits-dev-v1".equals(limits)) {
            throw new IllegalStateException(
                    "Configuration values do not match the lab dataset.");
        }
        if (prodPresent || foreignPresent) {
            throw new IllegalStateException(
                    "Detected marker key from a source that should have been excluded.");
        }

        log.info("LABEL_SELECTION_OK title={} pageSize={} core={} limits={} "
                        + "prodPresent={} foreignPresent={}",
                title, pageSize, core, limits, prodPresent, foreignPresent);
    }
}
~~~

Expected log output:

~~~text
LABEL_SELECTION_OK title=Catalog DEV pageSize=25 core=core-dev-v1 limits=limits-dev-v1 prodPresent=false foreignPresent=false
~~~

This is illustrative output, not a log already captured from a cluster run. The class above intentionally asserts against the lab dataset so a wrong selection is not treated as success. In real application code, model configuration with `@ConfigurationProperties` and validate appropriate business constraints.

Marker keys help verify results in a source-controlled environment. They are not absolute proof of origin if the same keys are also set in environment variables, local files, or other imports. Combine this result with the ConfigMap listing and loaded-source logs.

An application starting up or a Running Pod is not enough to prove the right resource set was selected. You need to observe both indicators: values from both expected sources are present, and marker values from both excluded sources are absent.

## 7. Cross-checking results across three layers

### 7.1. Kubernetes layer: which resources match the selector?

In the lab environment's PowerShell terminal:

~~~powershell
$labelSelector = 'app=catalog,environment=dev,config-set=runtime'
kubectl -n cm-label-lab get configmaps -l $labelSelector --show-labels
kubectl -n cm-label-lab get configmaps -l $labelSelector -o name
~~~

Expect strictly:

~~~text
configmap/catalog-core-dev
configmap/catalog-limits-dev
~~~

Display order is not configuration precedence order. If the output differs, fix the namespace or labels before investigating Spring binding.

`kubectl` commands typically use the operator's identity. They show what the selector matches under that identity's permissions, not whether the application's ServiceAccount has permissions or whether the client applied the same criteria.

### 7.2. Loader layer: which sources did the application read?

Assuming a Deployment named `label-config-demo`, one replica, Pod label `app=label-config-demo`, and an image containing the code and configuration above:

~~~powershell
kubectl -n cm-label-lab rollout status deployment/label-config-demo
kubectl -n cm-label-lab get pods -l app=label-config-demo -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount'
~~~

Pick the new Pod and replace `POD_NAME`:

~~~powershell
kubectl -n cm-label-lab logs POD_NAME --timestamps --tail=300
~~~

Cross-check the namespace, the names of the two expected ConfigMaps, and any API errors. Debug message wording depends on the version; do not require every version to print the exact same string. A log entry about listing or caching a resource also does not automatically mean all of that resource's data entered Environment.

If the container restarted, add `--previous` to view the prior run while logs are still retained. With multiple containers, select the application container with `-c`.

### 7.3. Application layer: which values are actually used?

Locate `LABEL_SELECTION_OK` in the right container run. Verify the values and confirm no startup errors occurred afterward. If the application has a readiness probe, wait for the new Pod to become Ready according to the deployment workflow.

Minimum evidence checklist:

| Layer | Evidence |
| --- | --- |
| Kubernetes | Two ConfigMap names matching the selector in the right namespace |
| Loader | Expected sources processed, no overlooked permission or connection errors |
| Environment | Two positive markers with right values, two negative markers absent |
| Deployment run | Pod UID, application image/version, timestamp, and container run |

## 8. Testing removing a source from the set by changing a label

Perform this only on lab data. First remove the environment label from the limits ConfigMap:

~~~powershell
kubectl -n cm-label-lab label configmap catalog-limits-dev environment-
kubectl -n cm-label-lab get configmaps -l 'app=catalog,environment=dev,config-set=runtime' -o name
~~~

Expect the selector to return only `catalog-core-dev`. Missing one condition causes `catalog-limits-dev` not to match, even though app and config-set remain intact.

This test run does not enable reload. To observe a fresh load:

~~~powershell
kubectl -n cm-label-lab rollout restart deployment/label-config-demo
~~~

The new Pod must be checked via logs. With the lesson's probe class and controlled extra loading paths, this startup must fail due to missing `catalog.page-size` or `lab.probe.limits`. Do not use success logs from an old Pod to judge the new Pod. A rolling update can keep the old Pod serving when the new version fails to start.

Restore the label and reload:

~~~powershell
kubectl -n cm-label-lab label configmap catalog-limits-dev environment=dev --overwrite
kubectl -n cm-label-lab get configmaps -l 'app=catalog,environment=dev,config-set=runtime' -o name
kubectl -n cm-label-lab rollout restart deployment/label-config-demo
kubectl -n cm-label-lab rollout status deployment/label-config-demo
~~~

Check the new Pod's logs and success marker again. The commands above are practice instructions and do not require enabling dynamic reload mechanisms just to complete the lesson.

## 9. When multiple ConfigMaps match together

### 9.1. A selector does not elect a single winning ConfigMap

Multiple matching sources can all contribute data. If they contain the same property, the final value depends on how the library processes sources and the effective precedence order.

Do not infer override order from:

- Which ConfigMap name appears first in `kubectl get` output.
- Names suffixed with `latest`, newer creation timestamps, or larger `resourceVersion`.
- Property source name strings sorted for display.

In the illustrative implementation, label filtering evaluates key-value pairs and processes data from multiple sources; details are in [ConfigUtils — official source branch 3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/3.3.x/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigUtils.java). Do not build business design around an order that has not been verified for the version in use.

A verifiable way to organize them is to give ConfigMaps in the same group non-overlapping keys, like `catalog.title` and `catalog.page-size` in this lesson.

### 9.2. Prefixes can help separate key groups

If your version supports `explicit-prefix` or `use-name-as-prefix`, those options change property names after loading. They do not restrict the selector to matching only one resource.

Example of a separate source group with a fixed prefix:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        namespace: cm-label-lab
        sources:
          - labels:
              app: catalog
              environment: dev
              config-set: runtime
            explicit-prefix: selected
~~~

With prefixing supported in the illustrative branch, the `catalog.title` key enters the application as `selected.catalog.title`; property-reading code must change accordingly. This is a separate variant—do not mix it into the test run reading unprefixed keys.

A shared prefix for a group still does not resolve two ConfigMaps contributing `catalog.title` to that same group. When using a prefix derived from source names and a selector matching multiple ConfigMaps, verify exactly how your library version constructs key names; do not assume every implementation creates a separate property namespace per ConfigMap.

### 9.3. Empty match sets must be checked explicitly

Matching zero sources can be handled as an empty dataset rather than an API error. Therefore, `fail-fast: true` does not replace verifying that mandatory business data is present.

This lesson uses `getRequiredProperty` and markers to catch missing-data scenarios. In production applications, use binding/validation and monitor the effective configuration. Do not treat an empty labels map as a reliable way to express "select nothing"; semantics when criteria are empty depend on the library's processing path.

## 10. Label keys containing dots and slashes

Kubernetes labels commonly use domain-prefixed keys, such as `app.kubernetes.io/name`. When the map is bound by Spring Boot, special characters must be preserved.

On the ConfigMap, declare normal Kubernetes keys:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: catalog
    config.example.com/environment: dev
~~~

In the application configuration bound to a map, use bracket notation when preserving keys containing `/`:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        sources:
          - labels:
              "[app.kubernetes.io/name]": "catalog"
              "[config.example.com/environment]": "dev"
~~~

Square brackets in the second snippet serve Spring binding; they are not part of the label name on the ConfigMap. Rules for preserving map keys are described under Binding Maps in [Spring Boot Externalized Configuration — 3.5](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

This variant changes the criteria set compared to the three simple labels of the main test run. Update both the ConfigMap manifests and the selector and re-verify; do not change only one side.

Label values should be written as strings, especially values like `"true"` or numeric strings. When a selector fails to match despite looking nearly identical, verify the exact key, value, namespace, and bound map.

## 11. Selecting sources differs from watching changes

| Mechanism | Role |
| --- | --- |
| `spring.cloud.kubernetes.config.sources[].labels` | Criteria for finding ConfigMaps for supported configuration loaders |
| Configuration Watcher labels | Conditions for watching or broadcasting change notifications per watcher config |
| Service label selector | Finds target Pods for network traffic |
| Labels on a Pod | Pod metadata; does not automatically become ConfigMap lookup criteria |

For example, the `spring.cloud.kubernetes.config: "true"` label plays a role in the 3.3 branch's Configuration Watcher mechanism. It does not automatically make every application load that ConfigMap into Environment. Similarly, adding `environment: dev` to a ConfigMap does not automatically refresh beans inside a running process. See [Spring Cloud Kubernetes Configuration Watcher — 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

To enable dynamic updates, you must design change detection, target application identification, the refresh/restart path, and how beans apply new values. In this lesson, starting a new Pod provides a clear loading milestone to verify the selector first.

When multiple ConfigMaps form a configuration bundle, editing labels or updating individual resources also does not create an atomic multi-resource update transaction. If synchronized versions are required, you can add a revision label to the selection criteria and manage the bundle lifecycle through release processes. You still need to control extra loading paths and verify effective values on each application replica.

## 12. Fallback option when label selection is not supported

If the current implementation or version has not confirmed support, use supported name-based sources:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        namespace: cm-label-lab
        include-profile-specific-sources: false
        use-name-as-prefix: false
        sources:
          - name: catalog-core-dev
          - name: catalog-limits-dev
~~~

This is an **alternative configuration** to the label-selecting sources section. Remove label criteria at both the default level and per-source level if they are no longer the intended policy. Do not leave both configurations side by side and assume the library automatically picks one.

You can still keep labels on resources for management and querying with `kubectl`. Applying labels is Kubernetes metadata, whereas reading by label is a capability that must be implemented by the loader.

Name-based selection suits cases where you want to explicitly declare input resources or need a fixed source set. Label-based selection suits organizing sources into groups with stable conventions and verifying the matched set. Base your decision on verified behavior of the version used in deployment.

## 13. Quick triage and completion criteria

| Symptom | Check first |
| --- | --- |
| `kubectl` finds no sources | Namespace, labels on the ConfigMap itself, one missing AND condition |
| `kubectl` sees sources, but app lacks values | Library support, API loading path, bound map, ServiceAccount permissions |
| Unexpected extra sources loaded | Overly broad selector, default named source, other sources, or profile-specific source |
| Final value differs from ConfigMap data | Duplicate property, prefix, or higher-priority source |
| Added label, but running process unchanged | Current mechanism only loads at startup; check refresh/restart design |
| Added labels config and app reports no error | Property may not be consumed yet; use markers to prove support |
| Missing source, yet startup still succeeds | Fallback or missing required-key check; inspect validation |
| Forbidden error occurs | Check ServiceAccount, RoleBinding, and exact API verbs; fixing labels will not fix RBAC |

A practice run is complete when you have documented:

1. The version, implementation, and loading method supporting the feature in use.
2. The namespace and exact label pairs bound into the application.
3. The expected matching resource list and excluded sources.
4. That name-based, profile-based, or additional import lookup paths are controlled.
5. That values from both expected sources are present and negative markers are absent in the exact application run.
6. That removing and restoring a label changes the source set on a fresh load as expected.
7. Rules for handling empty sources and duplicate properties clear enough for operations.

The outcome to prove is that the application received the right configuration set under a supported policy, with appropriate permissions and verifiable data. From there, decide whether to add Configuration Watcher or keep loading configuration per deployment rollout.

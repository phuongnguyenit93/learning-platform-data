# Selecting ConfigMaps and Secrets to Watch Using Metadata

In the **Configuration Watcher** chapter of the **SPRING_CLOUD_KUBERNETES** module, metadata is the contract that tells the controller which configuration sources to process and which applications to notify. If this contract is missing or misplaced, a ConfigMap may have changed while applications keep old configuration; conversely, a small change can unexpectedly refresh many services.

This lesson uses the `order-service` example in the `commerce-staging` namespace. The `order-runtime` ConfigMap provides runtime configuration; the `order-partner-credentials` Secret provides credentials for a partner connection. The watcher should only process sources intentionally included in the watch scope.

The custom selector examples and advanced target selection annotations are scoped to **Configuration Watcher 5.0.5**. A dedicated section compares filtering in the 3.3 branch documentation. Do not mix properties from the two branches just because their names look similar.

## 1. Separating Source Selection From Target Application Selection

An update passes through different questions:

```mermaid
flowchart LR
    A["Source in watched namespace"] --> B["Resource type watching enabled?"]
    B --> C["Source metadata matches condition?"]
    C --> D["Determine target application to notify"]
    D --> E["Discovery finds instances?"]
    E --> F["Send refresh signal"]
    F --> G["Application reloads and applies"]
```

Three layers must be distinguished right from the start:

| Layer | Question | Example |
| --- | --- | --- |
| Observation scope | Which namespaces and resource types does the watcher look at? | ConfigMaps in `commerce-staging`; whether Secrets are enabled |
| Source metadata | Is this ConfigMap or Secret selected for processing? | Label `spring.cloud.kubernetes.config: "true"` |
| Routing metadata | Which application should be notified for the selected source? | Annotation `spring.cloud.kubernetes.configmap.apps: "order-service"` |

A source selection label is not a Pod selector. An application selection annotation is not an instruction for the application to automatically mount or import that source.

For example, `order-runtime` may be selected properly and the Watcher may send a refresh to `order-service`, yet the application remains unchanged if it has not been configured to read the `order-runtime` ConfigMap. Both the source–consumer relationship and source metadata must be verified.

## 2. Roles of Name, Namespace, Labels, and Annotations

| Metadata | Role in This Lesson | What Does Not Happen Automatically |
| --- | --- | --- |
| `metadata.namespace` | Identifies where the source resides | Does not expand the watcher's observation scope or permissions |
| `metadata.name` | Source identifier; can serve as the default target name when no application annotation exists | Does not change `spring.application.name` |
| `metadata.labels` | Selects groups of sources or objects via small, structured conditions | Does not turn data into Spring properties |
| `metadata.annotations` | Holds routing or descriptive info understood by a specific consumer | Arbitrary annotations have no effect on the Watcher |
| `data` or `stringData` | Contains configuration content or secrets | Does not replace labels or annotations on metadata |

Kubernetes uses labels and selectors to identify sets of objects; multiple selector conditions are combined per selector requirements. Annotations suit descriptive info or data for tooling, not label selection mechanisms. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/), [Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/)

Values in labels and annotations must be represented as strings in manifests:

```yaml
metadata:
  labels:
    spring.cloud.kubernetes.config: "true"
```

Using `"true"` avoids YAML converting it to a boolean where the API expects a string. Do not treat `"True"`, `"TRUE"`, and `"true"` as equivalent in an exact string-matching selector.

Exact keys also matter. The ConfigMap label uses the segment `config`, whereas the ConfigMap application annotation uses `configmap`. Close approximations may yield valid Kubernetes metadata that the Watcher does not understand.

## 3. Basic Opt-In Labels

Per the Watcher 5.0 branch documentation, ConfigMaps are selected with the label `spring.cloud.kubernetes.config: "true"`; Secrets are not watched by default and must be enabled separately, then selected with `spring.cloud.kubernetes.secret: "true"`. [Configuration Watcher 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/spring-cloud-kubernetes-configuration-watcher.html)

Key set to remember:

| Source Type | Opt-In Label | Name-Based Target Annotation |
| --- | --- | --- |
| ConfigMap | `spring.cloud.kubernetes.config: "true"` | `spring.cloud.kubernetes.configmap.apps` |
| Secret | `spring.cloud.kubernetes.secret: "true"` | `spring.cloud.kubernetes.secret.apps` |

Minimal example when the source name matches the target service name:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-service
  namespace: commerce-staging
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.yaml: |
    order:
      config-revision: r1
      partner:
        connect-timeout: 2s
```

The metadata above is placed **directly on the ConfigMap**. Attaching the same label to a Deployment, Service, or Pod does not select the ConfigMap.

When no target application is specified by name and no alternative targeting mechanism is chosen, the source name is the Watcher's default target name. Thus, the minimal sample only works when discovery finds a service named `order-service`. It does not prove the application has imported the configuration content. [Default target resolution in KubernetesSourceProvider v5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/KubernetesSourceProvider.java)

With naming conventions that include purpose suffixes like `order-runtime`, declare the target explicitly rather than expecting the Watcher to strip the suffix.

## 4. ConfigMap With a Distinct Name and Explicit Target Application

The running example uses a ConfigMap whose name differs from the application name:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-runtime
  namespace: commerce-staging
  labels:
    spring.cloud.kubernetes.config: "true"
    config.example.com/watch-scope: "orders"
    app.kubernetes.io/part-of: "commerce"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "order-service"
    config.example.com/change-id: "cfg-2026-11-24-01"
data:
  application.yaml: |
    order:
      config-revision: r1
      partner:
        connect-timeout: 2s
```

Each piece has a distinct responsibility:

| Key or Value | Meaning |
| --- | --- |
| `order-runtime` | Configuration source name |
| `spring.cloud.kubernetes.config` | Opt-in label recognized by the Watcher |
| `config.example.com/watch-scope` | Project-specific convention label; filters only when the Watcher policy uses it |
| `spring.cloud.kubernetes.configmap.apps` | Notification target by service name |
| `config.example.com/change-id` | Project traceability metadata; the Watcher does not treat it as a business revision |
| `order.config-revision` | Application-defined property to observe applied configuration |

The `*.apps` annotation accepts a comma-separated string of names, not a YAML array, URL, or list of Pod names. Do not use `order-service:8080` or `https://...` as a target application name here.

In Kubernetes DiscoveryClient, the service name is returned from the Service's `metadata.name`. When designing the example, align both the Service and `spring.application.name` to `order-service` for operational clarity, but do not assume the two values synchronize automatically. [Service IDs in DiscoveryClient 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/discovery-client.html)

### The Consumer Must Read the Right Source

An API-based ConfigMap loading snippet on the target application might look like:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: commerce-staging
        sources:
          - name: order-runtime
      secrets:
        enabled: false
```

This is configuration for the **target application**, assuming a compatible Kubernetes Config Data dependency is present. It differs from the **Watcher** runtime policy shown later.

If the application uses mounted files, declare the volume and file import instead of the API loading path. Do not add multiple loading paths simultaneously just to mask a wrong reference.

The Watcher sends an update signal, not the entire ConfigMap content directly into business beans. The application still needs a reload path and refresh-capable consumers.

## 5. Secrets: Opt-In, Enabling the Feature, and Granting Permissions Are Separate Steps

A Secret with correct metadata is insufficient if the controller does not create a Secret watcher or lacks permission to read that resource type.

The sample below uses dummy credentials for a practice environment only:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: order-partner-credentials
  namespace: commerce-staging
  labels:
    spring.cloud.kubernetes.secret: "true"
    config.example.com/watch-scope: "orders"
  annotations:
    spring.cloud.kubernetes.secret.apps: "order-service"
    config.example.com/change-id: "credential-lab-01"
type: Opaque
stringData:
  order.partner.username: "lab-user"
  order.partner.password: "REPLACE_WITH_TEST_CREDENTIAL"
```

The annotation key for Secrets is `spring.cloud.kubernetes.secret.apps`, not the ConfigMap key. The source code uses two distinct source types with their respective keys. [ConfigMapKubernetesSource v5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/ConfigMapKubernetesSource.java), [SecretKubernetesSource v5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/SecretKubernetesSource.java)

In this example, the consumer must be configured to read the Secret separately, via mount or API per the chosen design. The consumer snippet above has the Secrets PropertySource disabled; adding metadata to the Secret does not re-enable that loader.

To watch Secrets in the illustrative policy below, explicitly enable both related properties:

```properties
spring.cloud.kubernetes.secrets.enabled=true
spring.cloud.kubernetes.reload.monitoring-secrets=true
```

The 5.0 branch documentation describes the `SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED=TRUE` switch; the example also includes the explicit monitoring flag to convey watching intent. These values must take effect in the **Watcher process**, not only in `order-service`.

If secrets are loaded as environment variables at container startup, refresh does not modify that process's environment variables. If credentials have already been used to build a connection pool or HTTP client, design an appropriate rotation or resource recreation mechanism.

Never store credentials, tokens, or URLs containing authentication info inside labels, annotations, or resource names. Metadata is for selection and traceability, not secret storage.

## 6. Narrowing the Source Set With Watcher 5.0.5 Selectors

The standard opt-in label may not be enough when a namespace contains multiple configuration groups. For instance, a controller responsible for the orders group should only process sources matching:

```text
spring.cloud.kubernetes.config=true
AND
config.example.com/watch-scope=orders
```

For Secrets, the corresponding source-type condition is `spring.cloud.kubernetes.secret=true`, in addition to the group condition and the Secret watching switch.

An illustrative policy for the Watcher process:

```yaml
spring:
  cloud:
    kubernetes:
      reload:
        namespaces:
          - commerce-staging
        monitoring-config-maps: true
        monitoring-secrets: false
        enable-reload-filtering: false
        config-maps-labels:
          "[spring.cloud.kubernetes.config]": "true"
          "[config.example.com/watch-scope]": "orders"
        secrets-labels:
          "[spring.cloud.kubernetes.secret]": "true"
          "[config.example.com/watch-scope]": "orders"
      secrets:
        enabled: false
      discovery:
        all-namespaces: false
        namespaces:
          - commerce-staging
```

This is **the policy portion to place in the controller's effective configuration**, not a complete Deployment. The Watcher still needs the matching image version, service account, RBAC, and notification configuration.

The label map is converted into a selector for the informer to watch sources. In tag 5.0.5, the ConfigMap detector includes that selector in list/watch requests to the Kubernetes API. [KubernetesClientEventBasedConfigMapChangeDetector v5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/reload/KubernetesClientEventBasedConfigMapChangeDetector.java)

Square brackets around YAML keys in the configuration map preserve label keys containing dots or slashes during map binding. They are not part of the Kubernetes label name. On the actual ConfigMap, the key remains `config.example.com/watch-scope`, without brackets. [Spring Boot map binding rules](https://docs.spring.io/spring-boot/reference/features/external-config.html)

The sample keeps both the standard label and the group label. In the Watcher 5.0.5 codebase, after the informer step, the signal-emission flow also checks the standard label matching the source type. Therefore, do not drop the standard opt-in label assuming a custom project label will replace every check. [Label check before signal emission in WatcherUtil v5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/WatcherUtil.java)

### Source Namespaces and Discovery Namespaces Differ

In the policy above:

- `reload.namespaces` narrows where ConfigMap/Secret events are collected.
- `discovery.namespaces` narrows where target services are searched.
- RBAC determines which operations the controller is actually permitted to perform.

Do not assume from a source being in `commerce-staging` that all discovery targets are automatically limited to that namespace. When expanding to watch multiple namespaces, account for identically named services and broader notification reach than expected.

### Do Not Enable the Legacy Filter Simultaneously to Add Conditions

In tag 5.0.5, if `spring.cloud.kubernetes.reload.enable-reload-filtering` is enabled, the codebase selects the legacy filter instead of the configured label map and logs a deprecation warning. It does not combine the two filters with an AND as users might guess. [Selector resolution in v5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/reload/KubernetesClientEventBasedChangeDetector.java)

Hence, the custom map policy above leaves the legacy flag as `false`. When configuration comes from multiple sources or environment variables, inspect the effective values and actual selector in controller logs.

## 7. Comparing Filtering in the 3.3 Branch

The Watcher 3.3 branch documentation describes enabling informer filtering via an environment variable:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_CONFIG_INFORMER_ENABLED
    value: "TRUE"
```

When using that approach, sources need an additional label:

```yaml
metadata:
  labels:
    spring.cloud.kubernetes.config: "true"
    spring.cloud.kubernetes.config.informer.enabled: "true"
```

For Secrets, the source-type opt-in label remains `spring.cloud.kubernetes.secret: "true"`. Informer filtering does not turn a ConfigMap label into a Secret label. [Filtering in Watcher 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

Read the two labels according to their two distinct roles:

| Label in 3.3 Usage | Role |
| --- | --- |
| `spring.cloud.kubernetes.config.informer.enabled` | Includes the source in the informer's watch set when this filter is enabled |
| `spring.cloud.kubernetes.config` or `spring.cloud.kubernetes.secret` | Marks the corresponding source to emit update signals |

Do not copy this snippet directly into a 5.0.5 custom map policy expecting all conditions to apply together. Before upgrading, check the controller image, effective configuration, and generated selector; the target application's version does not substitute for the controller version.

For branch 5.0.5 in this lesson, use the `config-maps-labels` and `secrets-labels` maps per the policy shown. This comparison table does not imply that a key documented historically will continue having the same effect in every future version.

## 8. Shared Sources or Profile-Specific Sources

### A Source Shared Across Multiple Applications

A shared ConfigMap can declare multiple targets:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: commerce-shared-runtime
  namespace: commerce-staging
  labels:
    spring.cloud.kubernetes.config: "true"
    config.example.com/watch-scope: "orders"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "order-service,invoice-service"
data:
  application.yaml: |
    commerce:
      config-revision: shared-r1
      partner-connect-timeout: 2s
```

Before using this pattern, confirm that both applications actually read the shared source. The annotation only expands the notification recipient set; it does not create an import relationship.

Also understand the blast radius: changing a key used solely by `order-service` can still trigger a refresh on both declared targets. This metadata selects resources and consumers, not individual keys to refresh.

If two applications have different release schedules, ownership, or configuration application capabilities, consider splitting the source. Avoid merging unrelated configs merely to reduce ConfigMap count at the cost of overly broad impact per change.

### Source Names With Profiles or Environments

For example, `order-runtime-staging` can still notify `order-service`:

```yaml
metadata:
  name: order-runtime-staging
  namespace: commerce-staging
  labels:
    spring.cloud.kubernetes.config: "true"
    config.example.com/watch-scope: "orders"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "order-service"
```

Do not rely on the Watcher automatically stripping the `-staging` suffix to derive the application name. Having Spring select the right profile and read profile-specific sources is the responsibility of the application-side configuration loader.

An explicit target annotation is especially useful when deployment tools generate ConfigMap names with version or hash suffixes. However, creating a new ConfigMap does not automatically switch existing Pods' volume references or environment variables to the new source. In that case, a rollout may be needed rather than just a refresh.

## 9. Selecting Targets by Instance Metadata Is Another Option

In the 5.0 branch, the Watcher also supports annotations for targeting by label pairs:

| Source Type | Label-Based Target Annotation |
| --- | --- |
| ConfigMap | `spring.cloud.kubernetes.configmap.labels` |
| Secret | `spring.cloud.kubernetes.secret.labels` |

Example source metadata when **choosing label-based targeting instead of name-based targeting**:

```yaml
metadata:
  name: order-runtime
  namespace: commerce-staging
  labels:
    spring.cloud.kubernetes.config: "true"
    config.example.com/watch-scope: "orders"
  annotations:
    spring.cloud.kubernetes.configmap.labels: "app=order-service,tier=backend"
```

This is not a ConfigMap filtering condition. The Watcher uses it to match against metadata of `ServiceInstance`s returned by DiscoveryClient.

With this example, confirm that instances carry metadata `app=order-service` and `tier=backend`. You can start from labels on the Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: order-service
  namespace: commerce-staging
  labels:
    app: order-service
    tier: backend
spec:
  selector:
    app.kubernetes.io/name: order-service
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

Here, the Service selector picks Pods carrying matching labels; target Pods must actually carry those labels. The `app` label on the Service serves a different relationship: it can be included in instance metadata by DiscoveryClient when discovery configuration permits.

Check `spring.cloud.kubernetes.discovery.metadata.add-labels` and label prefixes if configured. Do not assume labels visible on a Pod automatically appear under the exact same key in `ServiceInstance.getMetadata()`. [Metadata returned by DiscoveryClient 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/discovery-client.html)

In tag 5.0.5, target matching requires all key–value pairs in the annotation to match instance metadata simultaneously. This string is a simple `key=value` list; it does not by default support all Kubernetes label selector operators such as `in` or `notin`. [Target metadata matching helper in WatcherUtil v5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/WatcherUtil.java)

Do not declare both `*.apps` and `*.labels` simultaneously assuming the two sets will intersect. In tag 5.0.5's HTTP trigger, when the target label set is non-empty, the label-based targeting branch takes precedence; the name-based branch is not run as an additional filter. Use one explicit routing style per source. [HttpRefreshTrigger v5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java)

With a small, stable set of applications, the `*.apps` annotation is usually easier to audit. Metadata-based targeting fits better when a group of targets is governed by labels and operations can observe actual discovery metadata.

## 10. Selectors Do Not Replace RBAC Authorization

Source selection labels are a controller processing policy, not a self-enforcing security boundary.

If a service account has list/watch permissions on Secrets in a namespace, the fact that the controller normally uses a narrow selector does not mean that identity is restricted to reading only Secrets with that label. Do not treat a user-editable label as a data read authorization mechanism.

| Mechanism | What It Controls |
| --- | --- |
| Configured namespaces | Where the controller is expected to watch or discover |
| Label selector | Which subset of sources is chosen by requests or processing flows |
| Role and RoleBinding | Which operations the identity is permitted to perform |
| Permission to edit source metadata | Who can bring sources into scope or change notification targets |
| Endpoint and network protection | Who can call refresh and which network paths are permitted |

Kubernetes RBAC supports rules by resource, verb, and in some cases by name. For list/watch restricted via `resourceNames`, the client must send a matching name field selector; a label selector does not satisfy that requirement by itself. [Kubernetes RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

Therefore, verify the Watcher's actual requests before adding `resourceNames` to a Role. A policy that looks narrow yet prevents the informer from listing/watching will break monitoring.

Applications and controllers can hold different permissions:

- The Watcher needs to observe sources and may need discovery resources depending on deployment style.
- Applications reading mounted files may not need API permissions just to read files.
- Applications reading sources via the API need the corresponding loader permissions.
- Do not grant write permissions on Secrets or ConfigMaps solely to receive change events.

Also govern permissions to edit labels and annotations as an operational behavior change. Someone able to change an annotation from one service to multiple services can broaden refresh scope without even editing configuration content.

## 11. Inspecting Metadata Without Printing Secret Contents

The commands below illustrate a deployed environment, not pre-captured output. They focus on source sets and the required metadata keys.

List ConfigMaps matching the policy:

```shell
kubectl -n commerce-staging get configmaps -l 'spring.cloud.kubernetes.config=true,config.example.com/watch-scope=orders' --show-labels
```

List Secrets whose metadata matches the source condition:

```shell
kubectl -n commerce-staging get secrets -l 'spring.cloud.kubernetes.secret=true,config.example.com/watch-scope=orders' --show-labels
```

Listing Secrets does not print credential values. Seeing resources match the label also does not prove the controller has Secret watching enabled.

Read only the target annotations to be checked:

```shell
kubectl -n commerce-staging get configmap order-runtime -o 'jsonpath={.metadata.annotations.spring\.cloud\.kubernetes\.configmap\.apps}'
kubectl -n commerce-staging get secret order-partner-credentials -o 'jsonpath={.metadata.annotations.spring\.cloud\.kubernetes\.secret\.apps}'
```

Do not dump the entire Secret or all annotations just to check one target annotation. An annotation stored by another tool may hold data not meant for disclosure, such as a previously applied manifest.

If the Watcher runs with service account `configuration-watcher` in namespace `platform-system`, operators with impersonation rights can verify that identity's permissions:

```shell
kubectl auth can-i list configmaps --as=system:serviceaccount:platform-system:configuration-watcher -n commerce-staging
kubectl auth can-i watch configmaps --as=system:serviceaccount:platform-system:configuration-watcher -n commerce-staging
kubectl auth can-i list secrets --as=system:serviceaccount:platform-system:configuration-watcher -n commerce-staging
kubectl auth can-i watch secrets --as=system:serviceaccount:platform-system:configuration-watcher -n commerce-staging
```

Service account and controller namespace names must be substituted for the actual environment. `get` permission should also be checked if the client has a read path using that verb.

Cross-check further with logs:

```shell
kubectl -n platform-system logs deployment/configuration-watcher --since=10m
```

Look for evidence of each step: in which namespace the informer was created, which selector is active, which sources were skipped, which discovery targets were selected, and whether notification delivery succeeded or failed. Do not enable logging of Secret contents to look for this evidence.

Finally, check the revision each application Pod actually uses. HTTP success only confirms part of the flow; a consumer may still hold resources created with old configuration.

## 12. Behavior Matrix to Detect Mis-Selection or Omissions

Assume the Watcher policy is the 5.0.5 policy in this lesson: watching `commerce-staging` only, using group label `orders`, ConfigMaps enabled, and Secrets not yet enabled.

| Source or Change | Outcome to Evaluate |
| --- | --- |
| `order-runtime` with standard ConfigMap label and `orders` group | Eligible for selection; annotation target is `order-service` |
| ConfigMap in same namespace missing standard label | Does not satisfy source opt-in contract |
| ConfigMap with standard label but `billing` group | Does not match group selector |
| ConfigMap with all labels but in `commerce-prod` | Outside configured source namespaces |
| Secret with standard Secret label and `orders` group | Metadata matches, but Secret watching is disabled |
| `order-runtime-staging` with all labels but no target annotation | Default target name may be `order-runtime-staging`; does not automatically resolve to `order-service` |
| Shared source listing `order-service,invoice-service` | Must verify both targets and both source-reading relationships |
| Source selected, but target Service absent from discovery | Source selected properly, yet no valid target route exists |
| Signal reaches right app, yet loader reads another ConfigMap | Selection and routing correct, consumer still reads wrong source |

Intentionally enable Secrets and re-test the Secret flow after granting proper permissions and preparing the consumer. Do not use real credentials as initial test data.

A practical verification sequence can be:

1. Confirm the initial revision on each target Pod.
2. Update a non-sensitive value on a selected source while keeping metadata intact.
3. Observe events, notification targets, and the new revision on each Pod.
4. Update a control ConfigMap not matching the group, confirming no unintended refresh occurs.
5. Test a mismatched target name case to distinguish selection errors from discovery errors.
6. If Secrets are used, separately test the designed rotation mechanism, observing only necessary status info.

Do not treat adding or removing a label as a guaranteed refresh command. It can alter informer membership while prior events are still in flight. Removing a label also does not clear properties already loaded by an application or revoke credentials currently held by a client.

## 13. Common Errors and Troubleshooting Order

| Symptom | What to Check |
| --- | --- |
| Labels placed on Deployment, yet source is ignored | Labels must be on the metadata of the watched ConfigMap or Secret |
| ConfigMap selected, yet Secret emits no events | Secret switch, monitoring flag, API permissions, and source-type label |
| Group label looks right, yet selector does not match | Key mangled during map binding, case mismatch, or effective policy differs from file viewed |
| Annotation exists, yet no target found | Wrong ConfigMap/Secret key, value is not a discovery name, or wrong discovery scope |
| One source unexpectedly refreshes multiple apps | Multi-target annotation, overly broad label targeting, or multiple controllers watching |
| Custom label map has no effect | Legacy filter enabled, overridden by another config source, or controller hasn't loaded new policy |
| Refresh hits right target, yet data stays stale | Loader source, mounted file delay, precedence, and consumer refreshability |
| One call via Service shows new result, yet stale values appear occasionally | Must inspect each Pod individually; some instances may remain on the old revision |

Kubernetes does not push new values from a ConfigMap into environment variables of a running process. Volume files have their own update mechanism, and `subPath` mounts have limitations; proper selection metadata does not eliminate these differences. [How Kubernetes updates ConfigMap sources](https://kubernetes.io/docs/concepts/configuration/configmap/)

If the application loads sources via Config Data, a value from a higher-precedence source can still override the newly updated value. Hence, seeing the right ConfigMap name is not enough to confirm the effective value. [Property source precedence in Spring Cloud Kubernetes 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/property-source-config.html)

Spring Cloud LoadBalancer can help pick an instance during service calls, but it is not proof that every instance has refreshed. To verify updates, preserve Pod or instance identity in observations and use a non-sensitive revision.

## 14. Maintaining the Metadata Contract in Deployment Pipelines

Keep a concise convention verifiable from rendered manifests:

| Item | Illustrative Convention |
| --- | --- |
| Watchable sources | Carry source-type opt-in label and matching `orders` group |
| Source name differs from app | Declare `*.apps` explicitly |
| Shared sources | Document consumers and why multiple targets are needed |
| Advanced target metadata | Use a single routing style and verify discovery metadata |
| Secrets | Enable watching only once need, permissions, and application mechanism are clear |
| Controller policy changes | Have a proper reload or controller rollout procedure |
| Renames or hash-generated names | Update consumer, target annotation, and rollout plan together when needed |

When reviewing a configuration change, inspect both content and metadata. Accidentally deleting a target application annotation or changing a group label can halt updates even while properties inside remain valid.

The contract is sound when you can point to four relationships: which observation scope the source belongs to, which metadata condition selects the source, which mechanism resolves targets, and which consumers actually read and apply the content. Keeping those relationships explicit helps Configuration Watcher update the exact intended scope and helps operations pinpoint failures at the right step.

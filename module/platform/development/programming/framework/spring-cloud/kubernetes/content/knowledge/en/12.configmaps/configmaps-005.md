# Specifying Multiple ConfigMaps by Name and Namespace

In the **ConfigMap** chapter of the **SPRING_CLOUD_KUBERNETES** module, an application may need to read configuration from multiple ConfigMaps: shared configuration, service-specific configuration, and deployment-environment adjustments. These resources can reside in the same namespace or in different namespaces.

Spring Cloud Kubernetes provides the `spring.cloud.kubernetes.config.sources` list to describe those sources. To use it properly, you must clearly specify **which resources are read, source ordering, property names after loading, and Pod access permissions**. This lesson practices reading configuration via the Kubernetes API; it does not use `envFrom` or volumes as the primary loading path.

## 1. Each source is identified by name and namespace

For ConfigMaps, the following two resources are two distinct sources:

```text
shared-config/settings
team-catalog/settings
```

They share the same `metadata.name` but differ in namespace. When documenting a design or investigating an issue, write the `namespace/name` pair rather than only the resource name.

There are three kinds of namespaces to distinguish:

| Namespace | Role |
| --- | --- |
| Pod's namespace | Where the application runs |
| ServiceAccount's namespace | Part of the identity used to call the Kubernetes API |
| ConfigMap's namespace | Where the configuration resource is read from |

A Pod in `team-catalog` can use the ServiceAccount `team-catalog/catalog-reader` to read a ConfigMap in `shared-config` if granted appropriate permissions. Specifying a target namespace does not move the Pod or change the process's identity.

Kubernetes allows granting cross-namespace access permissions using RBAC, as described in [Service Accounts: cross-namespace access](https://kubernetes.io/docs/concepts/security/service-accounts/).

## 2. Practice model: three configuration layers

Suppose the `catalog-service` application runs in the `team-catalog` namespace and needs sources in the following order:

| Order in sources | Namespace | ConfigMap name | Purpose |
| --- | --- | --- | --- |
| 1 | `shared-config` | `platform-defaults` | Shared baseline values |
| 2 | `team-catalog` | `catalog-service` | Service-specific values |
| 3 | `team-catalog` | `catalog-prod` | Adjustments for the production deployment |

This design intentionally lets later layers override matching keys from earlier layers. The namespace does not determine precedence; the order in the list expresses the override policy among these sources.

```mermaid
flowchart TD
    A["shared-config/platform-defaults<br/>Baseline values"] --> D["Kubernetes Config PropertySources"]
    B["team-catalog/catalog-service<br/>Service adjustments"] --> D
    C["team-catalog/catalog-prod<br/>Environment adjustments"] --> D
    D --> E["Environment: resolved key by key"]
    E --> F["Configuration beans and consumer components"]
    G["ServiceAccount team-catalog/catalog-reader"] -. "RBAC in each target namespace" .-> A
    G -. "RBAC in each target namespace" .-> B
    G -. "RBAC in each target namespace" .-> C
```

The diagram illustrates the sources and access permissions. It does not depict the completion order of network requests; do not use API response timing as the basis for which value wins.

## 3. Declaring an explicit sources list

The application needs a Spring Cloud Kubernetes Config dependency compatible with the Spring Boot/Spring Cloud versions in use. For example, when choosing Fabric8, you can use the `spring-cloud-starter-kubernetes-fabric8-config` starter aligned with the project's version train.

Startup configuration in `application.yaml`:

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
        use-name-as-prefix: false
        include-profile-specific-sources: false
        sources:
          - name: platform-defaults
            namespace: shared-config
          - name: catalog-service
            namespace: team-catalog
          - name: catalog-prod
            namespace: team-catalog
      secrets:
        enabled: false
      discovery:
        enabled: false
```

Each entry in `sources` is a source descriptor. Do not write `name` as a comma-separated string and do not write `namespace` as an array instead of the list structure above.

In the example:

- A single `spring.config.import` activates the Kubernetes Config Data loading path.
- `sources` specifies the three ConfigMaps to select along that loading path.
- Prefixing is disabled so that all configuration layers supply the same business keys such as `app.client.timeout`.
- Automatic profile-specific resource lookup is disabled to stay focused on the three listed sources.
- Secrets and discovery are disabled because they do not serve this ConfigMap reading example.

The import mechanism and the requirement to choose one of either Config Data or legacy bootstrap are stated in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html). This lesson uses Config Data; do not add a bootstrap context to load the same sources again.

The resource names, namespaces, and `sources` list must be available when the loader selects sources. Do not place the list of sources to look up solely inside a ConfigMap that the application does not yet know how to read.

### No extra source is automatically added outside the list

Once `sources` is configured, list every desired source explicitly. Do not expect a ConfigMap named after `spring.application.name` or `config.name` to always be appended as a fourth source outside the list.

If you want to use `catalog-service` as a configuration layer, list it in `sources`, as shown in the example above. This also lets readers immediately see the intended precedence order.

## 4. When name or namespace is omitted, what value is used?

You can shorten the configuration using defaults at the `config` level. Consider this standalone example:

```yaml
spring:
  application:
    name: catalog-service
  cloud:
    kubernetes:
      config:
        name: application-defaults
        namespace: team-catalog
        sources:
          - name: platform-defaults
          - namespace: shared-config
          - name: catalog-prod
            namespace: team-catalog
```

Source resolution result:

| sources entry | Name used | Namespace used | Source pair |
| --- | --- | --- | --- |
| Only `name: platform-defaults` | `platform-defaults` | `team-catalog` | `team-catalog/platform-defaults` |
| Only `namespace: shared-config` | `application-defaults` | `shared-config` | `shared-config/application-defaults` |
| Both name and namespace present | `catalog-prod` | `team-catalog` | `team-catalog/catalog-prod` |

Here, `config.name` and `config.namespace` act as defaults for entries missing the corresponding field, not as a source pair automatically prepended before the list. Rules and examples for name-based sources are presented in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

The shortened example above is not equivalent to the three-source list in the previous section: the first source changed to the `team-catalog` namespace, and the second source changed its name to `application-defaults`. Do not copy the shortened snippet while overlooking these changes.

If `config.name` is not set, the default name is determined from the application name if present; when no application name exists, `application` is used. If no namespace is set on the entry or at the ConfigMap level, the framework continues resolving the namespace from client configuration and the runtime environment.

The resolution process can use `spring.cloud.kubernetes.client.namespace`, ServiceAccount namespace information, and the Kubernetes client. Do not assume every case with a missing namespace means the `default` namespace. See [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/namespace-resolution.html).

For critical sources located outside the Pod's namespace, specify both name and namespace to avoid implicit environment dependencies.

## 5. Creating data for the three ConfigMaps

The `shared-config` and `team-catalog` namespaces are assumed to already exist.

### 5.1. Baseline values

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: platform-defaults
  namespace: shared-config
data:
  app.region: "ap-southeast-1"
  app.client.timeout: "1s"
  app.client.max-attempts: "2"
```

### 5.2. Service configuration

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-service
  namespace: team-catalog
data:
  app.client.timeout: "1500ms"
  app.client.base-url: "https://inventory.example.invalid"
```

### 5.3. Environment adjustments

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-prod
  namespace: team-catalog
data:
  app.client.timeout: "2s"
  app.feature.recommendations-enabled: "true"
```

Values under `data` are written as strings. The address under the `example.invalid` domain is only for configuration illustration, not a service to invoke in tests.

`catalog-prod` in the example is an explicitly listed name. It is selected because it appears in `sources`, not because the application necessarily has the `prod` profile active. If you keep the same list in a development deployment, the application can still read that source. The `sources` list must match the actual deployment.

## 6. Computing the result after merging sources

Assuming all sources are loaded, prefixing remains disabled, and no higher-priority source overrides them:

| Key | platform-defaults | catalog-service | catalog-prod | Effective value |
| --- | --- | --- | --- | --- |
| `app.region` | `ap-southeast-1` | — | — | `ap-southeast-1` |
| `app.client.timeout` | `1s` | `1500ms` | `2s` | `2s` |
| `app.client.max-attempts` | `2` | — | — | `2` |
| `app.client.base-url` | — | Illustrative URL | — | Illustrative URL |
| `app.feature.recommendations-enabled` | — | — | `true` | `true` |

A "—" indicates that the source does not provide that key.

The "later ConfigMap wins on duplicate keys" policy of the sources list is described in the [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html) documentation. Replacement happens key by key; a later ConfigMap does not automatically wipe out all properties from an earlier source.

If you swap the last two entries:

```yaml
sources:
  - name: platform-defaults
    namespace: shared-config
  - name: catalog-prod
    namespace: team-catalog
  - name: catalog-service
    namespace: team-catalog
```

The result for `app.client.timeout` becomes `1500ms`. The recommendations key still remains because `catalog-service` does not supply a different value for it.

Two precedence layers must be separated:

1. **Among selected ConfigMaps:** determined by source order and internal processing rules within them.
2. **Between Kubernetes sources and other Spring Boot sources:** determined by Environment precedence policy.

For example, an environment variable `APP_CLIENT_TIMEOUT=4s` can beat the `2s` value from Kubernetes Config Data. Placing `catalog-prod` at the bottom of the list does not make the ConfigMap override environment variables or application arguments. This rule is stated in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

## 7. RBAC when reading across two namespaces

The `sources` list only describes the sources to read. It does not grant permissions to the ServiceAccount.

Suppose the Pod runs with the ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: team-catalog
```

Attach this identity to the Pod template of the existing Deployment:

```yaml
spec:
  template:
    spec:
      serviceAccountName: catalog-reader
```

To read ConfigMaps in the service's namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: team-catalog
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: team-catalog
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: team-catalog
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
```

To allow that same ServiceAccount to read shared configuration:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: shared-config
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: shared-config
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: team-catalog
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
```

Points to read carefully in the second RoleBinding:

- `metadata.namespace: shared-config` is where the permission is granted.
- The subject is still the ServiceAccount `team-catalog/catalog-reader`.
- `roleRef` references the `config-reader` Role in the same `shared-config` namespace.

Do not create a new ServiceAccount with the same name in `shared-config` and expect a Pod using the ServiceAccount in `team-catalog` to inherit its permissions. Those two identities are distinct.

The namespace relationship between RoleBinding and Role is defined in the [RoleBinding API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/).

### Practical permission scope

The sample Roles allow `get` and `list` on ConfigMaps within each namespace. The `list` permission may be required when the client lists resources and filters for configuration sources; this permission scope is broader than the three names in `sources`.

Do not treat the `sources` list as a security boundary. If you need to restrict down to individual resources, verify the read mode supported by your client/framework version and the actual API requests issued. Merely adding `resourceNames` to a Role while the client still issues list calls without a matching selector can cause loading to be denied.

This lesson does not enable change watching, so `watch` is not added. Do not grant Secret read permissions, ConfigMap write permissions, or cluster-wide permissions just to fix a missing config-read permission error. Rules regarding `resourceNames`, `list`, and Role scope are explained in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 8. Namespaces do not automatically separate property names

Suppose two sources in different namespaces both contain:

```text
app.client.timeout
```

When loaded without a prefix, both provide that exact same key. Spring does not automatically create:

```text
shared-config.app.client.timeout
team-catalog.app.client.timeout
```

There are two distinct design goals:

| Goal | Organization approach |
| --- | --- |
| Layers adjust a single shared set of properties | Keep shared keys, define override order |
| Two independent values must be used simultaneously | Use distinct business keys or configure prefixes |

Standalone example: two namespaces both have a ConfigMap named `settings` and both contain `app.client.timeout`. You can choose explicit prefixes at the source level:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        sources:
          - name: settings
            namespace: shared-config
            explicit-prefix: shared
          - name: settings
            namespace: team-catalog
            explicit-prefix: service
```

The keys for the application to read become:

```text
shared.app.client.timeout
service.app.client.timeout
```

This is an alternative example for separating values, not an addition to merge into the main configuration. A bean binding the `app.client` prefix will not automatically switch to reading `service.app.client`; the reading contract must also be updated.

If you only use the resource name as a prefix, two ConfigMaps both named `settings` are still not differentiated by that name. An explicit prefix makes the intent clear. Support for `explicitPrefix` and `useNameAsPrefix` is described in [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

## 9. Profiles can introduce additional sources

When profile-specific source lookup is enabled, declaring a ConfigMap by name can cause the framework to also search for variants matching active profiles. For instance, the `catalog-service` source can trigger a lookup for `catalog-service-prod` when `prod` is active.

Therefore, the number of items in `sources` does not always equal the number of resources attempted to be read. The main example sets:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        include-profile-specific-sources: false
```

The purpose is to avoid unintentionally pulling profile variants into the designed three-layer diagram. If you want to use profile-aware sources, include them in the expected source map and re-check duplicate values.

Do not confuse two cases:

- Explicitly stating `name: catalog-prod` is a source selected by name.
- Specifying `name: catalog-service` and enabling profile-based lookup is the automatic variant-lookup mechanism.

Before using this option in an existing project, consult the documentation for your version, especially if the application also has label-selected sources. This lesson uses name-based sources only.

## 10. Observing values after loading

You can add the following bean to the Spring configuration class of the demo application:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.ConfigurableEnvironment;

@Bean
ApplicationRunner inspectConfiguration(
        ConfigurableEnvironment environment) {
    return args -> {
        String[] keys = {
                "app.region",
                "app.client.timeout",
                "app.client.max-attempts",
                "app.client.base-url",
                "app.feature.recommendations-enabled"
        };

        for (String key : keys) {
            System.out.println(key + " = "
                    + environment.getRequiredProperty(key));
        }

        environment.getPropertySources().forEach(source ->
                System.out.println("source: " + source.getName()));
    };
}
```

The `@Bean` declaration must reside inside a `@Configuration` or `@SpringBootApplication` class; the import statements go at the top of the corresponding Java file.

With the initial data and ordering, the expected output is:

```text
app.region = ap-southeast-1
app.client.timeout = 2s
app.client.max-attempts = 2
app.client.base-url = https://inventory.example.invalid
app.feature.recommendations-enabled = true
```

This is expected output deduced from the example, not a log from an executed run. Actual PropertySource names may differ by client and version; do not write business logic that depends on source name strings in logs.

A source may be represented inside a composite or adapter. When you need to know the physical origin of a key, use the origin information provided by the application's diagnostic tools rather than relying solely on the first name you see.

Reading all expected keys also does not prove every ConfigMap was loaded: another source may be providing a replacement value. In the example, `app.client.timeout=2s` alone does not prove `platform-defaults` was read; compare both layer-specific keys and source metadata.

## 11. Checking resources, identity, and permissions per namespace

The commands below are for a practice environment where the example resources already exist. They are instructions for learners, not output from a run that was executed.

### Confirm the exact three resources

```bash
kubectl -n shared-config get configmap platform-defaults -o yaml
kubectl -n team-catalog get configmap catalog-service -o yaml
kubectl -n team-catalog get configmap catalog-prod -o yaml
```

Do not use the default namespace of your `kubectl` session to conclude that a resource does not exist in the namespace the application actually targets.

### Confirm the Pod's ServiceAccount

Replace `<pod-name>` with the application's Pod name:

```bash
kubectl -n team-catalog get pod <pod-name> -o 'jsonpath={.spec.serviceAccountName}'
```

The expected value for the example is `catalog-reader`. The permissions of the operator account used with `kubectl` are not the Pod's permissions.

### Check target permissions

If the operating account is allowed to impersonate the ServiceAccount, you can check:

```bash
kubectl auth can-i get configmaps -n shared-config --as=system:serviceaccount:team-catalog:catalog-reader
kubectl auth can-i list configmaps -n shared-config --as=system:serviceaccount:team-catalog:catalog-reader
kubectl auth can-i get configmaps -n team-catalog --as=system:serviceaccount:team-catalog:catalog-reader
kubectl auth can-i list configmaps -n team-catalog --as=system:serviceaccount:team-catalog:catalog-reader
```

If a command is denied at the impersonation step, distinguish that from the ServiceAccount's permission check result. With the sample Role applied correctly, all requested read permissions are expected to be allowed.

After confirming resources and permissions, investigate the Spring-loaded sources, prefixes, profiles, and overriding sources. This order helps avoid modifying Java code when the real issue is choosing the wrong namespace.

## 12. Missing sources, loading errors, and configuration updates

A multi-source design can produce a partially loaded state:

| Symptom | Causes to distinguish |
| --- | --- |
| Baseline configuration not found | Wrong name, wrong namespace, or resource does not exist yet |
| API returns Forbidden | Missing permission in target namespace or wrong ServiceAccount used |
| Key present, but value differs | Source order, prefix, profile, or override outside Kubernetes |
| Application runs despite missing a layer | Default value or another source masked the absence |
| Resource changed, yet bean retains old value | No reload path configured or bean lifecycle not updated |

Do not conflate nonexistent resources, connectivity errors, authorization errors, and data errors. Handling should be based on logs and the failure policy of the version in use.

If startup needs to fail when a ConfigMap loading error occurs, check the `spring.cloud.kubernetes.config.fail-fast` option for your version. However, a loading failure policy does not replace configuration contract validation: having all final values does not automatically prove every mandatory resource was read.

For critical business configuration, clearly specify:

1. Which sources are mandatory and which are allowed to be missing.
2. Which keys may only be owned by a single layer.
3. Which keys are intentionally allowed to be overridden.
4. How to detect a skipped layer or a wrong namespace read.
5. How to deliver updated configuration to running Pods and components.

The `sources` list serves source selection; it does not automatically enable Configuration Watcher. If dynamic updates across multiple namespaces are needed, the watcher's watch scope and permissions must also cover the corresponding sources, alongside an appropriate refresh path. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Discovery, load balancing, and health indicator settings have their own functional scopes. Do not enable cluster-wide or all-namespace scanning for discovery to solve a ConfigMap living in another namespace. Configure the exact ConfigMap sources and exact read permissions for the specific need.

An operable `sources` list must be able to explain every **namespace/name** pair, the reason for its position in the list, and the identity authorized to access it. When those three factors are clear, finding the winning source for a key and diagnosing deployment issues rests on solid evidence.

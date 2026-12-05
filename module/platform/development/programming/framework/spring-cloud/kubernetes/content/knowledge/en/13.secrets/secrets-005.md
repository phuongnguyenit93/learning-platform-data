# Specifying Secret Sources by Name, Namespace, and Selectors

In the **Secret** chapter of the **Spring Cloud Kubernetes** module, source selection determines which secret data is brought into the Spring application's `Environment`. A proper configuration must answer three questions: which Secret to read, in which namespace to read it, and—if labels are used—which Secrets actually match.

This lesson uses the `order-service` scenario: the application runs in the `orders-dev` namespace, requires database credentials, and may also read integration information from the `integration-dev` namespace. The goal is to declare sources unambiguously, predict the matched result set, and grant just enough permissions for the chosen reading approach.

## 1. Example Scope and Prerequisites

The Spring configurations in this lesson use **Spring Cloud Kubernetes 3.3.x**, **Fabric8**, and the **Config Data** mechanism as the baseline. The project must manage versions using a Spring Cloud BOM compatible with the Spring Boot version in use. YAML snippets marked as alternatives are meant to be used individually.

Dependency for loading ConfigMaps and Secrets:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

Choose the starter based on the features the application needs. If only configuration loading is needed, this starter is already sufficient; there is no need to add DiscoveryClient or LoadBalancer just to read Secrets. Spring Cloud Kubernetes has two client families and requires choosing one for the application. [Starter documentation 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html).

The lesson uses `spring.config.import: "kubernetes:"` in `application.yaml`. This approach must not be used simultaneously with the legacy bootstrap mechanism. Configuration pointing to Secrets must be available before the Secret-loading step, such as in a configuration file packaged with the application or in environment variables. [Kubernetes PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 2. Distinguishing the Source Object from Its Internal Data

| Element | Example | Meaning |
|---|---|---|
| Secret name | `orders-db-v1` | The `metadata.name` value of the object to read |
| Namespace | `orders-dev` | Scope containing the Secret object |
| Secret labels | `app=order-service`, `purpose=database` | Attributes in `metadata.labels` used to select a set of objects |
| Data key | `orders.db.username` | Property name inside `data` or `stringData` |

Label selectors evaluate the **Secret's** `metadata.labels`. Labels on a Pod or Deployment do not automatically become Secret labels. A key such as `orders.db.password` is also not a label used to look up the object.

Example Secret used in this lesson; all login values below are dummy data for the lab:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-v1
  namespace: orders-dev
  labels:
    app: order-service
    environment: dev
    purpose: database
    slot: active
type: Opaque
stringData:
  orders.db.username: orders_lab
  orders.db.password: demo-only-password
```

`stringData` allows declaring plain strings when creating the Secret; the API server converts the data into the `data` representation. Base64 in `data` is not a security encryption mechanism. Sample manifests containing dummy values may be used for learning; real credentials must go through the system's secret management process. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

The configuration loading flow can be visualized as follows:

```mermaid
flowchart TD
    A["application.yaml: declare source"] --> B["Resolve name, namespace, and labels"]
    B --> C["Call Kubernetes API using ServiceAccount identity"]
    C --> D["Select matching Secrets"]
    D --> E["Read data keys and create PropertySource"]
    E --> F["Spring Environment"]
    F --> G["Bind configuration for the application"]
```

Selecting the right source only completes the step of identifying input data. Ensuring the application receives all keys or updates when a Secret changes still requires the corresponding mechanisms.

## 3. Selecting a Single Secret by Name

When the application knows the exact source name, the complete configuration can be:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: true
        enable-api: true
        name: orders-db-v1
        namespace: orders-dev
        include-profile-specific-sources: false
        fail-fast: true
```

Key points to understand:

- `config.enabled: false` disables loading ConfigMaps in this Secret-only reading example.
- `secrets.enabled` enables the Secret PropertySource; `enable-api` allows fetching Secrets via the Kubernetes API in the 3.3.x line.
- `name` points to `metadata.name`, and `namespace` points to where the Secret resides.
- `include-profile-specific-sources: false` keeps the example focused on the declared name, avoiding loading additional profile-based sources.
- `fail-fast` requires reporting an error when loading a source fails; the application still needs to validate required properties.

Name and namespace together form the lookup target `orders-dev/orders-db-v1`. Do not write `name: orders-dev/orders-db-v1`, because namespace has its own property. Properties for enabling the API and choosing names are described in [Secret PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

If no name is specified, Spring Cloud Kubernetes 3.3.x uses `spring.application.name`; if the application name is also absent, it uses `application`. Therefore, renaming the application can change which Secret name is searched. [Naming rules in ConfigUtils 3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigUtils.java).

In this lab, setting the name explicitly separates the service name `order-service` from the secret resource name `orders-db-v1`. That is also an easy choice to verify when deploying across multiple environments.

## 4. Determining the Namespace and Inheritance Rules

`spring.cloud.kubernetes.secrets.namespace` is the default namespace for Secret sources. When using the `sources` list, each item can override that namespace.

The snippet below replaces the `spring.cloud.kubernetes.secrets` section of the previous configuration; keep `spring.application`, `spring.config.import`, and `config.enabled: false` as before:

```yaml
secrets:
  enabled: true
  enable-api: true
  name: orders-default
  namespace: orders-dev
  include-profile-specific-sources: false
  fail-fast: true
  sources:
    - name: orders-db-v1
    - namespace: integration-dev
    - name: partner-api-v1
      namespace: integration-dev
```

Evaluating each entry produces:

| Entry in `sources` | Effective Name | Effective Namespace |
|---|---|---|
| `name: orders-db-v1` | `orders-db-v1` | `orders-dev` |
| Only `namespace: integration-dev` | `orders-default` | `integration-dev` |
| Both `name` and `namespace` | `partner-api-v1` | `integration-dev` |

The top-level `name: orders-default` acts as an inherited value for entries lacking a name. Do not read this configuration as “three items plus one default source”; the `sources` list is normalized into the sources to load. [Declaring multiple Secret sources](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

If no namespace is set at the source or top level, resolution proceeds in this order:

1. `spring.cloud.kubernetes.client.namespace`.
2. Contents of the file pointed to by `spring.cloud.kubernetes.client.serviceAccountNamespacePath`.
3. Standard ServiceAccount namespace file inside a Pod: `/var/run/secrets/kubernetes.io/serviceaccount/namespace`.
4. The namespace provided by the Kubernetes client.

Failing to resolve a namespace causes an error. Therefore, when running outside a cluster, do not assume the namespace currently selected in your terminal is necessarily the namespace the application will use. [Namespace resolution 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html).

Declaring `integration-dev` also does not create the namespace and does not grant access permissions. The target namespace, target Secret, and application permissions must be prepared separately.

## 5. Selecting Sources by Labels

### 5.1. When to Use Selectors

Selecting by name fits when the deployment contract keeps Secret names stable. Selecting by labels fits when a secret management system creates versioned resource names while the application identifies sources by role.

For example, `orders-db-v1` and `orders-db-v2` may coexist during rotation. If only one object has `slot=active`, the application can use labels to identify the currently published object.

Replace the `secrets` section with:

```yaml
secrets:
  enabled: true
  enable-api: true
  namespace: orders-dev
  include-profile-specific-sources: false
  fail-fast: true
  sources:
    - labels:
        app: order-service
        environment: dev
        purpose: database
        slot: active
```

Label selection requires the Secret to match **all** four key/value pairs. Kubernetes allows multiple objects to share the same labels; labels do not guarantee uniqueness. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

With the following dummy dataset:

| Secret | app | environment | purpose | slot | Matches labels? |
|---|---|---|---|---|---|
| `orders-db-v1` | order-service | dev | database | active | Yes |
| `orders-db-v2` | order-service | dev | database | candidate | No |
| `orders-partner-v1` | order-service | dev | partner | active | No |
| `billing-db-v1` | billing-service | dev | database | active | No |

If you change `orders-db-v2` to `slot=active` before removing the active label from v1, both match. This changes the effective source set even though the application configuration did not change.

### 5.2. Labels Map and Other Selector Types

In this configuration, `labels` is a map of equality-matched key/value pairs. Do not put `in`, `notin` expressions, lists of values, or Deployment-style `matchExpressions` structures into that map.

Semantically incorrect example:

```yaml
labels:
  environment: "dev,staging"
```

The value above does not express “dev or staging”. When a shared selection contract across two environments is needed, design another label with a single value, or separate sources and namespaces explicitly. The scope of the labels map and how sources are normalized can be viewed in [SecretsConfigProperties 3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SecretsConfigProperties.java).

### 5.3. Do Not Assume `name` and `labels` Form an Intersection

At the 3.3.0 milestone, a source declaration with labels is still normalized into a name-based source plus a label-based source. When an explicit name is omitted, default naming rules can still take effect.

Therefore, `name: orders-db-v1` together with `labels: ...` does not strictly mean “read `orders-db-v1` only if it has these labels.” Also note that a Secret named `order-service` may be looked up by default name in an example that only declares labels. [Secret source normalization code 3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SecretsConfigProperties.java).

In a labels lab, actively check whether a Secret named `order-service` exists in the namespace and whether it contributes unexpected configuration. If a deployment requirement is to read only a single approved name, configuring by name and verifying access permissions is usually easier to control.

## 6. Multiple Sources and Colliding Keys

An application may need database credentials and partner credentials from two different sources. A clear approach is declaring two named sources with fixed prefixes:

```yaml
secrets:
  enabled: true
  enable-api: true
  namespace: orders-dev
  include-profile-specific-sources: false
  fail-fast: true
  sources:
    - name: orders-db-v1
      explicit-prefix: database
    - name: partner-api-v1
      namespace: integration-dev
      explicit-prefix: partner
```

If data in `orders-db-v1` has key `orders.db.username`, the configuration above maps it to property name `database.orders.db.username`. If `partner-api-v1` has key `token`, the corresponding property is `partner.token`.

Prefixes are part of the contract with Java code. Adding a prefix requires updating where properties are bound or read; a prefix does not rename the Secret and does not add security permissions. `explicit-prefix` is declared at the source-entry level and takes precedence over `use-name-as-prefix`. [Configuring prefixes for Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

If a selector returns multiple Secrets containing the same key, do not design the application assuming the API returns the newest Secret last. A fixed prefix on a label-based source also does not distinguish two objects within the same result set.

For credentials requiring exactly one username/password pair, design labels so only one Secret matches. When multiple independent sources are needed, use distinct keys or per-source prefixes and specify clearly how the application consumes them.

## 7. RBAC Must Match the Namespace and Reading Approach

The following example creates a ServiceAccount in `orders-dev` and grants read access to Secrets within that same namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: orders-dev
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-secret-reader
  namespace: orders-dev
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-service-secret-reader
  namespace: orders-dev
subjects:
  - kind: ServiceAccount
    name: order-service
    namespace: orders-dev
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-secret-reader
```

The application's Pod must use that ServiceAccount. This snippet goes under `spec.template` of the Deployment:

```yaml
spec:
  serviceAccountName: order-service
```

The Role above allows reading Secrets across the entire `orders-dev` namespace. The `app=order-service` selector only filters the data the application wants to select; it does not turn `list` permission into permission to read only Secrets with that label. Grant permissions only on needed resources and limit them to the namespaces holding the data. [Authorization for Spring Cloud Kubernetes applications](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html).

To read `partner-api-v1` in `integration-dev`, you must add a Role and RoleBinding in the **target namespace**, while the subject remains the ServiceAccount in the namespace where the application runs:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: integration-secret-reader
  namespace: integration-dev
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-read-integration-secrets
  namespace: integration-dev
subjects:
  - kind: ServiceAccount
    name: order-service
    namespace: orders-dev
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: integration-secret-reader
```

These are namespace-level read permissions to illustrate client-based configuration loading; they are not an approach restricted to a single Secret. A deployment requiring name-based restriction must check whether the library actually calls `get` or `list`: with RBAC using `resourceNames`, `list/watch` requests must also include a matching `metadata.name` field selector. [Kubernetes RBAC resourceNames rules](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

In the 5.x line, Spring Cloud Kubernetes adds `BATCH/SINGLE` reading choices; `BATCH` fetches namespace resources and then filters. When upgrading versions, review the reading mode and corresponding permissions rather than copying 3.3.x configuration verbatim. [Configuration read modes](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

The manifests above serve configuration reading; change watching is not enabled yet. `watch` permission should only be added when the implemented mechanism actually requires it.

## 8. Verifying Configuration by Presence, Not Secret Values

### 8.1. Confirming Names, Namespaces, and Matched Object Counts

The commands below display only Secret names or metadata:

```shell
kubectl get secret orders-db-v1 -n orders-dev -o name

kubectl get secrets -n orders-dev --selector="app=order-service,environment=dev,purpose=database,slot=active" -o name

kubectl get secrets -n orders-dev --selector="app=order-service,environment=dev,purpose=database,slot=active" --show-labels

kubectl get secret order-service -n orders-dev -o name
```

The last command checks the source that might be looked up by application name when testing a label configuration. `NotFound` at this verification step is information to cross-check against the expected source set, not a reason to create an arbitrary Secret.

For the database example, the label selector is expected to return exactly one name. If there are no results, check the namespace and each label pair; if there are multiple results, review the procedure for assigning `slot=active`.

### 8.2. Confirming Permissions with the Exact Application Identity

```shell
kubectl auth can-i get secrets/orders-db-v1 -n orders-dev --as=system:serviceaccount:orders-dev:order-service

kubectl auth can-i list secrets -n orders-dev --as=system:serviceaccount:orders-dev:order-service

kubectl auth can-i list secrets -n integration-dev --as=system:serviceaccount:orders-dev:order-service
```

Commands using `--as` require the caller to have impersonation permissions. If impersonation is denied, you cannot yet conclude the ServiceAccount lacks Secret read permission. At the same time, check the running Pod's `serviceAccountName` to ensure the application uses the right identity.

### 8.3. Checking Required Properties at Application Startup

For the database-reading approach **without a prefix**, you can register a configuration class and reject startup when keys are missing. The example requires `spring-boot-starter-validation`; place the class below within component scan scope:

```java
import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;
import org.springframework.validation.annotation.Validated;

@Component
@Validated
@ConfigurationProperties(prefix = "orders.db")
public class OrdersDatabaseProperties {

    @NotBlank
    private String username;

    @NotBlank
    private String password;

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }
}
```

Do not add a `toString()` containing the password and do not log this configuration object. If using `explicit-prefix: database`, change the bind prefix to `database.orders.db`.

The class above validates the property contract the application receives. It does not prove the data definitely came from the selected Secret: environment variables or another configuration source could also provide the same keys. Therefore, cross-check both source metadata and deployment configuration, and avoid dummy default values that allow startup to succeed normally even when a Secret is missing.

`fail-fast` does not replace checking for all keys. In name-based source handling at the 3.3.0 milestone, a missing name may only produce a warning; the validation layer prevents the application from proceeding with empty username/password values. [Name-based data handling in ConfigUtils](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigUtils.java).

## 9. Diagnosing by Symptom

| Symptom | What to Check | Remediation |
|---|---|---|
| API returns 403 Forbidden | ServiceAccount, RoleBinding namespace, denied verb | Fix permissions for the right identity and target namespace |
| No matching Secret | Namespace, case sensitivity, label values, labels mistakenly put on Pod | Verify Secret metadata with read-only queries |
| No API call observed to load Secret | Starter, `spring.config.import`, `enabled`, `enable-api` in 3.3.x | Ensure the configuration loading path is enabled |
| Looking up a Secret named `order-service` | Default naming rules during source normalization | Cross-check actual source set against label declarations |
| Source read succeeds but bound properties are missing | Data keys, source prefix, and Java prefix | Align key contract and add validation |
| Database uses unexpected credentials | Multiple matching Secrets, duplicate keys, environment variables | Narrow the source set and remove unintended overrides |
| Works locally but fails inside Pod | kubeconfig identity differs from ServiceAccount, different namespace | Verify with deployment identity and namespace |
| Active label changed but application config unchanged | Load timing and update mechanism | Follow the designed refresh or rollout procedure |

This lesson focuses on selecting and loading sources. Changing data or labels does not automatically guarantee running beans are rebound. If the system needs dynamic updates, configure a separate watch and update mechanism, such as Configuration Watcher suited to the deployment; also verify recreation of components that use credentials.

## 10. Practice: Deciding Sources for `order-service`

In a lab cluster, prepare the two namespaces `orders-dev` and `integration-dev`, then proceed step by step:

1. Create `orders-db-v1` using the dummy-data manifest from the beginning of the lesson. Use name-based configuration and verify the application receives both `orders.db.*` properties.
2. Switch to label-based configuration. Verify the selector returns exactly one name and separately check whether a Secret named `order-service` exists.
3. Create `orders-db-v2` with `slot=candidate`. Confirm the selector still matches only v1.
4. In the lab, test having both v1 and v2 active. Observe the list of matching names to see the ambiguity before letting the application reload.
5. Restore having exactly one active Secret. Choose a controlled transition process so the application receives the new credential set.
6. Test the `partner-api-v1` source in `integration-dev`. Verify the RoleBinding in the target namespace and the prefix when bringing data into the application.

Record the source name, namespace, labels used for selection, matched object count, ServiceAccount identity, and property names after prefixing. Do not include secret values in the lab notes.

An explainable source configuration must clearly specify the expected set of Secrets, required read permissions, and the key contract with the application. When these elements are clear, environment separation and credential rotation have a solid foundation for stable deployment.

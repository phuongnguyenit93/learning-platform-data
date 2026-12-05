# Mapping Secret Data to Application Properties

## Scope and Real-World Scenario

In the SPRING_CLOUD_KUBERNETES module, a Spring application can integrate DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. This lesson focuses on the path of Secret data to the configuration used by Java code. Choosing the right path ensures the application receives the required credentials and clarifies whether permissions to call the Kubernetes API are actually needed.

Suppose `orders-service` needs a username and password to call a payment system. The operations team manages the `payment-credentials` Secret in the `training` namespace. The application's configuration contract consists of:

| Application Property | Data Type | Meaning |
| --- | --- | --- |
| `payment.username` | `String` | Login username for the payment system |
| `payment.password` | `String` | Corresponding password |

After this lesson, you will be able to connect Secret keys to these two properties via environment variables, mounted files, or Secret PropertySource; explain the required permissions; and explain why updating a Secret does not immediately give a running bean the new value.

The examples use dummy data for a lab environment. The direct API-reading section uses **Spring Cloud Kubernetes 3.3.x** syntax, the Config Data mechanism, and a Spring Cloud BOM compatible with the project's Spring Boot version. When using another branch, consult the corresponding documentation because property names and defaults may change.

## 1. Three Independent Names in One Mapping

Distinguish between:

- `payment-credentials`: the Kubernetes resource name.
- `username` and `password`: keys inside that resource.
- `payment.username` and `payment.password`: property names that Spring must provide to Java code.

The Secret name does not automatically become the property prefix. The Kubernetes namespace `training` is also not equivalent to Spring's `payment` prefix.

Reading the `password` key from Secret `payment-credentials` is not enough to infer `payment.password`. There must be a name transformation rule: environment variable name, file path, placeholder, or prefix configuration.

```mermaid
flowchart LR
    S["Secret payment-credentials<br/>username, password"]
    S --> E["secretKeyRef<br/>PAYMENT_USERNAME, PAYMENT_PASSWORD"]
    S --> F["Secret volume<br/>payment.username, payment.password"]
    S --> K["Spring Cloud Kubernetes<br/>explicitPrefix: payment"]
    E --> P["Spring Environment<br/>payment.username, payment.password"]
    F --> C["Spring Boot configtree:"]
    C --> P
    K --> P
    P --> B["PaymentProperties"]
    B --> A["Client calling payment system"]
```

The three branches are three alternative approaches for the same configuration contract. During practice, pick one approach so it is easy to trace the source providing the values.

## 2. Preparing the Shared Secret

Lab manifest:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payment-credentials
  namespace: training
type: Opaque
stringData:
  username: "orders-lab-user"
  password: "lab-only-change-me"
```

`stringData` allows declaring plain strings; Kubernetes converts them into data inside `data` with Base64 representation. Base64 is a data representation, not security encryption. When using the integration mechanisms in this lesson, Java receives the decoded values; do not Base64-decode them a second time. See the `data`/`stringData` rules in the [Kubernetes Secret documentation](https://kubernetes.io/docs/concepts/configuration/secret/).

The `training` namespace must exist before applying the manifest. `secretKeyRef` and Secret volumes reference resources in the same namespace as the Pod. For the API-reading approach, the namespace the client searches and the granted permissions must match.

The Secret existing does not prove the mapping is correct. You must also verify the keys, target property names, and data types.

## 3. Enforcing the Configuration Contract in Java

All three approaches feed data into the same configuration class. Example using a Java record and Jakarta Validation:

```java
package example.orders;

import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "payment")
@Validated
public record PaymentProperties(
        @NotBlank String username,
        @NotBlank String password) {

    @Override
    public String toString() {
        return "PaymentProperties[redacted]";
    }
}
```

Register the configuration class in the application:

```java
package example.orders;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableConfigurationProperties(PaymentProperties.class)
public class OrdersApplication {

    private static final Logger log =
            LoggerFactory.getLogger(OrdersApplication.class);

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @Bean
    ApplicationRunner reportBinding(PaymentProperties properties) {
        return args -> log.info("PAYMENT_CONFIGURATION_BOUND");
    }
}
```

The project needs a Bean Validation implementation, usually provided via this dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

`@NotBlank` causes startup to fail when a property is missing or contains only whitespace. The fixed log line confirms the configuration object was created; it does not prove the payment system accepts the credentials. The record overrides `toString()` to avoid accidentally displaying both values when logging the object.

Business classes receive `PaymentProperties` via constructor injection and use `username()` and `password()` to build clients. Choosing the Secret source belongs in deployment configuration, not in service-calling logic.

Spring Boot provides binding and validation for `@ConfigurationProperties`, as well as mapping rules for environment variables and file trees. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

## 4. Approach A: Mapping via Environment Variables

Kubernetes extracts each key and names the environment variable according to Spring's contract:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-service
  namespace: training
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-service
  template:
    metadata:
      labels:
        app: orders-service
    spec:
      containers:
        - name: orders-service
          image: orders-service:secrets-lab
          env:
            - name: SPRING_APPLICATION_NAME
              value: orders-service
            - name: PAYMENT_USERNAME
              valueFrom:
                secretKeyRef:
                  name: payment-credentials
                  key: username
            - name: PAYMENT_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: payment-credentials
                  key: password
```

Replace `orders-service:secrets-lab` with an application image already present in a registry or loaded into the lab cluster. In this approach, the application does not call the Kubernetes API itself to fetch the Secret. Binding requires Spring Boot; you do not need to add a Kubernetes config starter just to use `secretKeyRef`.

The password mapping chain:

```text
Secret training/payment-credentials
  key password
    -> environment variable PAYMENT_PASSWORD
      -> property payment.password
        -> PaymentProperties.password()
```

`secretKeyRef.name` selects the resource; `secretKeyRef.key` selects the entry; `env.name` determines the variable name the process receives. The syntax is described in [Kubernetes Distribute Credentials Securely](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

### Existing Variable Names Do Not Match the Contract

If the platform has already standardized on two variables `PAYMENT_LOGIN` and `PAYMENT_TOKEN`, keep the Java contract using placeholders in `application.yaml`:

```yaml
payment:
  username: ${PAYMENT_LOGIN}
  password: ${PAYMENT_TOKEN}
```

The two placeholders link the platform's variable names to the application's properties. The Deployment must declare `PAYMENT_LOGIN` and `PAYMENT_TOKEN` accordingly.

Do not set a default password so the application keeps running when a required Secret is missing. Validation helps catch configuration delivery errors immediately.

### Why `envFrom` Might Not Give the Expected Result

```yaml
envFrom:
  - secretRef:
      name: payment-credentials
```

This snippet uses the key names as environment variable names. With the sample Secret, the container receives `username` and `password`; they do not automatically become `PAYMENT_USERNAME` and `PAYMENT_PASSWORD`.

If you want to use `envFrom`, design matching key names or add name translation rules. When there are only a few properties, `secretKeyRef` makes each mapping explicit right inside the Deployment.

## 5. Approach B: Mounting the Secret and Importing with `configtree:`

Each value is placed into a file. Spring Boot uses the file name as the property name and the file contents as the value.

Replace the `spec.template.spec` section of Approach A's Deployment with the following snippet, keeping metadata, selector, and labels unchanged:

```yaml
containers:
  - name: orders-service
    image: orders-service:secrets-lab
    env:
      - name: SPRING_APPLICATION_NAME
        value: orders-service
      - name: SPRING_CONFIG_IMPORT
        value: "configtree:/etc/secrets/payment/"
    volumeMounts:
      - name: payment-credentials
        mountPath: /etc/secrets/payment
        readOnly: true
volumes:
  - name: payment-credentials
    secret:
      secretName: payment-credentials
      items:
        - key: username
          path: payment.username
        - key: password
          path: payment.password
```

Result inside the container:

```text
/etc/secrets/payment/
├── payment.username
└── payment.password
```

`items[].path` maps key `username` to file `payment.username`. With import root `/etc/secrets/payment/`, the directory name `payment` is not prepended to the property; the file name itself provides the prefix.

| Secret Key | Relative File in Volume | Target Property |
| --- | --- | --- |
| `username` | `payment.username` | `payment.username` |
| `password` | `payment.password` | `payment.password` |

Remove `PAYMENT_USERNAME` and `PAYMENT_PASSWORD` from Approach A when you want to observe the file source in isolation. If they remain, they can shadow the imported values.

The example uses a mandatory import without adding `optional:`. Validation is still necessary to detect a missing specific property even if the import directory exists.

### The Import Root Determines the Property Name

If you keep file names `username` and `password` and import `/etc/secrets/payment/` itself, the application receives `username` and `password`. To derive the prefix from a directory name, choose the parent directory as the root and arrange the tree accordingly.

Make the transformation explicit:

```text
import root + relative path -> Spring property name
```

For passwords, file contents are data that must be preserved verbatim. An unintended newline character can become part of the value. Do not automatically `trim()` every Secret and thereby mask errors in the data delivery step.

## 6. Approach C: Spring Cloud Kubernetes Secret PropertySource

When an application needs to fetch configuration directly from the Kubernetes API, Spring Cloud Kubernetes feeds Secret data into `Environment`. This approach requires reviewing ServiceAccount permissions and client behavior.

The snippets below use **branch 3.3.x**. In this branch, enabling the Secret PropertySource and allowing API reads are two separate settings: `enabled` and `enable-api`. The example writes both explicitly. See [Secrets PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

### Dependencies and Source Configuration

Example choosing Fabric8:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

The dependency version is managed by the appropriate Spring Cloud BOM. If the project uses the Kubernetes Java Client, use the corresponding starter from the same client family. Do not mix two client families or add the `all` starter just to read configuration. Starter groups are listed in the [Spring Cloud Kubernetes documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/getting-started.html).

`application.yaml` configuration for the lab:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: true
        enable-api: true
        fail-fast: true
        include-profile-specific-sources: false
        sources:
          - name: payment-credentials
            namespace: training
            explicit-prefix: payment
```

| Setting | Role in Example |
| --- | --- |
| `spring.config.import: "kubernetes:"` | Activates Config Data for Kubernetes sources |
| `config.enabled: false` | Lab only loads the Secret source |
| `secrets.enabled: true` | Allows creating the Secret PropertySource |
| `secrets.enable-api: true` | Permits API reading in branch 3.3.x |
| `sources[].name` and `namespace` | Selects the prepared Secret |
| `sources[].explicit-prefix: payment` | Maps `username` to `payment.username` |
| `include-profile-specific-sources: false` | Does not search for additional profile-specific sources in the example |
| `fail-fast: true` | Stops startup if loading the Secret source fails |

Result:

```text
Secret payment-credentials, key username -> payment.username
Secret payment-credentials, key password -> payment.password
```

`explicit-prefix` is an application-chosen prefix. `use-name-as-prefix` uses the resource name and would produce properties like `payment-credentials.username`. Do not add `payment.` to the key itself and also set `explicit-prefix: payment`, as that would create `payment.payment.username`. Prefix rules for Secrets are explained alongside [configuring multiple PropertySources](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

`fail-fast` handles source-loading errors; it does not replace contract validation. A source that exists but is missing a key must still be caught at the configuration layer.

### Authorizing According to Actual API Requests

Example creating a ServiceAccount and granting `get` permission for one Secret:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-secret-reader
  namespace: training
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-payment-credentials
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["payment-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-read-payment-credentials
  namespace: training
subjects:
  - kind: ServiceAccount
    name: orders-secret-reader
    namespace: training
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-payment-credentials
```

Attach that identity to the Deployment's Pod template:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-secret-reader
```

This Role serves read-by-name requests. If a client version or mode uses `list` or `watch`, the permissions above are insufficient. Check which request type is denied before changing permissions. Selecting by label typically requires list queries; label selectors are not an RBAC boundary limiting which Secrets can be read. See `resourceNames` rules and `list`/`watch` limitations in the [Kubernetes RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

When switching from Approach B to C, remove `SPRING_CONFIG_IMPORT=configtree:...`, the credential environment variables, and the volume from the previous example. Put the API configuration in the image or a source available before the import step. Do not place the name of the Secret to look up inside the very Secret that has not been loaded yet.

Config Data using `spring.config.import` must not be combined simultaneously with legacy bootstrap. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

## 7. One YAML File Containing Multiple Values Differs from `configtree`

An entire configuration can be stored under a single key:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payment-document
  namespace: training
type: Opaque
stringData:
  application.yaml: |-
    payment:
      username: "orders-lab-user"
      password: "lab-only-change-me"
```

If this Secret is mounted at `/etc/secrets/payment-document/`, the result is the file `application.yaml`. With Spring Boot's file reading, import that document:

```yaml
spring:
  config:
    import: "file:/etc/secrets/payment-document/application.yaml"
```

YAML is parsed to produce `payment.username` and `payment.password`. If you use `configtree:` for a directory containing only that file, you are asking Spring to use the file name as the property name rather than parsing the YAML structure inside.

| Mounted Data | Appropriate Import |
| --- | --- |
| Each file contains one value | `configtree:/path/to/directory/` |
| One file contains a YAML document | `file:/path/to/application.yaml` |
| One file contains a properties document | `file:/path/to/application.properties` |

If reading an embedded document via Secret PropertySource, follow the document-processing rules of the Spring Cloud Kubernetes version in use. The API example in this lesson uses single keys so the prefix transformation is easy to follow.

## 8. Property Collisions and Precedence Order

Suppose a Secret file provides a new `payment.password`, but the Deployment still has an old `PAYMENT_PASSWORD` variable. Under Config Data rules, environment variables have higher precedence than imported data. The application may keep using the old value even though the file is correct.

With `spring.config.import`, imported data can override the document declaring the import; later imports have higher precedence than earlier imports; environment variables, Java system properties, and command-line arguments can further override imported data. See [PropertySource order](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

When diagnosing the exact `payment.password` property, check:

| Source | Question to Verify |
| --- | --- |
| Selected Secret | Are the namespace, name, and key right? |
| Pod template environment variables | Does `PAYMENT_PASSWORD` or a placeholder pointing to another variable still exist? |
| File import | Does another file declare the same key? |
| Launch arguments | Does a script pass an overriding property? |
| Active profiles | Do they alter the set of loaded sources? |

With multiple Secrets, use business prefixes such as `payment` and `messaging` instead of placing all `username` and `password` keys in the same namespace. This organization clarifies property ownership and reduces dependence on source ordering.

## 9. Successful Binding Does Not Mean Dynamic Updates

Distinguish three points in time:

1. Kubernetes receives a new version of the Secret.
2. The data source readable by the process is updated.
3. The running bean or client uses the new credential.

| Approach | When the Secret Changes | What the Application Must Account For |
| --- | --- | --- |
| Environment variables | Process keeps old environment values | Recreate the Pod or restart the container as planned |
| Secret volume | Files may update after a delay; `subPath` does not receive automatic updates | Bound beans and clients holding passwords need an update or restart mechanism |
| API PropertySource | Startup loading does not automatically create a watch stream | Additional design needed for change detection, refresh, and recreating related objects |

Kubernetes describes volume updates and the `subPath` exception in the [Secret volume documentation](https://kubernetes.io/docs/concepts/configuration/secret/). Environment variable behavior is noted in [Distribute Credentials Securely](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

With `PaymentProperties` as a record, treat the bound values as a snapshot captured at bean creation. An HTTP client or connection pool may also hold copies of credentials. Seeing the new file is not enough to conclude the next request uses the new password.

Configuration Watcher is a separate feature in the module. When using it, you must decide which beans can refresh and which clients must be recreated. This lab requires correct binding at startup; a rolling restart is an explicit way to apply changes.

Health probes have their own meaning. A Pod being `Running` or a liveness probe succeeding does not prove credentials for calling external systems are valid.

## 10. Diagnosing Across Each Boundary

Check step by step:

```text
Secret exists
  -> key exists
    -> container receives expected env/file or API read succeeds
      -> property name is correct
        -> source is not overridden
          -> binding succeeds
            -> external system authenticates successfully
```

| Symptom | Possibility to Check |
| --- | --- |
| `CreateContainerConfigError` | Secret or key requested by `secretKeyRef` does not exist |
| `FailedMount` | Secret name, key in `items`, or mount conditions are incorrect |
| Cannot bind `payment.username` | Data is named `username` or has a different prefix |
| API returns `403 Forbidden` | ServiceAccount, namespace, RoleBinding, or verb mismatch |
| API read succeeds but property is missing | Import not enabled, wrong source, or wrong prefix |
| YAML file present but child properties missing | `configtree:` was used when a YAML document import was needed |
| New Secret but active value unchanged | Old environment variable, bean not recreated, or higher-precedence source |
| Value looks like Base64 or auth fails unexpectedly | Double-encoded or unintended newline character |
| Binding succeeds but target returns `401` | Credential invalid at target system; check lifecycle on both sides |

Commands to inspect metadata and deployment status:

```bash
kubectl get secret payment-credentials -n training
kubectl get deployment orders-service -n training
kubectl get pods -n training -l app=orders-service
kubectl describe pod POD_NAME -n training
kubectl logs deployment/orders-service -n training
```

Replace `POD_NAME` with the Pod to inspect. The `PAYMENT_CONFIGURATION_BOUND` line is the sign of binding. When sharing logs, extract only the needed error portion and review content before sending.

With the API approach, someone with impersonation permission can check the ServiceAccount identity:

```bash
kubectl auth can-i get secret/payment-credentials -n training --as=system:serviceaccount:training:orders-secret-reader
```

`yes` only confirms that permission check; it does not replace checking binding or payment system authentication. The command may be denied if the caller lacks impersonation permission.

## 11. Practice: Verifying the Mapping Contract

Perform this in the lab namespace with the prepared application image. Save the manifest snippets as files in your lab environment and apply them with `kubectl apply -f`:

1. **Run Approach A.** Create the `training` namespace if it does not exist, and apply the Secret and Deployment. Wait for the rollout and look for the successful binding sign.
2. **Break the target variable name.** Change `PAYMENT_PASSWORD` to `UNUSED_PAYMENT_PASSWORD` in the lab Deployment and apply it. With no other credential source, validation of `payment.password` should cause application startup to fail. Restore the correct name.
3. **Switch to Approach B.** Replace the Pod spec with the volume example and remove the old credential variables. The application must bind the same `PaymentProperties` class without modifying business logic.
4. **Break the file name.** Change `items[].path` for the `password` key to `password`. The file still has data, yet `payment.password` is missing. Restore the name `payment.password`.
5. **Change the dummy password in the Secret.** After applying the change, run a rolling restart to create beans from the new source. Verify rollout and binding; use a test payment system if you need to confirm the credential is accepted.

Track the deployment cycle:

```bash
kubectl rollout status deployment/orders-service -n training
kubectl rollout restart deployment/orders-service -n training
kubectl rollout status deployment/orders-service -n training
```

Run `rollout restart` only after applying the change you want to test. If testing the API approach, do so separately with the configuration and ServiceAccount from section 6, while removing the remaining sources.

Expected description for each approach:

```text
Source: Secret training/payment-credentials
Key: password
Delivery path: secretKeyRef -> PAYMENT_PASSWORD
Property: payment.password
Target: PaymentProperties.password()
Time received: at application startup
Applying changes: recreate Pod according to deployment plan
```

This description connects the operator's Secret provisioning work with the developer's Java contract. It is also the basis for deciding whether Secret PropertySource and Configuration Watcher are needed, or whether Kubernetes and Spring Boot's built-in mechanisms already meet the requirement.

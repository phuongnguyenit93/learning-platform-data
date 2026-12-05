# Explicitly Enabling Secret Reading via the API

In the **Secret** chapter of the **SPRING_CLOUD_KUBERNETES** module, reading Secrets via the Kubernetes API is an option that must be declared explicitly. An application should not accidentally gain permission to read secrets merely because a Kubernetes integration library was added.

For the loading path to work, you simultaneously need the appropriate dependency, the right enablement configuration for your version, a clear target resource, a Kubernetes identity, and the corresponding read permissions. After loading, data must still be protected in memory, logs, and diagnostic tools of the Spring application.

This lesson uses a simulated token for `payments-service`. The manifests and commands are practice instructions; the lesson does not create Secrets, grant permissions, or call APIs against a live cluster.

## 1. Distinguishing API Reading from Secrets Injected into Containers

An application can receive the same type of data through several paths:

| Delivery Path | Component Fetching Data from Kubernetes | What the Application Sees |
| --- | --- | --- |
| `secretKeyRef` in `env` | Kubernetes infrastructure | Environment variables |
| Secret volume | Kubernetes infrastructure | Files in the container |
| Spring Cloud Kubernetes API reading | Kubernetes client inside the application | Properties from the Secret source |

With the first two approaches, receiving data from a Secret does not require the application to be directly granted `get secrets` permission. With the third approach, the application process uses its own identity to request Secret contents from the API.

A token used to **authenticate with the Kubernetes API** is different from a business token **read from a Secret to call a payment system**. Do not mix up these two types of tokens.

The [Secrets PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html) explains the reading paths and recommends considering mounted volumes. In this lesson, we deliberately choose the API to understand the necessary conditions and resulting permission scope.

## 2. Enablement Flags Change Across Versions

There is no single YAML snippet that applies unchanged to every Spring Cloud Kubernetes release line.

### The 3.3.x Line: Distinguishing `enabled` and `enable-api`

In the 3.3 documentation, two properties serve distinct roles:

| Property | Meaning |
| --- | --- |
| `spring.cloud.kubernetes.secrets.enabled` | Enables the Secret configuration source |
| `spring.cloud.kubernetes.secrets.enable-api` | Permits the API reading path for Secrets |

The 3.3 appendix states that `enabled` defaults to `true`, while `enable-api` defaults to `false`. When intentionally reading via the API, state both explicitly:

```yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: true
        enable-api: true
        name: payments-api-credentials
        namespace: payments
        include-profile-specific-sources: false
        use-name-as-prefix: false
```

The snippet above is for release lines that have the `enable-api` property; see [Common application properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html). Setting only `enabled: true` is not enough to enable the API in this mechanism.

The configuration structure is defined in [SecretsConfigProperties in version 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SecretsConfigProperties.java).

### Version 5.1.0: `enabled` and Read Mode Selection

In 5.1.0, the `SecretsConfigProperties` class no longer has an `enableApi` parameter; it has `enabled` defaulting to `false` and `readType`. Do not use the old flag as evidence that the API has been enabled on this release line. See [SecretsConfigProperties 5.1.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SecretsConfigProperties.java).

**The main example from section 4 uses the 5.1.0 mechanism, Fabric8, and `SINGLE` mode reading by name.** This is the scope of the example, not a claim that the learner's repository uses that version.

When applying to a project:

1. Determine the actual version from the project's dependencies/BOM.
2. Consult the documentation for the exact release line.
3. Choose the matching configuration instead of mixing 3.3 flags with 5.1 read modes.
4. Match RBAC permissions with the requests the client actually issues.

A property appearing in a YAML file does not prove the framework recognized and used it.

## 3. Conditions That Must All Be Met Together

The loading path can be visualized as follows:

```mermaid
flowchart TD
    A["Kubernetes Config starter and matching import"] --> B["Secret source enabled for the right version"]
    B --> C["Choose namespace, name, and read mode"]
    C --> D["Client authenticates with Kubernetes API"]
    D --> E["RBAC permits the request"]
    E --> F["Read Secret and create PropertySource"]
    F --> G["Environment resolves property"]
    G --> H["Business component uses token"]
```

These conditions are independent:

- Enabling the feature does not automatically create permissions.
- Having a RoleBinding does not automatically enable the Secret source.
- Naming a Secret does not guarantee it exists.
- A successful API response does not guarantee the application uses the right key.
- Reading a property does not prove it came from a Secret if another source overrides it.

The application needs a Config starter compatible with the Spring Boot and Spring Cloud versions in use. The Fabric8 example uses `spring-cloud-starter-kubernetes-fabric8-config` matching the version set. A starter solely for discovery does not replace the Secret configuration loader.

With Config Data, declare `spring.config.import: "kubernetes:"`. Do not simultaneously use legacy bootstrap to reload the same Kubernetes properties. The import mechanism is presented in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

## 4. Explicit Declaration for the 5.1.0 Example

Suppose the application runs in namespace `payments`, using a Secret named `payments-api-credentials`:

```yaml
spring:
  application:
    name: payments-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: false
      discovery:
        enabled: false
      secrets:
        enabled: true
        read-type: SINGLE
        name: payments-api-credentials
        namespace: payments
        include-profile-specific-sources: false
        use-name-as-prefix: false
        fail-fast: true
        retry:
          enabled: false
      sanitize:
        secrets: true
```

Meaning of the options:

| Option | Purpose |
| --- | --- |
| `secrets.enabled: true` | Explicitly enables the Secret source in the illustrated version |
| `read-type: SINGLE` | Reads the source by name instead of batch-loading the entire namespace |
| `name` and `namespace` | Identifies the target resource |
| Disable profile-specific sources | Avoids searching for additional profile-based Secret names |
| Disable prefix | Preserves the business key name as declared |
| `fail-fast: true` | Requires handling load errors according to fail-fast policy |
| Disable retry | Keeps the startup example simple without adding retry loops |
| `sanitize.secrets: true` | Adds the integration's Secret data masking mechanism |

The appendix includes the property `spring.cloud.kubernetes.secrets.read-type`; see [Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html). Reading by name is also used by [Fabric8SecretsPropertySourceLocator 5.1.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/Fabric8SecretsPropertySourceLocator.java).

ConfigMap and discovery are disabled because the example only needs to read a single Secret. LoadBalancer, health indicators, and Configuration Watcher are not prerequisites for performing this read step.

API enablement configuration, source name, and namespace must be available before the loader reads the Secret. Do not place the enablement flag or source name solely inside the very Secret waiting to be discovered.

## 5. Target Secret and Property Name

Simulated resource:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-api-credentials
  namespace: payments
type: Opaque
stringData:
  payments.api.token: "DEMO_ONLY_NOT_A_REAL_TOKEN"
```

The string above is only dummy data to illustrate the contract. Real data must be provided through the deployment environment's secret management process.

There are three names to distinguish:

| Name | Role |
| --- | --- |
| `payments-service` | Spring application name |
| `payments-api-credentials` | Secret resource name |
| `payments.api.token` | Configuration key read by the business component |

Selecting a Secret by name does not require the resource name to match the application name. With prefix disabled, the key does not automatically become `payments-api-credentials.payments.api.token`.

Kubernetes accepts `stringData` and represents Secret data through the `data` field in the API. Base64 is an encoding representation, not a security encryption mechanism. The [Kubernetes Secrets documentation](https://kubernetes.io/docs/concepts/configuration/secret/) describes the structure and usage of the resource.

The integration path puts the processed value from the Secret into the configuration source. The application should not Base64-decode a token value received from `Environment` a second time.

## 6. Using a Dedicated ServiceAccount and a Name-Scoped Role

The Pod's identity in the example is `payments/payments-app`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-app
  namespace: payments
```

With **SINGLE, source by name, no profile variants, and no watcher enabled**, read permission can be granted specifically for the resource:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: payments-credentials-reader
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["payments-api-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-credentials-reader
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: payments-app
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: payments-credentials-reader
```

Attach the ServiceAccount to the existing Deployment's Pod template:

```yaml
spec:
  template:
    spec:
      serviceAccountName: payments-app
      automountServiceAccountToken: true
```

This is an addition to the Deployment, not a complete deployment manifest. In the example using standard in-cluster authentication, the client needs the ServiceAccount's Kubernetes credential supplied to the Pod. If the environment uses another credential mechanism, configure the corresponding authentication path.

Do not put the business token `payments.api.token` into the Kubernetes client authentication configuration. Do not copy an administrative kubeconfig into the Pod to avoid configuring a ServiceAccount.

The sample Role does not grant:

- Reading all Secrets in the namespace.
- Listing Secrets.
- Watching Secret changes.
- Writing, modifying, or deleting Secrets.
- Permissions on ConfigMaps, Pods, Services, or cluster-wide resources.

`resourceNames` rules and the meaning of each verb are described in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

RBAC permissions are additive. If the ServiceAccount also receives permissions from another RoleBinding or ClusterRoleBinding, total permissions may be broader than the sample Role.

## 7. Why Not Use Get-Only for Every Version?

A name-restricted Role works only when the actual requests match. Specifically:

| Reading Approach | Consequence to Consider |
| --- | --- |
| Direct read by name | Can use `get` with `resourceNames` |
| Batch read then filter in client | Requires appropriate permission for `list` requests |
| Select Secrets by label | May need to list multiple resources |
| Watch changes | Must also account for `watch` requests and watcher identity |

Do not copy the get-only Role from the 5.1.0 example into a 3.3.x application and assume adding `enable-api: true` is enough. You must confirm the reading mechanism of that version and client.

If the client requires listing in the namespace, granting that permission is a significant change in access scope. Kubernetes emphasizes that `list` permission on Secrets allows reading their contents, not just the list of names; see [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

A `name` or `labels` filter in Spring configuration does not itself create a security boundary on the API. The API only enforces authorization policy against the requests it receives.

When you need to reduce scope while the current client still demands broad listing, design options include using a name-based reading mechanism supported by the version, separating namespaces appropriately, or switching to another Secret delivery path. Do not fix Forbidden errors by granting `cluster-admin`.

Nor should you add `watch` just because the application runs on Kubernetes. Reading configuration at startup and watching for changes are two separate requirements.

## 8. Verifying Loading Without Printing the Token

You can add the following bean to the demo application's Spring configuration class:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;

@Bean
ApplicationRunner verifyCredentialPresence(Environment environment) {
    return args -> {
        String token = environment.getProperty("payments.api.token");

        if (token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "Missing required configuration payments.api.token");
        }

        System.out.println("Required token configuration is present");
    };
}
```

The import lines go at the top of the Java file; the `@Bean` method belongs inside a `@Configuration` or `@SpringBootApplication` class.

This snippet does not print the token value, its length, or an encoded form of it. It only checks the presence condition in the example. The component calling the payment system still needs to receive and use the token properly.

Expected output when all conditions of the example are satisfied:

```text
Required token configuration is present
```

That message is not enough to prove the token came from the Kubernetes API, because the same key might exist in another source. When verifying the loading path:

1. Check the effective name, namespace, and read mode.
2. Check the PropertySource or origin information provided by diagnostic tools.
3. Check the ServiceAccount and actual permissions.
4. Ensure the demo no longer has default values, environment variables, or mounted files supplying the same key.
5. Inspect appropriate request metadata if the environment has audit tooling configured.

Do not dump the entire `Environment`, Secret response, or credentials object to locate the source. Data masking in Actuator does not automatically protect custom application log statements.

## 9. Commands to Verify Permissions and Identity

The following commands are guidelines for a lab environment. The account running impersonation commands must have the corresponding permissions.

### Check Which ServiceAccount the Pod Uses

Replace `<pod-name>` with the Pod name:

```bash
kubectl -n payments get pod <pod-name> -o 'jsonpath={.spec.serviceAccountName}'
```

The expected value is `payments-app`. An operator account's permissions do not prove the permissions of the process inside the Pod.

### Check Read Permission on the Exact Resource

```bash
kubectl auth can-i get secret/payments-api-credentials -n payments --as=system:serviceaccount:payments:payments-app
```

With the sample Role, the expected result is `yes`.

Check unnecessary scope:

```bash
kubectl auth can-i list secrets -n payments --as=system:serviceaccount:payments:payments-app
kubectl auth can-i get secret/unrelated-credentials -n payments --as=system:serviceaccount:payments:payments-app
kubectl auth can-i watch secrets -n payments --as=system:serviceaccount:payments:payments-app
```

The expected result is `no` if no other grant expands permissions. This is an authorization check, not reading the token contents. If the command is denied at the impersonation step, distinguish that error from the ServiceAccount's permissions.

You can confirm the resource exists while printing only its name:

```bash
kubectl -n payments get secret payments-api-credentials -o name
```

Avoid using full YAML/JSON output or token decoding commands as evidence in deployment logs. Base64 output is still recoverable secret data.

## 10. Classifying Errors Before Editing Configuration

| Symptom | What to Check |
| --- | --- |
| No Kubernetes source appears | Dependency, Config Data import, and startup mechanism |
| 3.3.x enables source but does not call API | Effective value of `secrets.enable-api` |
| 5.1.0 still does not load Secret | `enabled`, name, namespace, and read mode |
| API returns 401 | Client's Kubernetes credentials |
| API returns 403 | Identity and permissions for the specific request |
| Connection or TLS error | API address, network, CA, and client configuration |
| Resource not found | Name, namespace, profile-aware sources |
| Secret loads but key is missing | Key name, prefix, and resource contents |
| Value is present but business call rejected | Business token, token permissions, and where it is used |

Do not disable TLS verification to work around an RBAC error. Nor should you widen Secret permissions to work around a key name or binding error.

`fail-fast` helps enforce policy when source-loading errors occur; it does not replace checking required properties. How a missing resource, API errors, and non-conforming data are handled should be verified for the version in use.

Retry can help with transient errors. It does not create new permissions for a Forbidden request and does not make a wrong Secret name right.

An application that starts up may be using an old credential from another source. Therefore, checking “value exists” must go hand in hand with checking “right source.”

## 11. Protecting Data After Reading Succeeds

Once the token enters `Environment`, the application can still leak it through logs, exceptions, dumps, or management endpoints. Enabling API reading is only the first step of handling secrets.

If Actuator is present, you can keep configuration endpoints from showing values and expose only needed endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

This configuration applies when the corresponding Actuator dependency and endpoints are present. It does not replace access control and does not make data disappear from everywhere in the application. See [Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

Do not log `toString()` of an object containing a token. If using a `record` or a library that auto-generates `toString`, control that representation instead of assuming a configuration data type automatically knows how to mask passwords.

The `spring.cloud.kubernetes.sanitize.secrets=true` option in the example is an additional supporting layer for the integration, as described in [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html). It cannot protect against a statement that manually prints the token or an HTTP client logging the authorization header.

Do not place the same secret key in a ConfigMap as a fallback value. That both expands where the token is stored and makes it harder to determine the effective source.

## 12. Enabling API Reading Does Not Mean Automatic Secret Rotation

After changing a Secret in Kubernetes, you must determine how the application reloads it and when the business component uses the new version.

Distinct stages include:

```text
Secret on API changed
    -> application's configuration source reloaded
        -> bean or client receives new credential
            -> target system accepts new credential
```

The main example only grants `get` by name and does not configure a watcher. It does not promise that a new token is automatically applied as soon as the Secret is edited.

If you add Configuration Watcher, you must separately design the watcher's identity and permissions, the Secret watch scope, which applications are notified, and the refresh path. Do not blindly expand permissions of every application Pod to namespace-wide `list/watch` just to get dynamic updates. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

When retiring the API path, handle both sides: disable the version-appropriate read configuration and revoke grants no longer needed after migration succeeds. Changing a flag in YAML does not automatically delete an existing RoleBinding.

An explainable Secret API-reading configuration must be able to answer: **which version receives which flag, which Secret is read, which identity calls the API, which requests are permitted, and which component receives the data**. That is the foundation for enabling the feature intentionally and operating it reliably.

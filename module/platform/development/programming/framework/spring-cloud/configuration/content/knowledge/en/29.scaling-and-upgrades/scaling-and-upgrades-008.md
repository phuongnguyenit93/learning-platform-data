# Integrating ConfigMap, Secret, or configtree: Boundaries with the Kubernetes Module

A Spring Boot application running on Kubernetes can receive configuration from multiple places: Spring Cloud Config Server, Kubernetes ConfigMap, Kubernetes Secret, environment variables, and files mounted into the container. These mechanisms can coexist, provided you clearly define which source owns each group of properties and how Spring Boot loads them.

The key distinction is that **Kubernetes supplies and mounts data**, while **Spring Boot/Spring Cloud turns that data into application configuration**. `configtree:` is a Spring Boot Config Data mechanism for reading files where each file corresponds to one property; it is not a Config Server backend and does not automatically watch volume changes. Spring Cloud Kubernetes Config is a separate integration for reading ConfigMaps/Secrets through the Kubernetes API. Spring Cloud Config Client, meanwhile, reads a remote `Environment` from Config Server.

## 1. Three Ways to Bring Configuration from Kubernetes into Spring

There are three common approaches:

| Approach | Mechanism | When Appropriate |
|---|---|---|
| Mount ConfigMap/Secret as files and use `configtree:` | Kubelet mounts data into the filesystem; Spring Boot maps filenames to property keys. | File-based secrets or individual properties, when you want to avoid calling the Kubernetes API directly from the application. |
| Read mounted YAML/properties configuration files | Kubernetes mounts a configuration file; Spring Boot loads the file via Config Data `file:` or an appropriate location. | ConfigMap contains a complete `application.yaml`/`.properties` document. |
| Spring Cloud Kubernetes Config | Spring Cloud Kubernetes reads ConfigMaps/Secrets via the Kubernetes API and creates property sources. | You want the application to fetch configuration by ConfigMap/Secret and use Spring Cloud Kubernetes' integration/watch mechanisms. |

Additionally, the application can receive values via environment variables from `env`, `envFrom`, `configMapKeyRef`, or `secretKeyRef`. In that case, Spring Boot consumes environment variables as a standard configuration source.

Do not confuse these approaches with Spring Cloud Config Server. Config Server provides remote configuration by application/profile/label; Kubernetes ConfigMaps/Secrets are cluster objects; `configtree:` merely reads files on the process filesystem.

## 2. Responsibility Boundaries Between Config Server and Kubernetes

A common division of responsibilities:

- **Spring Cloud Config Server:** configuration shared across multiple environments, business configuration per application/profile, revisions/labels, PR reviews via Git, and centralized release workflows.
- **ConfigMap:** Kubernetes-bound deployment parameters such as service names, logical namespaces, cluster-level operational flags, non-sensitive config, or mounted config files.
- **Secret:** credentials, passwords, tokens, certificates, or private keys delivered to workloads via secret management mechanisms.
- **Spring Boot Config Data:** loads and resolves properties from Config Server, files, configtree, and environment.
- **Spring Cloud Kubernetes:** integration reading the Kubernetes API when an application needs to fetch ConfigMaps/Secrets directly and holds matching RBAC permissions.

For instance, a ConfigMap can hold the Config Server URL and profile name; Config Server supplies timeouts, retry policies, and business configuration; a Kubernetes Secret mounts the database password into `/run/secrets`; Spring Boot uses `configtree:` to bind the password into `DataSource`.

Crucially, never let the same property have two ambiguous owners. If `app.payment.timeout` is edited both in the Git Config Server and in a ConfigMap, reviewers and operators must know which source wins and who is authorized to change it.

## 3. ConfigMap: Non-Sensitive Data

A ConfigMap stores non-sensitive configuration data as key/value pairs or files. Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: production
data:
  APP_REGION: ap-southeast-1
  FEATURE_STATUS_ENDPOINT: "true"
```

Keys can be injected as environment variables in a Pod:

```yaml
envFrom:
  - configMapRef:
      name: orders-runtime
```

Or inject a single key:

```yaml
env:
  - name: APP_REGION
    valueFrom:
      configMapKeyRef:
        name: orders-runtime
        key: APP_REGION
```

Spring Boot can map `APP_REGION` to property `app.region` via relaxed binding. Key names and environment variables must comply with valid naming rules for both Kubernetes and Spring Boot.

ConfigMaps are suited for non-secret data. Do not place passwords, tokens, private keys, or credentials inside a ConfigMap merely because it is easier to mount than a Secret.

## 4. Secret: Sensitive Data and Protection Boundaries

Kubernetes Secrets are designed to distribute sensitive data to Pods. Example manifest structure:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-database
  namespace: production
type: Opaque
stringData:
  spring.datasource.username: orders_app
  spring.datasource.password: <injected-by-secret-pipeline>
```

Values in the example are placeholders. Never commit real passwords into manifests, Git, or documentation. Create Secrets through a secret manager, External Secrets Operator, sealed/encrypted secret workflows, or an organization-approved pipeline.

A Kubernetes Secret does not automatically imply data is encrypted everywhere. The `data` field in API manifests is represented in Base64; Base64 is encoding, not encryption. You must configure encryption at rest for etcd, least-privilege RBAC, protected backups, and restricted Secret read access.

Grant Secret access only to the service accounts that require it. Avoid granting `list`/`watch` permissions across all Secrets in every namespace if a workload only needs one specific Secret.

## 5. Mounting ConfigMap or Secret as Files

A Pod can mount ConfigMaps and Secrets as read-only volumes:

```yaml
spec:
  containers:
    - name: orders-service
      image: example/orders-service:1.0.0
      volumeMounts:
        - name: runtime-config
          mountPath: /etc/orders-config
          readOnly: true
        - name: database-secret
          mountPath: /run/secrets
          readOnly: true
  volumes:
    - name: runtime-config
      configMap:
        name: orders-runtime-files
    - name: database-secret
      secret:
        secretName: orders-database
```

Each key in the ConfigMap/Secret typically becomes a file inside the mount directory. For example, key `spring.datasource.password` creates a file of the same name whose content is the corresponding value.

When using `subPath` to mount a single file, note that updates to the ConfigMap/Secret are not propagated to that mount via normal volume update mechanisms. With full-directory volume mounts, kubelet may update file contents after a delay; the application still needs a reload mechanism if it wants to adopt the new values.

## 6. Using configtree: Each File Is One Property

Spring Boot Config Data supports the `configtree:` location to read configuration from a directory tree. Each filename is used as the property key, and the file content is the property value.

Example mounted directory:

```text
/run/secrets/
├── spring.datasource.username
└── spring.datasource.password
```

Declaration in `application.yml`:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
```

Or use optional when the directory is genuinely permitted to be absent:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
```

Spring can then resolve:

```java
@ConfigurationProperties(prefix = "spring.datasource")
public class DatabaseProperties {
    private String username;
    private String password;
    // getters and setters
}
```

`configtree:` is well suited for mounted secrets because the application reads file contents without calling the Kubernetes API itself. It does not encrypt files, verify Secret provenance, or automatically refresh beans when the volume changes; those responsibilities belong to Kubernetes/the platform and the application's reload mechanism.

### Watch Out for application.yaml Files

`configtree:` does not parse an `application.yaml` file into multiple properties. If the directory contains a file named `application.yaml`, configtree treats `application.yaml` as a single property key and the entire file content as that key's value.

If a ConfigMap mounts a complete YAML document, load it as a standard Config Data file, for example:

```yaml
spring:
  config:
    import: "optional:file:/etc/orders-config/application.yaml"
```

Keep the distinction clear: **configtree = filename becomes property key**; **file import = YAML/properties contents are parsed as a configuration document**.

## 7. Using Environment Variables from ConfigMap or Secret

Kubernetes can inject a key from a Secret as an environment variable:

```yaml
env:
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-database
        key: spring.datasource.password
```

Spring Boot relaxed binding maps `SPRING_DATASOURCE_PASSWORD` to `spring.datasource.password`. This approach is simple for a handful of flat properties, though values reside in the process environment and may surface through diagnostics/process inspection if the system is not tightly locked down.

Environment variables are injected at container startup. When a Secret changes, a running process does not automatically receive the new environment value; a new Pod/container must be created to pick up the updated value. If file-based secret rotation is needed, volume mounts and configtree may fit better, though the application still needs a reload or restart to apply them.

## 8. Spring Cloud Kubernetes Config Reading ConfigMap/Secret via API

Spring Cloud Kubernetes provides an integration for applications to read ConfigMaps and Secrets from the Kubernetes API. This differs from volume mounts/configtree: the application uses a Kubernetes client and service account identity to query objects inside authorized namespaces.

In Spring Cloud Kubernetes versions supporting the Config Data API, an application can use an import such as:

```yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: orders-runtime
        namespace: production
      secrets:
        enabled: true
```

This is a directional example. How Secret API reading is enabled, property names such as `enabled`/`enableApi`, `sources` structure, default namespaces, and watch/reload behavior can vary across Spring Cloud Kubernetes versions. Check the reference documentation for your exact release train before deploying to production.

In API mode, the service account needs RBAC permissions for the exact resources and namespaces. Reading ConfigMaps and reading Secrets are separate permissions; enable the Secret API only if the application genuinely requires it and has been granted access. When simply mounting Secrets as files and using configtree, the application usually does not need API permissions to read that Secret.

## 9. Choosing Between Config Server, ConfigMap/Secret API, and configtree

| Criterion | Spring Cloud Config Server | Spring Cloud Kubernetes API | Mounted Files + configtree |
|---|---|---|---|
| Data source | Git, Vault, or backends supported by Config Server. | Kubernetes ConfigMap/Secret. | Files in the container filesystem, typically mounted from ConfigMap/Secret. |
| Selector | Application/profile/label. | Namespace, ConfigMap/Secret name, and source rules. | File path and filename/property. |
| Access control | Client identity to Config Server; server holds backend access. | Kubernetes service account and RBAC. | Kubernetes controls Pod/volume mount permissions; process reads mounted files. |
| Versioning/review | Git commits/tags/PRs and backend metadata. | Kubernetes object revision/`resourceVersion`; requires external GitOps/auditing workflows. | Pod object/rollout version; file trees do not create business revisions on their own. |
| Reload | Refresh endpoint, Bus, or client mechanisms. | Watch/reload depending on version capabilities and configuration. | Volume updates may occur; Spring Environment/beans do not auto-reload solely because files changed. |
| Best fit | Centralized configuration across many applications/environments. | Configuration tied to cluster/namespace/workload. | File-based secrets/properties and mounted runtime configuration. |

No single mechanism must replace all others. You can use Config Server for business configuration, ConfigMaps for deployment metadata, and Secrets/configtree for credentials; what is essential is defining clear ownership and precedence.

## 10. Combining Config Server and configtree in One Application

An application can load remote configuration along with secrets from mounted files:

```yaml
spring:
  application:
    name: orders-service
  config:
    import:
      - "configserver:https://config.internal"
      - "configtree:/run/secrets/"
```

Config Server can supply:

```yaml
app:
  payment:
    timeout: 3s
    retry:
      max-attempts: 4
```

Configtree can supply files:

```text
/run/secrets/spring.datasource.username
/run/secrets/spring.datasource.password
```

In this model, Config Server does not need to store database passwords if secrets are managed in Kubernetes/a secret manager. Explicitly define which properties are owned by remote config and which are owned by mounted secrets. If both sources declare the same key, Config Data import order and property source precedence determine the final value.

Do not guess precedence solely from YAML ordering without verifying against your Spring Boot version. Inspect `Environment.getPropertySources()` in integration tests and assert the winning source for critical keys. Never log secret values during verification.

## 11. Secret Rotation and Reload

When a Secret is updated in Kubernetes:

- Environment variables of running containers do not change; Pods must be restarted/recreated.
- Regular Secret volume mounts may update contents after a delay due to kubelet synchronization.
- Secrets mounted via `subPath` do not receive automatic updates via volume projection.
- Applications using `configtree:` do not automatically reload the Environment or rebind beans solely because files changed.
- When using the Spring Cloud Kubernetes API, watch/reload may assist change detection depending on version and settings; verify actual mechanics.

Safe rotation workflow:

1. Issue the new secret in the secret manager/Kubernetes Secret.
2. Confirm Pods receive the new file/value through the distribution mechanism.
3. Restart or trigger a supported reload so the application adopts the new credentials.
4. Verify new connections work and no consumers still use old credentials.
5. Revoke old credentials once the entire workload has transitioned.

Do not revoke old credentials before confirming every client has received and started using the new values. For databases or brokers, a transition window allowing both old and new credentials concurrently may be required for zero-downtime rollouts.

## 12. RBAC and Security Boundaries

When using the Spring Cloud Kubernetes API, the application's service account needs appropriate permissions. Example Role granting read-only access to specific ConfigMaps in a namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime"]
    verbs: ["get"]
```

If reading Secrets is needed, add a separate rule for the `secrets` resource with minimal `resourceNames` scope. Some watch/list operations may require broader permissions and must be confirmed for your exact integration/version; never grant `get,list,watch` across all cluster Secrets by default.

With volume mounts, the Pod spec references a Secret name and Kubernetes delivers its contents into the container. This does not eliminate the need to protect Pod creation/updates: anyone authorized to create Pods in a namespace may be able to mount Secrets that those Pods are permitted to reference. RBAC, admission policies, and workload deployment permissions are all part of the security boundary.

Never write secrets into ConfigMaps, logs, Actuator `env`, crash dumps, or CI output. Protect mounted files with proper filesystem permissions so only the required process can read them.

## 13. Integration Testing

A test suite should cover:

| Scenario | How to Test |
|---|---|
| ConfigMap via environment variables | Inject `APP_REGION` and confirm `Environment`/beans bind properly. |
| ConfigMap mounted as a YAML file | Import the file with `file:` and confirm contents are parsed. |
| Secret mounted via configtree | Create test files named after properties and confirm binding succeeds without printing values to logs. |
| Invalid configtree path | Check optional/mandatory behavior and required property validation. |
| Config Server + configtree coexisting | Assert property source ordering and ownership of each key. |
| Spring Cloud Kubernetes API | Run tests in a cluster or integration environment with matching RBAC; verify exact namespaces/resources. |
| Secret rotation | Update the Secret, verify volume/env behavior, then restart/reload and verify the consumer. |
| Insufficient RBAC permissions | Confirm explicit authorization failure with no fallback to a broader identity. |

Unit tests can use temporary directories to test `configtree:` and Config Data. Kubernetes integration tests must verify actual service accounts, namespaces, and RBAC; never assume local tests run under the same identity as production Pods.

## 14. Boundaries with Kubernetes Learning Content

In the Kubernetes module, focus typically falls on creating ConfigMaps/Secrets, declaring Pod volumes/env, namespaces, RBAC, rollouts, and how kubelet updates projected volumes. In the Spring Cloud Configuration module, focus falls on how a Spring Boot application **loads, resolves, binds, and refreshes** data after Kubernetes supplies it.

| Topic | Kubernetes Focus | Spring Cloud Configuration Focus |
|---|---|---|
| Creating ConfigMaps/Secrets and managing objects | Yes | Uses objects strictly as input sources. |
| Volumes, `env`, `envFrom`, `secretKeyRef` | Yes | Explains impact on property binding. |
| Service accounts, Role/RoleBinding | Yes | Explains permissions needed by Config APIs and tests authorization. |
| `configtree:` and Config Data | Not a Kubernetes mechanism | Yes: Spring Boot reads files into PropertySources. |
| Config Server application/profile/label | No | Yes: remote configuration contract. |
| Precedence across remote config, mounted files, and environment | May touch deployment setup | Yes: Spring Environment and Config Data ordering. |
| RefreshScope, rebinding, and Spring Cloud Bus | No | Yes: configuration lifecycle inside Spring runtime. |

There is no need to repeat all Kubernetes object administration details when a lesson only needs to explain how Spring consumes files or APIs. Conversely, never treat `configtree:` as a Kubernetes feature: it is a Spring Boot capability and can read any suitable directory, including files mounted from other systems.

## 15. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `configtree:` cannot find property | Wrong mount path, filename does not match property key, or file not mounted. | Inspect the container filesystem and filenames. |
| `application.yaml` becomes a single property | Used `configtree:` instead of a file import for YAML. | Use `file:` to parse the document or split each property into its own file. |
| Secret changed but application uses old value | Environment variables do not update or Spring has not reloaded files/property sources. | Restart or implement an appropriate reload mechanism. |
| Secret volume did not update | Mounted via `subPath`, kubelet has not synced yet, or Pod references a different Secret. | Check volume mounts, Pod spec, and propagation delay. |
| Spring Cloud Kubernetes API returns `403` | Service account lacks RBAC or wrong namespace/resource. | Grant least-privilege permissions for the exact resource and namespace. |
| Config Server and ConfigMap both declare a key | Unclear source-of-truth/precedence. | Assign explicit ownership, inspect property source order, and remove unneeded duplicates. |
| Secrets appear in logs or Actuator | Overly broad exposure/debug settings or logging bindings. | Redact sensitive data, restrict endpoints, and never dump Environment. |
| Old secret revoked too early | Rotation incomplete across all replicas. | Use an overlap window, roll out changes, and verify before revoking. |

## 16. Summary

- Config Server, Kubernetes ConfigMaps/Secrets, environment variables, and `configtree:` are distinct sources; establish clear ownership and precedence.
- ConfigMaps are for non-sensitive data; Secrets are for sensitive data, though Base64 is not encryption.
- Kubernetes can mount each key as a file; `configtree:` maps filenames to property keys and file contents to values.
- If mounting an `application.yaml` document, use Config Data `file:` import; `configtree:` does not parse that file as YAML.
- Spring Cloud Kubernetes Config reads ConfigMaps/Secrets via the API and requires a service account/RBAC; mounted volumes/configtree do not require the application to call the Kubernetes API to read files.
- You can combine Config Server with configtree, but you must verify `PropertySource` precedence and avoid ambiguous shared ownership of the same key.
- Secret rotation requires coordinating object updates, volume/process state, reload/restart, and when old credentials are revoked.
- Kubernetes content covers objects/volumes/RBAC; Spring Cloud Configuration content covers how Spring loads, binds, resolves, and refreshes values.

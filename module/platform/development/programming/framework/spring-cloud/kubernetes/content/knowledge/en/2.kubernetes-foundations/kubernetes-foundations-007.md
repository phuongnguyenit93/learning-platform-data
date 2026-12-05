# ConfigMap, Secret, and How Data Enters a Container

Kubernetes provides `ConfigMap` and `Secret` to separate configuration data from application images. `ConfigMap` is suited for non-sensitive configuration data; `Secret` is meant for information that requires tighter access control such as tokens, passwords, or keys. These two resources only store and deliver data inside Kubernetes. The application still must be configured to receive the data, validate values, and apply them at the right time.

For a Spring application running in Kubernetes, data from a `ConfigMap` or `Secret` can enter a container via environment variables, mounted files, or the Kubernetes API called directly by libraries inside the application. Each approach has different operational requirements. In particular, changing a `ConfigMap` or `Secret` does not mean every running Spring bean is already using the new value.

This lesson belongs to the **Kubernetes Foundations** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to choose the right resource type, understand the paths data takes into a container, bind data into Spring Boot configuration, design updates, and grant permissions matching the component using them.

## 1. What Problem Do ConfigMap and Secret Solve?

An application image should be runnable across multiple environments without rebuilding just because a service name, processing limit, or credential changed. `ConfigMap` and `Secret` let manifests supply data per deployment environment.

| Resource | Suitable data | Examples | Key takeaway |
| --- | --- | --- | --- |
| `ConfigMap` | Non-sensitive configuration | Environment name, internal URL without credentials, request limits | Not a secret store |
| `Secret` | Sensitive data requiring access control | Passwords, tokens, API keys, certificates | Base64 in manifests is not encryption |
| Image | Code and safe defaults | JAR file, sensible default values | Do not bake credentials into images |
| Environment variables or volumes | Ways to pass data into containers | Values pulled from `ConfigMap`/`Secret` | Application must read and apply them per chosen method |

`ConfigMap` and `Secret` are namespaced resources. A Pod normally references only resources in the same namespace, unless another mechanism is explicitly designed. Thus, the same `ConfigMap` name in two namespaces can represent two completely different configurations.

`ConfigMap` does not make configuration immutable. `Secret` does not automatically create a credential rotation mechanism either. Storage policies, encryption at rest, auditing, RBAC, and the cluster's update workflow determine the actual level of protection.

## 2. Creating a ConfigMap for Non-Sensitive Data

A `ConfigMap` can store key-value data under the `data` field. Each value in `data` is typically a string:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: shop
data:
  APP_ENV: production
  ORDER_MAX_ITEMS: "20"
  CATALOG_BASE_URL: http://catalog-api
  CATALOG_TIMEOUT: 2s
~~~

Numeric or duration values should still be explicitly represented as strings in YAML. The application will convert them to `int`, `Duration`, or the appropriate domain type. A value that is valid YAML is not guaranteed to be valid for business logic; for example, `ORDER_MAX_ITEMS` may parse as an integer yet still must not be negative.

A `ConfigMap` can also store a file snippet in `data`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-file-settings
  namespace: shop
data:
  application-extra.yaml: |
    order:
      max-items: 20
      catalog-timeout: 2s
    features:
      express-checkout: false
~~~

Storing file content is useful when the application already has a mechanism for reading configuration files. However, clarify whether the application reads the file once at startup or re-reads it at runtime. Kubernetes can update volume contents according to its own mechanism, but it does not force an already initialized Spring bean to reload the file.

Do not place passwords, tokens, or private keys in a `ConfigMap` for convenience. Separating sensitive data into a `Secret` clarifies the permission and audit model, though Secrets must still be protected across storage, transport, logs, and backups.

## 3. Creating a Secret and Understanding Security Limits

A `Secret` can use the `stringData` field to declare plain-text values when creating the resource. The API server converts the data into `data` in the proper format:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: order-credentials
  namespace: shop
type: Opaque
stringData:
  api-token: replace-at-deploy-time
  database-password: replace-at-deploy-time
~~~

The example above is only a structural template. Real credentials should not be committed to a public repository or written directly into shell history. Deployment pipelines can pull values from a secret management system, manifest generators, or an appropriate secret management mechanism.

If using `data` instead of `stringData`, values must be Base64-encoded:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: order-credentials
  namespace: shop
type: Opaque
data:
  api-token: cmVwbGFjZS1hdC1kZXBsb3ktdGltZQ==
~~~

Base64 is only a data encoding representation, not security encryption. Anyone with permission to read the `Secret` or read decoded data inside the Pod can retrieve the value. Restrict `get`, `list`, and `watch` permissions to the minimum needed; avoid emitting Secrets in logs, exception messages, metric labels, or debug endpoints.

`Secret` supports multiple `type` values for different purposes, such as TLS or registry credentials. The type expresses semantics and enables certain supporting behaviors, but it does not replace value validation and protection policies.

When a credential is compromised, changing the value in the `Secret` is only one step. Identify which containers, clients, or services still hold the old copy, when restarts or reloads occur, when the old credential is revoked, and what evidence proves all replicas now use the new credential.

## 4. Approach 1: Injecting Individual Keys into Environment Variables

A key from a `ConfigMap` can be mapped into an environment variable via `configMapKeyRef`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: order-api
          image: registry.example.com/shop/order-api:1.0.0
          env:
            - name: ORDER_MAX_ITEMS
              valueFrom:
                configMapKeyRef:
                  name: order-settings
                  key: ORDER_MAX_ITEMS
            - name: ORDER_CATALOG_TIMEOUT
              valueFrom:
                configMapKeyRef:
                  name: order-settings
                  key: CATALOG_TIMEOUT
            - name: ORDER_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: order-credentials
                  key: api-token
~~~

With `configMapKeyRef` and `secretKeyRef`, the manifest exposes only the specific keys needed by the container. This makes container dependencies explicit and avoids dumping entire resources into the environment when the application only needs a subset.

If a key does not exist, behavior depends on the `optional` field. By default, a missing required reference can prevent the Pod from creating its container successfully. You can set `optional: true` for truly optional data, provided the application has defaults and validates explicitly:

~~~yaml
env:
  - name: ORDER_PROMOTION_MODE
    valueFrom:
      configMapKeyRef:
        name: order-settings
        key: PROMOTION_MODE
        optional: true
~~~

`optional` does not mean the value is always an empty string across all readers. The application must handle an absent variable and distinguish it from an empty string if business rules require it.

For Secrets, environment variables are convenient for applications, yet carry limitations:

- Values live in the process environment and can appear in dumps, diagnostics, or logs emitted by libraries.
- Running containers do not automatically receive new values when a `ConfigMap` or `Secret` is edited.
- Child processes can inherit environment variables if the application spawns subprocesses.
- File-mounting reload mechanisms cannot be used if the application only reads environment variables at startup.

When using environment variables for credentials, restrict access to process environments in debug environments and never print the entire environment when diagnosing errors.

## 5. Approach 2: Injecting Multiple Keys via envFrom

`envFrom` injects every key of a `ConfigMap` or `Secret` into the container's environment:

~~~yaml
containers:
  - name: order-api
    image: registry.example.com/shop/order-api:1.0.0
    envFrom:
      - configMapRef:
          name: order-settings
      - secretRef:
          name: order-credentials
~~~

This approach is concise but creates broad coupling: adding a new key to the `ConfigMap` introduces a new variable into the container; key collisions across sources can cause confusion; and the entire referenced `Secret` enters the process environment.

You can add a `prefix` to avoid name collisions:

~~~yaml
envFrom:
  - configMapRef:
      name: order-settings
    prefix: ORDER_
  - secretRef:
      name: order-credentials
    prefix: CRED_
~~~

Key names must conform to environment variable naming rules and how Spring Boot resolves properties. Keys in a `ConfigMap` containing incompatible characters may not become environment variables as expected. For critical configuration, referencing individual keys via `env` is usually easier to audit than `envFrom`.

Do not use `envFrom` for large Secrets or Secrets containing keys the application does not need. Providing minimal data reduces exposure if the process is inspected or compromised.

## 6. Approach 3: Mounting ConfigMaps and Secrets as Files

Kubernetes can mount keys from a `ConfigMap` or `Secret` as files in a volume:

~~~yaml
volumes:
  - name: order-config
    configMap:
      name: order-file-settings
  - name: order-credentials
    secret:
      secretName: order-credentials
containers:
  - name: order-api
    image: registry.example.com/shop/order-api:1.0.0
    volumeMounts:
      - name: order-config
        mountPath: /etc/order
        readOnly: true
      - name: order-credentials
        mountPath: /var/run/order-secrets
        readOnly: true
~~~

Each key is typically materialized as a file inside the mount directory. For example, key `application-extra.yaml` can appear at `/etc/order/application-extra.yaml`, while `api-token` can appear at `/var/run/order-secrets/api-token`.

You can restrict or rename files using `items`:

~~~yaml
volumes:
  - name: order-config
    configMap:
      name: order-file-settings
      items:
        - key: application-extra.yaml
          path: spring/application.yaml
  - name: order-credentials
    secret:
      secretName: order-credentials
      items:
        - key: api-token
          path: api-token
~~~

File attributes such as `defaultMode` can restrict file read permissions via the volume mechanism. Actual Unix permissions also depend on user, group, `securityContext`, and runtime. Do not rely solely on default file modes to protect Secrets.

File mounts fit when the application or library already supports reading files and can reload them. For TLS certificates, file mounts are also convenient for replacing files on a rotation schedule, though the TLS library still must reload its context or restart the process to use the new certificate.

Do not mount a `Secret` into a broader filesystem path than needed. Use a dedicated `mountPath`, set `readOnly: true`, and avoid letting the application overwrite credential files.

## 7. How ConfigMap and Secret Updates Take Effect

Distinguish the delivery mechanisms:

| Delivery mechanism | When the resource changes | Does the application automatically use the new value? |
| --- | --- | --- |
| Environment variables from `env` or `envFrom` | Running container's environment retains the old value | No; typically requires creating new Pods |
| Volumes from `ConfigMap` or `Secret` | Volume content may be updated by kubelet per Kubernetes mechanics | Only if the application re-reads or has a watcher/reload |
| `subPath` mount | Do not assume files auto-update when the source changes | Usually requires another mount/update design |
| Direct reading via Kubernetes API | Client can read new values on re-query | Depends on caching, read timing, and refresh mechanism |
| Spring refresh | Updating property sources does not auto-update every object | Only beans/components supporting refresh change behavior |

Updating a resource and changing application behavior are two separate events. A verification flow can track:

1. `ConfigMap` or `Secret` holds the new value.
2. Pod or configuration source received the new value.
3. Application read the new value.
4. Business components handling requests are using the new value.
5. All required replicas have transitioned.

With environment variables, rolling out the Deployment is a common way to create new Pods:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        config-revision: "2026-11-24-01"
~~~

A change in the Pod template produces a new Deployment revision. The annotation is only an example rollout trigger; the revision value must be managed by the deployment pipeline. Do not manually edit an individual Pod and treat it as a consistent update for the Deployment.

With volumes, Kubernetes can update file contents after some delay. The application must read files safely, avoid partial reads while files are being swapped, and define behavior when a file is invalid. A new file does not automatically alter an existing connection pool or already instantiated `@ConfigurationProperties` bean.

## 8. Binding Data into Spring Boot

Spring Boot can bind properties from environment variables or files according to naming rules. Example properties class:

~~~java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "order")
public class OrderProperties {

    private int maxItems = 20;
    private Duration catalogTimeout = Duration.ofSeconds(2);

    public int getMaxItems() {
        return maxItems;
    }

    public void setMaxItems(int maxItems) {
        this.maxItems = maxItems;
    }

    public Duration getCatalogTimeout() {
        return catalogTimeout;
    }

    public void setCatalogTimeout(Duration catalogTimeout) {
        this.catalogTimeout = catalogTimeout;
    }
}
~~~

When using environment variables, `ORDER_MAX_ITEMS` typically maps to `order.max-items` under Spring Boot's relaxed binding rules. Having getters and setters only enables binding; it does not grant refresh capability by itself.

In the startup class, register `ConfigurationProperties`, such as with `@ConfigurationPropertiesScan` or the corresponding registration mechanism for your Spring Boot version:

~~~java
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@ConfigurationPropertiesScan
@SpringBootApplication
public class OrderApplication {
}
~~~

Validate data during or after binding:

- `maxItems` must be greater than 0 and have a sensible upper bound.
- `catalogTimeout` must be positive and not exceed system thresholds.
- URLs must use allowed schemes, hostnames, and ports.
- Tokens must never be validated by logging actual values.
- If mandatory properties are missing, the application should fail fast with messages that do not leak secrets.

You can use a file-based `ConfigMap` as an `application.yaml` source, but avoid mixing multiple sources without knowing their precedence order. When a property appears across the image, environment variables, mounted files, and Kubernetes API sources, document the source precedence table before operating in production.

## 9. Direct Kubernetes API Integration and Spring Cloud Kubernetes

A Spring application can use Spring Cloud Kubernetes integrations to read `ConfigMap` or `Secret` via the Kubernetes API and expose them into the Spring `Environment`. This differs from Kubernetes injecting environment variables or mounting volumes:

| Aspect | Kubernetes injection | In-application API reading integration |
| --- | --- | --- |
| Reader | Container runtime/kubelet supplies data | Library inside JVM calls the API server |
| API identity | May not need a mounted token | Needs `ServiceAccount`, token, or corresponding auth mechanism |
| RBAC | No API read permission needed just to consume injected env/volumes | Needs permissions on the read `ConfigMap`/`Secret` |
| Updates | Follows env/volume semantics | Follows read timing, caching, and watch/refresh mechanisms |
| Failure impact | Container can start with already-supplied data | Application may depend on API server at startup or runtime |

If the application only uses `envFrom` or volumes, do not grant Kubernetes API read permissions for `ConfigMap`/`Secret` just because it runs in Kubernetes. If the application uses Spring Cloud Kubernetes to read directly, grant permissions to the exact `ServiceAccount` and namespace.

A `Role` with only `get` may fit a client reading one resource by known name. Change-tracking mechanisms typically require `list` and `watch` on resources, depending on implementation. Do not deduce permission sets from starter names; inspect client behavior and scope permissions to real needs.

Secrets normally need stricter policies than ConfigMaps. An application needing only `ORDER_MAX_ITEMS` should not have permission to read every `Secret` in the namespace. Separating Roles, ServiceAccounts, or workloads by responsibility limits blast radius when errors happen.

## 10. Configuration Watcher and Data Updates

A separately deployed Configuration Watcher can watch for `ConfigMap` or `Secret` changes and send a signal to the application via a chosen mechanism. The watcher does not mutate the application JVM's memory directly. The application must have a receiver for that signal and a mechanism to apply new values.

Flow to verify:

~~~text
ConfigMap or Secret changes
          |
          v
Watcher or watching client receives event
          |
          v
Identify target application and replicas
          |
          v
Send update signal per configured mechanism
          |
          v
Application reloads configuration sources
          |
          v
Refresh-capable beans or components use new values
~~~

If the application still receives configuration from environment variables read at startup, a watcher cannot mutate environment variables of a running container. In that case, a rollout or another reload mechanism is more appropriate.

If a `Secret` containing credentials changes, avoid creating logs containing old and new values. Log only safe metadata such as resource name, revision, or processing timestamp. Management endpoints receiving refresh signals must be authenticated, network-restricted, and protected from end users.

## 11. RBAC and ServiceAccount

If a Pod only uses values injected via env or volumes, it may not need to call the Kubernetes API for configuration. You can disable token automounting for Pods that do not need the API:

~~~yaml
spec:
  serviceAccountName: order-api
  automountServiceAccountToken: false
~~~

`serviceAccountName` here can still serve other purposes, while `automountServiceAccountToken: false` avoids automatically placing an API token onto the container filesystem. If the application uses an in-cluster client to read `ConfigMap` or `Secret`, do not disable the token without replacing it with an appropriate authentication mechanism.

Example permissions to read one named `ConfigMap`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-config-reader
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-settings-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-settings-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-config-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-settings-reader
~~~

The example above does not grant Secret read permissions and is not a permission template for every kind of watch. If the application reads Secrets, add the exact resources and scope needed after confirming requirements. Do not grant permissions on all Secrets merely to avoid deployment errors.

When a `ConfigMap` or `Secret` is referenced in a Pod spec via env or volumes, the kubelet and control plane handle delivering the data using Kubernetes mechanisms. That does not mean the application itself is allowed to call the API to list other resources.

## 12. Secrets in Logs, Debugging, and Backups

Sensitive data can leak in places outside manifests:

- Startup logs printing the entire environment or bound configuration.
- Exceptions containing URLs with username/password or tokens in query strings.
- Actuator or debug endpoints returning property sources.
- Thread dumps, heap dumps, profiling snapshots, or crash dumps.
- Metric labels containing token strings or credential values alongside names.
- Backups, CI/CD artifacts, temporary files, and shell history.
- Container images or layers created in one build step and deleted in a later step.

Applications should mask sensitive values when logging, reference key names instead of values in diagnostics, and restrict management endpoints. Kubernetes Secret permissions must be paired with node access controls, Pod `exec` permissions, and backup retention policies.

Do not verify Secrets by printing them to container stdout. When verification is needed, check key names, bounded length, or a non-reversible fingerprint; avoid fingerprints if they become a weak secret-oracle mechanism.

## 13. Complete Example for an App Using Env and Volumes

The sample below illustrates a `ConfigMap` for non-sensitive settings, a `Secret` for a token, and two distinct delivery paths in one Pod. In real systems, pick one suitable path per piece of data rather than feeding the same value through multiple paths.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: shop
data:
  ORDER_MAX_ITEMS: "20"
  ORDER_CATALOG_TIMEOUT: 2s
---
apiVersion: v1
kind: Secret
metadata:
  name: order-credentials
  namespace: shop
type: Opaque
stringData:
  api-token: replace-at-deploy-time
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: order-api
          image: registry.example.com/shop/order-api:1.0.0
          env:
            - name: ORDER_MAX_ITEMS
              valueFrom:
                configMapKeyRef:
                  name: order-settings
                  key: ORDER_MAX_ITEMS
            - name: ORDER_CATALOG_TIMEOUT
              valueFrom:
                configMapKeyRef:
                  name: order-settings
                  key: CATALOG_TIMEOUT
          volumeMounts:
            - name: api-token
              mountPath: /var/run/order-secrets
              readOnly: true
      volumes:
        - name: api-token
          secret:
            secretName: order-credentials
            items:
              - key: api-token
                path: api-token
~~~

In this sample, limits and timeouts arrive via environment variables; the token arrives via a dedicated file. The application must know the token is at `/var/run/order-secrets/api-token` and read the file safely. The token must never be printed at startup.

If you want to change `ORDER_MAX_ITEMS` at runtime, roll out new Pods or switch to a source and refresh mechanism designed for it. If you want to rotate the token, re-read the file or restart the application depending on what the token-consuming client supports. The manifest alone does not guarantee both data types update simultaneously.

## 14. Choosing a Delivery Method by Requirement

| Question | Usually appropriate choice |
| --- | --- |
| Values only needed at startup? | Environment variables or files with rollout |
| Application already supports reading config files? | Mount `ConfigMap` or `Secret` as files |
| Application only needs a few keys? | `env` with `configMapKeyRef` or `secretKeyRef` |
| Application needs many uniform keys? | `envFrom` with `prefix` or a configuration file |
| Data must change at runtime? | Explicit reload/refresh mechanism; do not rely on env |
| Need to call Kubernetes API directly? | Spring Cloud Kubernetes with minimal RBAC |
| Data is a credential? | `Secret`, narrow permissions, no logging, rotation plan |
| Same config needed across multiple replicas? | Shared resource, verify each replica after updates |

A sound decision specifies the data source, how the application receives it, when it takes effect, and how it is changed or revoked. Simply saying "use ConfigMap" does not state whether the application receives it via env, volume, or API.

## 15. Troubleshooting Common Errors

| Symptom | Possible cause | Check first |
| --- | --- | --- |
| Pod fails to create container | Missing required `ConfigMap`/`Secret` or key | Resource name, namespace, key name, `optional` field |
| Environment variable is empty or missing | Wrong key name or unsuitable `envFrom` | Pod manifest, actual keys, variable naming rules |
| Mounted file is missing | Wrong `volume` or `volumeMount` | Volume name, `mountPath`, key, and read permissions |
| `ConfigMap` changed but app uses old value | Using environment or bean did not refresh | Delivery method, Pod creation time, reload mechanism |
| Application gets 403 reading API | Wrong `ServiceAccount` or `RoleBinding` | Pod identity, namespace, verbs, and resources |
| `Secret` leaked in logs | Overly broad config or debug logging | Startup logs, exceptions, Actuator, dumps |
| Watcher Running yet behavior unchanged | App missed signal or bean did not refresh | Events, delivery path, endpoint, beans, and replicas |
| Config parses yet app behaves wrongly | Business-invalid value | Validation, defaults, time units, bounds |

When investigating, first determine which path the data takes. Do not edit RBAC if the application only uses environment variables and the actual bug is a misspelled `ConfigMap` key. Nor should you restart every Pod if the application needs to re-read files without a reload mechanism; restarting only hides a gap in the update design.

## 16. Deployment Checklist

Before deploying a Spring application with `ConfigMap` and `Secret`, check:

- Non-sensitive and sensitive data are separated into the proper resource types.
- Secrets do not contain real credentials in repositories or CI/CD logs.
- Resource names and namespaces in the Pod spec are accurate.
- Referenced keys exist and behavior when missing is explicit.
- Environment variable names match the properties Spring Boot binds.
- Mounted files have the right paths, permissions, and user/group settings.
- The application does not log Secrets or the entire environment.
- It is decided whether data takes effect at startup or can change at runtime.
- A rollout or refresh mechanism matches the chosen delivery method.
- If reading the API directly, `ServiceAccount` and RBAC hold only required permissions.
- `automountServiceAccountToken` is disabled when the Pod does not need to call the Kubernetes API.
- A credential rotation and old-value revocation plan exists.
- Verification evidence confirms new values on every replica after updates.
- Management endpoints and refresh mechanisms are authenticated and network-restricted.
- Probes do not trigger mass restarts simply because configuration or dependencies fail temporarily.

## 17. Self-Check

1. When should you use a `ConfigMap` and when should you use a `Secret`?
2. Why is Base64 in a `Secret`'s `data` field not encryption?
3. What are the operational differences between `env`, `envFrom`, and volume mounts?
4. Why does editing a `ConfigMap` not change environment variables in a running container?
5. If a mounted `Secret` file has updated, why might a Spring bean still hold the old credential?
6. When an application uses Spring Cloud Kubernetes to read Secrets via the API, which permissions does the `ServiceAccount` need?
7. Why can a Pod that only consumes a `ConfigMap` via `env` disable `automountServiceAccountToken`?
8. When is Configuration Watcher useful, and what still must be configured inside the application?
9. What evidence proves every replica is using the new configuration?
10. Where outside manifests can a `Secret` be exposed?

`ConfigMap` and `Secret` are only part of the configuration path. Start from the application's requirements: which data is needed, whether it arrives via env, file, or API, when it takes effect, and how it is updated or revoked. With Spring Cloud Kubernetes, add API-reading integrations or Configuration Watcher only when they solve a concrete need; at the same time, keep RBAC, logging, probes, and the update workflow aligned in one operational design.

# Supplying Configuration via Environment Variables, Files, or Configuration Services

## 1. Why Separate Configuration from Application Images?

A container image should be able to run in development, testing, and production environments without needing a rebuild simply because a database URL, log level, or service name changes. These values are deployment configuration—they depend on the environment and typically change independently of source code.

Some values are also sensitive, such as database passwords, access tokens, private keys, or certificates. These values must be managed as secrets, with stricter access controls and lifecycle policies than ordinary configuration.

In Kubernetes, workloads can receive configuration in three main ways:

- **Environment variables:** pass values into the process when the container is created. Suitable for short, simple values when the application already supports reading environment variables.
- **Mounted files:** place configuration or secrets into the container's filesystem. Suitable for multi-line configurations, YAML/JSON formats, certificates, and applications that read configuration from files.
- **External configuration service:** the application queries an endpoint or SDK to fetch configuration at startup or runtime. Suitable when centralized management, versioned distribution, dynamic updates, or integration with a dedicated configuration/secret management system is needed.

Kubernetes provides ConfigMaps and Secrets to store and distribute basic configuration data. A centralized configuration service or external secret manager is an additional component deployed by the organization; it does not appear automatically simply because a cluster runs Kubernetes.

## 2. Choosing the Right Configuration Delivery Method

| Delivery Method | Mechanism | Advantages | Limitations to Consider |
|---|---|---|---|
| Environment variables | `env`, `envFrom`, `configMapKeyRef`, `secretKeyRef` | Simple, easy to integrate with processes and manifests | Values are captured when the container is created; changes usually require recreating Pods |
| Mounted files | ConfigMap/Secret volumes or CSI-provided volumes | Preserves file structure, suits certificates and multi-line config | Application must read files; updates have latency and require a reload mechanism |
| Configuration service | Application calls API/SDK to retrieve configuration from an external system | Enables centralized management, authorization, versioning, and refresh | Adds network dependency, authentication, caching, timeouts, and unavailable-service handling |

Multiple methods can be combined in the same workload. For example, `LOG_LEVEL` can be passed via an environment variable, `application.yaml` mounted from a ConfigMap, and a database certificate mounted from a Secret or external secret provider.

Distinguish **configuration** from **secrets**. Non-sensitive configuration such as queue names, feature flags, or log levels can be stored in a ConfigMap. Passwords, tokens, and private keys must be protected as Secrets or managed in a secret manager. Do not place secrets in ConfigMaps, images, command lines, or logs merely because an application expects a string.

## 3. ConfigMaps and Secrets in Kubernetes

### ConfigMap

A ConfigMap stores non-sensitive configuration data as key/value pairs or file contents. It is a namespaced object; Pods reference ConfigMaps within the same namespace.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config
  namespace: production
data:
  LOG_LEVEL: "info"
  FEATURE_NEW_CHECKOUT: "false"
  application.yaml: |
    server:
      port: 8080
    database:
      host: orders-db.production.svc
      port: 5432
    retry:
      maxAttempts: 4
      backoffMs: 250
```

Keys in `data` contain UTF-8 strings. ConfigMaps also have a `binaryData` field for Base64-encoded binary content. ConfigMaps are suitable for configuration data that can be visible to anyone with read permissions in the namespace; they are not a secret store.

### Secret

A Secret stores sensitive data such as passwords, tokens, or certificates. Data in the `data` field is represented in Base64; Base64 is only an encoding representation, not security encryption.

You can use `stringData` when creating a Secret to supply plaintext strings; the API server converts the data into the appropriate storage format. `stringData` is a write-only convenience field, not a place to read values back after storage.

Illustrative structure example—the values below are placeholders and not real credentials:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db
  namespace: production
type: Opaque
stringData:
  username: REPLACE_WITH_USERNAME
  password: REPLACE_WITH_PASSWORD
```

Common Secret types:

| Type | Purpose |
|---|---|
| `Opaque` | Arbitrary user-defined data such as usernames, passwords, or tokens |
| `kubernetes.io/tls` | Contains `tls.crt` and `tls.key` for TLS certificates |
| `kubernetes.io/dockerconfigjson` | Authentication credentials for container registries |

Do not commit Secrets containing real values into Git. In production environments, create or sync Secrets from controlled pipelines, secret management systems, or secure provisioning workflows. Restrict which users and workloads have read access to Secrets.

ConfigMaps and Secrets typically have an object size limit of around 1 MiB. Do not use them to store large files, datasets, or artifacts; use object storage or appropriate volumes instead.

## 4. Supplying Configuration via Environment Variables

Environment variables are suitable for scalar configuration such as URLs, ports, log levels, feature flags, and profile names. Values can be set directly in the manifest or referenced per key from a ConfigMap/Secret.

Example Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example/orders-api:1.4.0
          env:
            - name: LOG_LEVEL
              valueFrom:
                configMapKeyRef:
                  name: orders-config
                  key: LOG_LEVEL
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: password
```

`configMapKeyRef` and `secretKeyRef` retrieve a specific key. If a required key or object does not exist, container creation can fail; `optional: true` allows the workload to proceed when that value is absent. Only use optional when the application has safe defaults or knows how to handle missing configuration.

### Using `envFrom`

When you want to inject multiple keys into a container's environment, you can use `envFrom`:

```yaml
containers:
  - name: api
    image: example/orders-api:1.4.0
    envFrom:
      - configMapRef:
          name: orders-config
          prefix: APP_
      - secretRef:
          name: orders-db
          prefix: DB_
```

Keys from the ConfigMap/Secret are injected into the environment with the corresponding prefix. For example, `LOG_LEVEL` becomes `APP_LOG_LEVEL`, and `password` becomes `DB_password`. Avoid variable name collisions and clearly control which variables can override others.

The advantage of environment variables is that the process reads them immediately upon startup. The downside is that a running process's environment does not update automatically when the ConfigMap or Secret is modified. Kubelet does not mutate environment variables of running containers. For a process to receive new values, new containers/Pods must be created or the application must retrieve configuration via another mechanism.

Environment variables can also appear in process dumps, diagnostic endpoints, or logs if the application prints its entire environment. Do not log secrets and restrict access to debug/exec tools inside Pods.

## 5. Supplying Configuration via Mounted Files

When an application needs structured configuration files, a ConfigMap can be mounted as a volume. Each key can become a file; keys with multi-line contents are commonly used as YAML, JSON, or properties files.

Example Deployment mounting `application.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example/orders-api:1.4.0
          volumeMounts:
            - name: app-config
              mountPath: /etc/orders
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: orders-config
            items:
              - key: application.yaml
                path: application.yaml
```

The container reads configuration at `/etc/orders/application.yaml`. A Secret can be mounted similarly:

```yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db
      items:
        - key: username
          path: username
        - key: password
          path: password
containers:
  - name: api
    image: example/orders-api:1.4.0
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/orders/db
        readOnly: true
```

The application can read username and password from two files in `/var/run/orders/db`. With Secret volumes, Kubernetes provides contents as files; file permissions and `defaultMode` must be configured appropriately for the process UID/GID. Do not bake secret files into images or copy them to unprotected locations.

### Volume Update Behavior

When data in a ConfigMap or Secret changes, kubelet can update mounted volume contents after a delay. That delay depends on kubelet's sync period and caching mechanism. The application must re-read the files or support reloading to use the new configuration.

There are two important exceptions:

- Values passed into environment variables are not updated in running processes.
- Volumes mounted using `subPath` do not receive automatic updates from ConfigMaps or Secrets.

Therefore, if an application needs to reload configuration, mount the entire directory or use an explicit reload mechanism. If the application only reads files at startup, roll out Pods after configuration changes.

## 6. Fetching Configuration from an External Configuration Service

For systems with many applications, environments, and operations teams, configuration can be stored in a centralized service. Applications connect to this service via API or SDK to fetch configuration by application, environment, tenant, or version.

A general flow:

```mermaid
sequenceDiagram
    participant App as Container application
    participant K8s as Kubernetes
    participant Config as Configuration service
    participant Secret as Secret manager
    App->>K8s: Read endpoint/profile from env or file
    App->>Config: Authenticate and request configuration
    Config-->>App: Return configuration by profile/version
    App->>Secret: Request secret or credential
    Secret-->>App: Return authorized secret
    App->>App: Validate and apply configuration
```

A configuration service can provide:

- Per-environment configuration such as development, staging, and production.
- Configuration by application, tenant, region, or version.
- Versioning, audit trails, and change approvals.
- Change distribution via polling, watch, events, or push.
- Rollback to a previous configuration version.

A secret manager focuses on managing secrets, often adding rotation, leases, auditing, and credential issuance policies. A single platform may provide both capabilities, but you should keep a clear boundary between ordinary configuration and secrets.

### Application Design When Depending on a Configuration Service

The configuration service becomes an application dependency. You must decide clearly:

1. **Fetch configuration at startup or runtime:** if startup strictly requires configuration, readiness should reflect initialization state; if running from cache is permitted, clearly define defaults and last-known-good configuration.
2. **Timeouts and retries:** set finite timeouts and retries with backoff and jitter; avoid having many Pods retry simultaneously and overload the configuration service.
3. **Caching:** cache validated configuration to reduce network dependency; do not overwrite active configuration with a newly fetched copy that has not yet been parsed and validated successfully.
4. **Consistency:** attach a version or revision to configuration so you can observe which Pod is using which version.
5. **Authentication:** use workload identity, mTLS, or short-lived tokens per platform mechanisms; do not embed long-lived credentials in images.
6. **Safe reload:** parse, check schemas, and validate before applying; if new configuration is invalid, continue using last-known-good and emit alerts.

If the configuration service goes down, the application may continue with cached configuration, run in degraded mode, or fail to start. This behavior must be designed upfront; never let an infinite timeout hang a container during startup.

## 7. Choosing a Delivery Method per Data Type

| Data | Common Suitable Method | Reason |
|---|---|---|
| Log level, simple feature flags | Environment variable or ConfigMap file | Easy to deploy, low sensitivity |
| Multi-line YAML/JSON config files | ConfigMap volume | Preserves structure and easy to inspect |
| Database passwords, API tokens | Secret volume, Secret reference, or external secret manager | Requires access control and rotation |
| TLS certificates/private keys | Secret volume or CSI secret store | Applications typically require certificate/key files |
| Frequently changing per-tenant config | External configuration service | Requires centralized distribution and versioning |
| Short-lived or auto-rotated credentials | External secret manager/workload identity | Avoids storing long-lived credentials in manifests |

No single delivery method fits every kind of data. Choose based on format, rate of change, reload requirements, sensitivity, and behavior when the configuration source is unavailable.

## 8. Managing Configuration Changes and Rollouts

A configuration change can alter application behavior just like an image change. Manage it as part of a release:

- Store non-sensitive configuration in Git or a reviewed configuration management system.
- Store secrets in a secret manager or secure release pipeline; never commit real values.
- Attach a version/revision to configuration and record which version the application is running.
- Validate configuration before rollout: schema, data types, URLs, ports, limits, and dependencies.
- Deploy incrementally across Pod subsets or canary releases if a change has broad impact.
- Maintain the ability to roll back to a known-good configuration.

### Immutable ConfigMaps/Secrets and Versioned Names

Kubernetes supports `immutable: true` for ConfigMaps and Secrets. When marked immutable, data cannot be edited; making a change requires creating a new object. You can name objects by version, such as `orders-config-v4`, and update the Pod template to reference the new name.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-v4
  namespace: production
immutable: true
data:
  LOG_LEVEL: "info"
  application.yaml: |
    server:
      port: 8080
```

When you update the Deployment to use `orders-config-v4`, the Pod template changes and the Deployment triggers a new rollout. This ties configuration explicitly to the workload version, making inspection and rollback straightforward. Ensure a cleanup process removes old versioned objects once no Pods reference them.

If you use a fixed ConfigMap name and modify its contents, the Deployment does not automatically roll out just because ConfigMap data changed. You can use a checksum annotation in the Pod template or a dedicated reload controller to trigger rollouts. For Secrets, follow a similar process to avoid old and new Pods using different credentials unexpectedly.

## 9. Securing Configuration and Secrets

Secrets are sensitive API objects, yet they do not automatically solve all security concerns. Protection is needed from creation, storage, distribution, and usage through revocation:

- **RBAC least privilege:** grant Secret read access only to service accounts and operators that genuinely need it. Permission to create Pods in a namespace must also be controlled, because anyone able to create Pods can typically find ways for a Pod to read Secrets in that namespace.
- **Encryption at rest:** configure encryption for Secret data in etcd using the cluster's encryption at rest/KMS mechanism. Never treat Base64 as encryption.
- **Audit:** track who creates, modifies, reads, or deletes Secrets, and who deploys workloads referencing them.
- **Prevent value exposure:** do not print environments, Secret YAML, tokens, passwords, or private keys into logs, CI outputs, shell history, or tickets.
- **Rotation:** set credential lifetimes, processes for issuing new credentials, updating workloads, and revoking old credentials.
- **Workload identity:** prefer granting permissions via workload identity and short-lived credentials rather than a shared long-lived key.
- **Environment isolation:** never reuse production secrets in development or staging.
- **File permissions:** mount read-only when appropriate, restrict UID/GID, and grant read permissions only to the process that needs them.

Kubernetes Secret volumes are handled as sensitive data and should not be treated like ordinary directories. When using an external secret manager or the CSI Secrets Store Driver, verify authentication mechanisms, node/workload permissions, syncing, rotation, and how data is stored on nodes.

## 10. Troubleshooting When an Application Fails to Receive Configuration

Trace from the configuration source to the running process:

### Step 1: Verify the Object Exists

```bash
# View only object names and status, avoid printing Secret data
kubectl get configmap orders-config -n production
kubectl get secret orders-db -n production

# View Pods and container status
kubectl get pods -n production -l app=orders-api -o wide
```

For Secrets, do not run commands that dump full YAML to shared terminals or logs. If you need to verify keys, use controlled metadata/key-name checks without printing values.

### Step 2: Check References in the Pod Template

```bash
# Check configuration references in the Deployment
kubectl describe deployment orders-api -n production

# Check Pod events for missing ConfigMap/Secret or key errors
kubectl describe pod <pod-name> -n production
```

Check the namespace, object name, key names, `env`, `envFrom`, volumes, `items`, and mount paths. A Pod may stay in `CreateContainerConfigError` if a required object or key does not exist.

### Step 3: Safely Inspect Values Inside the Container

For non-sensitive configuration, you can inspect environment variables or mounted files. For Secrets, only verify that the file exists, its permissions, and metadata; do not `cat` values into a shared terminal.

```bash
# Check non-sensitive config files
kubectl exec -n production <pod-name> -- ls -l /etc/orders

# Check whether the process sees a non-sensitive variable
kubectl exec -n production <pod-name> -- printenv LOG_LEVEL
```

### Step 4: Check Updates and Reloads

If a ConfigMap/Secret has changed but the application still uses old values, check the delivery method:

- Environment variable: create a new Pod so the process receives the new value.
- Volume mount: check whether kubelet has updated the projection and whether the application re-reads the file.
- `subPath`: updating the object does not automatically update files mounted via subPath.
- External config service: check connectivity, authentication, version, caching, polling/watching, and parse errors.

### Step 5: Check External Source Errors

If using a configuration service or secret manager, check DNS, network policies, TLS, service account/workload identity, token expiry, rate limits, timeouts, and provider-side logs. Never include tokens or responses containing secrets in logs when enabling debug mode.

## 11. Common Symptoms and Troubleshooting Approaches

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `CreateContainerConfigError` | Missing ConfigMap/Secret or required key | Pod events, namespace, object name, and keys |
| App uses old value after editing ConfigMap | Value supplied via env or app has not reloaded file | Pod creation time, volume projection, reload logic |
| Mounted file does not change | Mounted via `subPath`, kubelet has not synced, or app holds old file handle | Pod volumeMount, kubelet sync, and how the process opens files |
| Container starts but lacks variables | Wrong key, `envFrom`/prefix issue, or missing optional source | Deployment spec and process environment |
| Cannot read Secret file | Mismatched UID/GID, mode, or security context | Volume mode, `defaultMode`, `fsGroup`, and process permissions |
| Some Pods use different config versions | Incomplete rollout or Pods referencing different objects/versions | Pod template, ReplicaSets, config versions |
| Cannot fetch external config | DNS, egress, TLS, auth, or provider unavailable | NetworkPolicy, logs, identity, and provider health |
| Credentials expire after some time | No rotation/reload or client keeps stale credentials | Secret version, rotation schedule, and app reload |

## 12. Practical Scenario: Safely Changing Database Configuration

The `orders-api` service runs three replicas. Initially, Pods read the database endpoint and log level from a ConfigMap, while username/password come from a Secret. The operations team needs to switch the database to a new endpoint and rotate the password.

A controlled procedure:

1. Create a new ConfigMap version with the new database endpoint; validate hostname, port, and profile.
2. Issue new credentials via the secret manager or secure workflow; update the Secret/version the workload will reference.
3. Ensure the database accepts the new credentials during the transition; if possible, keep both old and new credentials active during an overlap window.
4. Update the Pod template to reference the new ConfigMap/Secret version or trigger a controlled rollout.
5. Monitor readiness, database connections, error rates, latency, and logs across each replica.
6. Once all new Pods are operating stably, revoke the old credentials.
7. Maintain rollback capability according to plan; do not roll back to revoked credentials or an invalid endpoint.

If the application reads configuration from files and supports reloading, it may be possible to update without restarting every Pod, provided you verify that the application applies configuration atomically and handles errors properly. For environment variables, a Pod rollout is the standard way for processes to receive new values.

## 13. Design Principles

- Keep environment-specific configuration out of images; the same image should run across multiple environments.
- Choose env vars for short values, files for multi-line structures, and external services for centralized/versioned/refresh needs.
- Use ConfigMaps for non-sensitive data and Secrets/secret managers for credentials.
- Define a clear precedence order across application defaults, files, environment variables, and configuration services; avoid having two sources control the same value without rules.
- Validate configuration before applying; never replace working configuration with invalid content.
- Specify behavior when the configuration source is unavailable: fail fast, use cache, or enter degraded mode.
- Version configuration, observe running versions, and maintain a rollback procedure.
- Never print or commit secrets; restrict RBAC, enable encryption at rest, and rotate credentials.
- Design reload behavior explicitly: env vars need new Pods, volumes need application re-reads, and external services need refresh/caching.
- Monitor parse errors, missing keys, config age, last refresh time, version, and authentication errors.

## 14. Self-Check

1. When should configuration be supplied via environment variables vs. mounted files?
2. How do ConfigMaps and Secrets differ in purpose and data protection?
3. Why does changing a ConfigMap not change environment variables in a running container?
4. Does a ConfigMap/Secret volume cause an application to load new configuration immediately?
5. Why do files mounted via `subPath` not receive automatic updates?
6. What benefits does an external configuration service bring, and what dependencies does it introduce?
7. Why is Base64 in a Secret not considered security encryption?
8. What risk does someone with permission to create Pods in a namespace pose to Secrets?
9. During credential rotation, why are an overlap window and observation needed before revoking the old value?
10. If a configuration provider goes down, how should an application handle caching, timeouts, and readiness?

**Suggested Answers:**

1. Environment variables suit short values read at process startup; files suit structured configuration, certificates, or multi-line content.
2. ConfigMaps store non-sensitive configuration. Secrets are for sensitive data and require strict RBAC, encryption at rest, auditing, and rotation.
3. Environment variables are assigned when a container is created; running processes do not receive updates from Kubernetes.
4. Kubelet updates volume projections after a delay, but the application must re-read/reload the files. Without reloading, the process continues using old configuration.
5. `subPath` mounts a single file or subdirectory using a mechanism that does not track projection updates from the ConfigMap/Secret source.
6. External services support centralization, versioning, auditing, and refresh; in return, the application depends on networking, authentication, caching, and provider availability.
7. Base64 only converts data representation; anyone holding the data can decode it without a secret key.
8. A user who can create Pods can declare a Pod that mounts Secrets in the same namespace and read their contents via a process; therefore Pod creation permissions must also be controlled.
9. Overlap gives old and new replicas time to transition to the new credentials without disruption; only revoke old credentials after confirming no workloads still use them.
10. Set finite timeouts/retries, cache validated configuration, decide whether to use last-known-good or fail startup, and let readiness reflect actual serving capability.

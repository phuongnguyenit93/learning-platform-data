# Evaluating When Configuration Updates Require a Reload or a New Workload

Applications in a cluster typically receive configuration and credentials from ConfigMaps, Secrets, environment variables, or mounted files. When these values change, Kubernetes can deliver new data for certain configuration methods, yet a running process does not always detect and apply the new values automatically.

Deciding whether to **reload configuration** or **create a new workload** depends on how the application reads configuration and how Kubernetes injects data into containers. If the application supports re-reading files or handling reload signals, updates may work without replacing Pods in some cases. If configuration is supplied via environment variables, or if the application reads configuration only at startup, recreating containers/Pods is necessary for processes to receive the new values.

## 1. Distinguishing Configuration Source, Delivered Data, and Process State

When a configuration value changes, three distinct steps occur:

1. **Configuration source updated:** ConfigMap, Secret, or configuration management system receives the new value.
2. **Data reaches the container:** kubelet updates mounted volumes, or a new Pod is created with new environment variables.
3. **Application applies the value:** the process re-reads files, handles a signal, calls a reload API, or restarts to load the configuration.

These three steps do not happen simultaneously. Updating a ConfigMap does not mean the application is already using the new value. Similarly, a changed file inside a volume does not guarantee the process has re-read the file or updated its in-memory state.

| Question | If the Answer Is Yes | Usually Appropriate Action |
| --- | --- | --- |
| Does the app read config from mounted files and support watch/reload? | Files can update when kubelet syncs the volume | Wait for the update, trigger/allow app reload, and verify it took effect |
| Does the app read config from environment variables? | Values are captured when the container starts | Create new containers/Pods to pick up new values |
| Does the app read config only once at startup? | Changing files will not alter in-memory config | Restart the workload or use an app-provided reload mechanism |
| Does the change affect listeners, libraries, or runtime structures that cannot hot-swap? | Reloading may not suffice | Create a new workload via a controlled rollout |
| Does a new Secret replace certificates or credentials in connection pools? | App must load credentials and open new connections | Controlled reload or rollout, verify connections, then revoke old credentials |

## 2. How Do ConfigMaps and Secrets Deliver Data?

### 2.1. ConfigMaps for Non-Secret Configuration

ConfigMaps store configuration values that do not need secrecy, such as environment names, service endpoints, feature parameters, or configuration files. ConfigMaps can supply data to containers via environment variables or volumes.

Example ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-config
data:
  LOG_LEVEL: "info"
  FEATURE_SEARCH: "true"
  app.yaml: |
    server:
      port: 8080
    database:
      host: db.data.svc.cluster.local
      port: 5432
```

Do not store passwords, tokens, private keys, or authentication data in ConfigMaps. Those values belong in Secrets or a dedicated secret management system.

### 2.2. Secrets for Sensitive Data

Secrets store information such as passwords, tokens, certificates, or keys. Kubernetes supports passing Secrets into containers via environment variables or volumes.

Example declarative Secret with values Base64-encoded for YAML representation:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: api-credentials
type: Opaque
data:
  username: YXBpLXVzZXI=
  password: cGxhY2Vob2xkZXItcGFzc3dvcmQ=
```

Base64 is only a representation encoding, not security encryption. Do not put real secrets into Git or documentation examples. In real environments, use secret management tools and proper provisioning workflows, and configure encryption at rest for Secret data stored in etcd.

### 2.3. Supplying via Environment Variables

A Pod can reference a key in a ConfigMap or Secret:

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: api-config
        key: LOG_LEVEL
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: api-credentials
        key: password
```

When a container starts, the runtime sets up the environment for the process. If the ConfigMap or Secret changes afterward, the running process's environment is not updated. New Pods created after the data source changes will receive the new values.

This also holds true when using `envFrom` to load multiple keys. If an application gets configuration from environment variables, roll out the workload so new containers are created with the updated environment.

### 2.4. Supplying via Volumes

ConfigMaps or Secrets can be mounted as files inside a container:

```yaml
volumes:
  - name: app-config
    configMap:
      name: api-config
containers:
  - name: api
    image: example/api:1.0
    volumeMounts:
      - name: app-config
        mountPath: /etc/api-config
        readOnly: true
```

Keys in the ConfigMap become files inside the mount directory. When the ConfigMap is updated, kubelet can update volume contents after a sync delay. Secret volumes behave similarly when Secrets are updated.

The application must re-read the files itself or implement a reload mechanism. If the application reads `/etc/api-config/app.yaml` only at startup and holds all configuration in memory, new file contents will not automatically alter process state.

## 3. When Are Mounted Volumes Updated?

For standard mounted ConfigMap/Secret volumes, kubelet syncs updated data to nodes based on its sync interval and caching mechanism. How long it takes for changes to appear in the container depends on kubelet configuration, cache strategy, and sync periods; never assume changes take effect instantaneously.

Kubelet typically implements volume updates atomically: a new data directory is prepared and the `..data` symlink is switched to the new version. Therefore, applications should reopen files by path upon detecting changes rather than holding onto an old file descriptor indefinitely.

If an application uses a file watcher, check how the watcher monitors directories and symlinks. A watcher tracking only the old file's inode may miss that a new file has replaced it. Safe implementations usually watch the mount directory, detect changes, reopen the file, parse the full new configuration, and apply it only if validation passes.

### 3.1. `subPath` Does Not Receive Automatic Updates

When a ConfigMap or Secret key is mounted using `subPath`, mounted contents do not update when the ConfigMap/Secret source changes. If a workload uses `subPath`, you must recreate Pods or switch to a standard volume mount if the application needs updates without restarting.

Example mounting a file with `subPath`:

```yaml
volumeMounts:
  - name: app-config
    mountPath: /etc/api/app.yaml
    subPath: app.yaml
    readOnly: true
```

In this example, do not expect the file inside the container to change automatically when the ConfigMap changes. Plan a Pod rollout or change the mount method.

### 3.2. `immutable: true`

ConfigMaps and Secrets can be marked `immutable: true`. Data then cannot be modified after creation. This reduces the risk of unintended changes and can lower watch load on kubelet/the API server.

If contents need to change, create a new ConfigMap/Secret with a new name or version, update references in the Pod template, and roll out the workload. Avoid reusing the same mutable name for multiple versions of critical configuration if reliable rollback is required.

## 4. How Do Hot Reloads and Workload Restarts Differ?

### 4.1. Hot Reload

Hot reloading is when an application re-reads configuration while the process continues running. Mechanisms can include:

- Watching configuration files for changes.
- Receiving a signal such as `SIGHUP` and re-reading configuration.
- Receiving commands through an admin endpoint or internal API.
- Using a sidecar/agent to notify the application when configuration updates.

Reloading is only suitable if the application supports it and can apply configuration safely. The application should parse and validate the entire new configuration before replacing the active one. If the new configuration is invalid, retain the old configuration and log an error; avoid partial application that leaves the process inconsistent.

Not all configuration types can be reloaded. For example, changing a listener port, thread pool structure, drivers, TLS libraries, or startup-initialized settings may require reinitializing components or restarting the process.

### 4.2. Restarting Processes or Containers

Restarting terminates the process/container and starts it again. It fits when:

- The application reads configuration only at startup.
- Configuration is supplied via environment variables.
- Changes affect components initialized only once.
- Credentials, certificates, or connection pools must be replaced through a controlled workflow.
- No reliable reload mechanism exists.

Restarting a container within the same Pod and replacing a Pod are two different levels of action. Kubelet can restart a container per its restart policy; the Pod may keep its UID and node. A Deployment rollout typically creates new Pods with new UIDs, scheduled onto nodes, receiving fresh configuration from the Pod template.

### 4.3. Deployment Rollouts

A Deployment manages ReplicaSets and Pods. When the Pod template changes, the Deployment creates a new ReplicaSet and replaces Pods according to its rollout strategy. Changing a referenced ConfigMap/Secret does not automatically modify the Pod template, so a Deployment does not necessarily roll out just because ConfigMap/Secret data changed.

You can trigger a rollout by changing the ConfigMap/Secret version in the Pod template or adding a checksum annotation. Example:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "<sha256-of-config-content>"
    spec:
      containers:
        - name: api
          image: example/api:1.0
          envFrom:
            - configMapRef:
                name: api-config-v3
```

When configuration contents change, the build/deploy system can recompute the checksum or update the versioned ConfigMap name. The Pod template changes, causing the Deployment to create a new ReplicaSet. The checksum value in the example is a placeholder; pipelines must compute it from actual configuration contents rather than using a fixed string.

You can trigger a manual rollout:

```bash
kubectl rollout restart deployment/api -n production
kubectl rollout status deployment/api -n production
```

`rollout restart` updates an annotation in the Pod template to trigger a rollout. New Pods read the ConfigMap/Secret data referenced at creation time. Before rolling out, confirm the new configuration is valid and readiness probes accurately reflect serving readiness.

## 5. Deciding Reload vs. Rollout by Delivery Method

| Delivery Method | Do Source Changes Reach Running Containers Automatically? | Does the Process Apply Them Automatically? | Usually Required Action |
| --- | --- | --- | --- |
| ConfigMap via environment variable | No | No | Pod/container rollout |
| Secret via environment variable | No | No | Pod/container rollout |
| Standard ConfigMap volume | Yes, after kubelet sync interval | No, unless app supports reload | Wait for file update then reload; if unsupported, roll out |
| Standard Secret volume | Yes, after kubelet sync interval | No, unless app supports reload | Reload credentials/certificates or roll out |
| ConfigMap/Secret volume using `subPath` | Does not update automatically | No | Roll out Pods or change mount method |
| `immutable: true` ConfigMap/Secret | Cannot edit data in place | No | Create new resource version and update Pod template |
| External secret/config agent writing files | Depends on agent and mount method | Depends on app | Use watcher/reload or restart per agent design |

Never decide based solely on resource type. You must know how the application reads data, whether it supports reloading, and whether new configuration can be applied while the process continues serving.

## 6. Secret and Certificate Rotation

Rotation means replacing credentials or keys periodically or after an incident. The workflow must avoid any window where the application cannot authenticate to dependent services.

A rotation workflow can include:

1. Create new credentials in the target system while allowing old credentials to continue working during a transition window if supported.
2. Update the Secret or external secret manager with the new credentials.
3. Wait for volumes to update, or roll out Pods if credentials are loaded via environment variables or read only at startup.
4. Have the application load the new credentials, recreating connection pools or TLS contexts as needed.
5. Verify that new requests, database connections, and background jobs succeed using the new credentials.
6. Revoke old credentials once all consumers have switched over.

If old credentials are revoked before every Pod loads the new values, some replicas may keep using old credentials and fail authentication. For TLS certificates, updating certificate files does not automatically cause a running server to reload certificates; use the server's reload API or roll out Pods.

Secret rotation must also account for client caches, connection pools, established sessions, and token lifetimes. Changing a file does not automatically switch the identity of existing open connections.

## 7. Protecting ConfigMaps, Secrets, and Processes

### 7.1. Least-Privilege Access

RBAC controls who can read or modify ConfigMaps/Secrets via the Kubernetes API. `get`, `list`, or `watch` on Secrets can expose sensitive data across a namespace. Grant permissions by namespace and specific role; avoid granting read access to all Secrets if a workload or operator needs only specific ones.

Pods should mount only required Secrets into the specific containers that need them. Do not inject every Secret into every container via `envFrom` if only one process needs a single key. Avoid printing environments, Secret contents, or commands containing credentials into logs and monitoring systems.

### 7.2. Encryption at Rest and in Transit

Secrets are stored in etcd; Base64 is not encryption. Configure encryption at rest for sensitive data in the datastore, protect etcd backups, and restrict node/control plane access. When using an external secret manager, protect workload identity and the communication channel to that service.

Credentials should travel over secure channels, rotate periodically, and be revoked when no longer needed. Secrets stored as files also need appropriate filesystem permissions; mounting `readOnly` alone does not replace restricting which users/processes can read them.

### 7.3. ConfigMaps Are Not Business Data Stores

ConfigMaps are meant for deployment configuration. Do not use them as a dynamic data store, database, business cache, or user file store. Data requiring durability, transactions, or frequent updates belongs in an appropriate data system.

## 8. Combined Example: API Application with Reloadable Config

Suppose an API reads `/etc/api-config/app.yaml` and supports reloading on `SIGHUP`. The ConfigMap is mounted as a standard volume without `subPath`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-config
data:
  app.yaml: |
    logLevel: info
    requestTimeout: 3s
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: example/api:1.0
          volumeMounts:
            - name: config
              mountPath: /etc/api-config
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: api-config
```

After the ConfigMap changes, kubelet updates the volume periodically. The application must watch directory changes or receive a reload signal, reopen the file, validate configuration, and apply it cleanly. If the application has no reload mechanism, use a rollout to replace Pods.

A verification workflow can look like:

```bash
kubectl get configmap api-config -n production -o yaml
kubectl describe pod <pod-name> -n production
kubectl exec <pod-name> -n production -- cat /etc/api-config/app.yaml
kubectl rollout restart deployment/api -n production
kubectl rollout status deployment/api -n production
```

Do not use `kubectl exec ... cat` to print files containing credentials or Secrets in real environments. For sensitive configuration, verify using hashes, metadata, or filtered logs instead of printing values.

## 9. Common Errors When Updating Configuration

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| New ConfigMap yet app still uses old values | App has not reloaded; config is read at startup | Verify file inside container and reload mechanism; roll out if needed |
| Environment variable unchanged after editing ConfigMap/Secret | Environment is set only when container is created | Create new Pods/containers via rollout |
| Mounted file does not change | Kubelet has not synced, mount uses `subPath`, or checking wrong path | Check mount method, update interval, and key name |
| File changed yet app still uses old config | App caches config in memory or watcher misses symlinks | Trigger reload, reopen file, or roll out |
| New Pod starts with old values | Pod references old ConfigMap/Secret or deployment reference was not updated | Check Pod template, resource name, and revision |
| Some replicas use old credentials | Rotation incomplete or rollout unfinished | Check individual Pods, connection pools, and timing of old credential revocation |
| Deployment rolled back yet config stays new | Mutable ConfigMap with same name was edited; rollback only restores Pod template | Use versioned ConfigMaps/Secrets to restore exact contents |
| Partial reload failure | App applies config fields individually before validation finishes | Parse/validate completely, then swap config snapshot atomically |

## 10. Action Selection Workflow

When receiving a configuration change request, proceed in order:

1. **Identify the source:** does the value live in a ConfigMap, Secret, environment, image file, or external secret/config manager?
2. **Identify how it enters the Pod:** environment variable, standard volume, `subPath`, or file-writing agent?
3. **Identify application behavior:** read at startup, file watch, signal handler, admin API call, or periodic re-read?
4. **Assess scope of change:** can the change be hot-applied, or must listeners/connections/libraries be reinitialized?
5. **Choose reload or rollout:** use reload if safely supported by the app; create new Pods if new environment variables or process reinitialization are needed.
6. **Check readiness and rollout:** verify new Pods are Ready, endpoints update, and errors do not climb.
7. **Verify rollback capability:** keep previous configuration versions; use versioned resources when exact restoration is needed.
8. **For Secrets, finish rotation:** verify new consumers work before revoking old credentials.

## 11. Useful Kubernetes Commands

```bash
# View ConfigMap and Secret metadata (avoid printing Secret data)
kubectl get configmap -n <namespace>
kubectl get secret -n <namespace>

# View which configuration sources the Pod template references
kubectl get deployment api -n <namespace> -o yaml

# Inspect Pod volume mounts and container status
kubectl describe pod <pod-name> -n <namespace>

# View rollout and ReplicaSets
kubectl rollout status deployment/api -n <namespace>
kubectl rollout history deployment/api -n <namespace>
kubectl get rs,pods -n <namespace>

# Trigger a rollout so containers receive new environments or startup config
kubectl rollout restart deployment/api -n <namespace>
```

When using `get -o yaml` or `describe`, avoid sharing outputs that may contain sensitive data. Never place Secret data in tickets, chats, or public logs.

## 12. Hands-On Exercises

### Exercise 1: Comparing Environment and Volume

Create a ConfigMap with `LOG_LEVEL=info`, supplying it once via an environment variable and once via a volume. Run a test Pod, then change the ConfigMap to `debug`.

Observe: Does the environment inside the old container change? Does the volume file change after some time? Does the application change behavior automatically without reloading?

### Exercise 2: Observing `subPath`

Mount a ConfigMap key using `subPath`, update the ConfigMap, and compare contents inside the container against a standard volume mount. Document how to fix this if the application needs updated files.

### Exercise 3: Triggering a Rollout via Checksum or Resource Version

Create a Deployment referencing a versioned ConfigMap. Change contents using a new resource version and update the Pod template. Observe the new ReplicaSet, readiness, and replacement of old Pods.

### Exercise 4: Designing Secret Rotation

Diagram a database password change workflow with a window where old and new credentials coexist. Mark when the Secret updates, when the application reloads/restarts, when connection pools rebuild, when connections are verified, and when the old credential is revoked.

Never use real credentials in labs or commit Secrets to repositories. Use mock values and test namespaces.

## 13. Pre-Update Checklist

- [ ] Is the changed value non-secret configuration or an authentication credential?
- [ ] Is the source a ConfigMap, Secret, or external manager?
- [ ] Does the application receive data via environment or volume?
- [ ] Does the volume use `subPath`?
- [ ] Does the ConfigMap/Secret have `immutable: true`?
- [ ] Has kubelet updated the mounted data?
- [ ] Does the application support safe watch/reload and validation?
- [ ] Does the change require restarting the process or creating new Pods?
- [ ] Does the Deployment have a mechanism to trigger rollouts when config versions change?
- [ ] Do readiness probes and rollout strategies ensure continuous service availability?
- [ ] Is a prior configuration version available for exact rollback?
- [ ] Does Secret rotation include a transition window and verification before revoking old credentials?
- [ ] Do RBAC, encryption at rest, file permissions, and logs protect sensitive data?

Learners master this topic when they can trace configuration from source to container and process, distinguish volume updates from application config adoption, and choose reload or rollout based on loading mechanisms and application capabilities. This skill is essential for deploying changes safely, rotating secrets, and running stable workloads on a cluster.

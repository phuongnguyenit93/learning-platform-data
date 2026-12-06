# Separating Application Images from Environment-Specific Configuration Data

An application often runs across multiple environments such as development, staging, and production. The source code and required libraries may be identical, but database addresses, service endpoints, log levels, processing limits, and authentication credentials typically differ. If these values are packaged directly into a container image, teams must build a separate image for each environment and can easily release the wrong configuration.

The right principle is **build a single reusable image, then supply configuration at deployment time**. The image contains the application code and dependencies; ConfigMaps hold non-sensitive configuration; Secrets or a secret management system provide sensitive information; and the Deployment connects that data to containers via environment variables or volumes. As a result, the same artifact can move across multiple environments while preserving traceability and release control.

In the **DevOps Orchestration Fundamentals** module, learners need to understand how a cluster manages workloads, lifecycles, and configuration at deployment time. This lesson explains how to separate images from environment-specific configuration data using Kubernetes objects, how to update configuration safely, and how to protect sensitive information.

## Learning Objectives

After completing this lesson, learners can:

- Explain why an image should be independent of per-environment configuration.
- Distinguish regular configuration data from secret data.
- Choose how to pass ConfigMaps and Secrets into containers via environment variables or volume mounts.
- Describe how configuration changes are applied and when a new Pod rollout is required.
- Organize development, staging, and production configuration while reusing the same image.
- Apply least privilege and protect Secrets within the cluster.

## 1. Separating Artifacts from Runtime Configuration

A container image should contain the components that must remain identical across all environments:

- Built application code.
- Runtime and dependent libraries.
- Files required to start the application.
- Default entrypoint or command.

Values that vary by environment should be provided at runtime, for example:

- Addresses of databases, caches, message brokers, or internal APIs.
- Log levels, feature flags, and processing limits.
- Bucket names, namespaces, or endpoints of supporting services.
- Usernames, passwords, API tokens, private keys, and private certificates.

A single `catalog:2.4.1` image can be deployed to both staging and production. Staging uses a test database endpoint; production uses the real database endpoint. The image stays the same—only the configuration data referenced in the manifest or release system changes.

```mermaid
flowchart TD
    A[Source code and dependencies] --> B[Build one container image]
    B --> C[Image registry: catalog 2.4.1]
    C --> D[Staging deployment]
    C --> E[Production deployment]
    F[Staging ConfigMap] --> D
    G[Staging Secret] --> D
    H[Production ConfigMap] --> E
    I[Production Secret] --> E
    D --> J[Staging Pod]
    E --> K[Production Pod]
```

Using the same image helps reduce discrepancies between environments. If staging tests one image digest while production runs an image rebuilt from the same source code, the two environments can still differ in dependencies or build contents. Under a tightly controlled process, you should promote the exact same image digest across environments and only swap runtime configuration.

Do not place environment endpoints or passwords in a `Dockerfile`, build arguments, or image layers. Values written into a layer can persist in image history and the registry even if deleted from the filesystem in a later layer. Build arguments are also not a secret store. An image should be built once from source and a valid build configuration, while runtime data is supplied through appropriate mechanisms.

## 2. Distinguishing ConfigMap and Secret

Kubernetes has two common resources for separating configuration data from images.

| Resource | Suitable Data | Examples |
|---|---|---|
| ConfigMap | Non-sensitive configuration | `LOG_LEVEL`, internal endpoints, queue names, application YAML files |
| Secret | Sensitive information | Passwords, tokens, private keys, certificates, and authentication credentials |

ConfigMaps are not designed to hold secret data. Secrets have dedicated access controls and are referenced by API resources, yet a Kubernetes Secret by itself is not automatically encrypted securely at every layer. By default, values in the `data` field are represented in Base64; Base64 is only a representation encoding, and anyone with read access can decode it.

### ConfigMap for Non-Sensitive Configuration

Example ConfigMap for the `catalog` service:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
  namespace: shop
data:
  APP_ENV: "production"
  LOG_LEVEL: "info"
  CATALOG_TIMEOUT: "3s"
  app.yaml: |
    http:
      port: 8080
    catalog:
      pageSize: 50
      cacheEnabled: true
```

ConfigMaps store data as key-value pairs or file contents. Kubernetes does not understand the business meaning of `LOG_LEVEL` or `pageSize`; the application must read and validate these values.

### Secret for Sensitive Information

A Secret can be created by a protected release pipeline, a secret management tool, or External Secrets Operator syncing from an external secret manager. The Deployment only needs to reference the Secret name and the required keys.

Illustrative Secret structure example:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db
  namespace: shop
type: Opaque
stringData:
  username: "<provisioned-from-secret-manager>"
  password: "<provisioned-from-secret-manager>"
```

The strings in this example are placeholders. Do not commit real secret values into Git, public manifests, logs, or tickets. In production, let a secret manager or controlled provisioning pipeline create Secrets, and restrict which users and service accounts have permission to read them.

## 3. Injecting Configuration into Containers via Environment Variables

Environment variables are suitable for simple values such as endpoints, log levels, ports, or feature names. You can reference individual keys with `configMapKeyRef`/`secretKeyRef`, or load multiple keys using `envFrom`.

Example Deployment receiving configuration from a ConfigMap and credentials from a Secret:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          env:
            - name: APP_ENV
              valueFrom:
                configMapKeyRef:
                  name: catalog-runtime
                  key: APP_ENV
            - name: LOG_LEVEL
              valueFrom:
                configMapKeyRef:
                  name: catalog-runtime
                  key: LOG_LEVEL
            - name: CATALOG_TIMEOUT
              valueFrom:
                configMapKeyRef:
                  name: catalog-runtime
                  key: CATALOG_TIMEOUT
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-db
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-db
                  key: password
          ports:
            - name: http
              containerPort: 8080
```

When a container starts, kubelet supplies the referenced values to the process. If the ConfigMap or Secret does not exist, or a required key is missing, the Pod may fail to create the container unless the reference is marked `optional: true`. For critical configuration, leave references required so errors surface early rather than starting the application with missing values.

Environment variables are part of the process environment. Applications typically read them at startup; when a ConfigMap or Secret changes, values inside a running process do not update automatically. To apply new values via env, you must create new Pods, for example by running a rollout restart or updating the Pod template.

Do not print the entire environment to logs when debugging, because Secrets injected as environment variables can be exposed as well. Access to containers, debug endpoints, and logs must be controlled.

## 4. Injecting Configuration into Containers via Volume Mounts

ConfigMaps and Secrets can also be mounted as files. This approach fits when an application reads configuration from files, requires deeply nested structures, or supports reloading files without changing the image.

Example mounting a ConfigMap as a configuration directory:

```yaml
spec:
  containers:
    - name: catalog
      image: registry.example.com/shop/catalog:2.4.1
      volumeMounts:
        - name: runtime-config
          mountPath: /etc/catalog
          readOnly: true
  volumes:
    - name: runtime-config
      configMap:
        name: catalog-runtime
        items:
          - key: app.yaml
            path: app.yaml
```

The application reads `/etc/catalog/app.yaml`. For a Secret, the mount works similarly but uses `secret` as the volume source:

```yaml
volumes:
  - name: database-credentials
    secret:
      secretName: catalog-db
      defaultMode: 0400
```

Mounting a Secret as a file allows the application to use a library that reads credentials from a path and avoids placing values directly on the command line. However, the file can still be read by processes inside the container if filesystem permissions allow it. Use `readOnly: true`, an appropriate `defaultMode`, minimal user/group privileges, and mount only into containers that genuinely need the data.

### Delayed Volume Updates

When a ConfigMap or Secret is updated, kubelet updates the projected volume contents in the Pod according to its sync interval and caching mechanism. Changes do not necessarily appear immediately. The application needs to watch the file or have a reload mechanism to read the new configuration.

There is one important exception: volumes mounted using `subPath` do not receive automatic updates from ConfigMaps or Secrets. If you need content updates, mount the entire directory, use a Pod restart mechanism, or implement another tested update approach.

Even after a file in the volume changes, the application will not automatically use the new configuration if it only reads the file once at startup. Clearly determine whether the application supports reloading, can reload safely, or requires a restart.

## 5. Organizing Configuration by Development, Staging, and Production

Each environment needs its own set of configuration values, while key structures and names should remain consistent. For example:

| Configuration Key | Development | Staging | Production |
|---|---|---|---|
| `APP_ENV` | `development` | `staging` | `production` |
| `LOG_LEVEL` | `debug` | `info` | `warn` |
| `DB_HOST` | Local/dev database | Staging database | Production database |
| `FEATURE_CHECKOUT_V2` | Can be enabled | Enabled for testing | Per release approval |
| Database credential | Dev secret | Staging secret | Production secret |

The values in this table only illustrate how separation works. Do not share credentials across environments. Production typically has access to more critical data and systems, so it requires separate identities, network policies, and secrets.

### Using Base Manifests and Overlays

Kustomize lets you define shared parts in `base` and override differences in each `overlay`. This allows images, selectors, ports, and Deployment structure to be shared, while ConfigMaps, replica counts, resources, or policies vary per environment.

Example directory structure:

```text
deploy/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    staging/
      kustomization.yaml
      config-patch.yaml
    production/
      kustomization.yaml
      config-patch.yaml
```

A `kustomization.yaml` in an overlay can reference the base and declare its own ConfigMap:

```yaml
resources:
  - ../../base
configMapGenerator:
  - name: catalog-runtime
    literals:
      - APP_ENV=staging
      - LOG_LEVEL=info
      - CATALOG_TIMEOUT=3s
```

The production overlay can generate a ConfigMap with the same name using production values and adjust replica counts or resource requests. Kustomize can append a hash to generated ConfigMap names and update references in the workload. When configuration contents change, the resource name changes, the Pod template changes as well, and the Deployment creates a new ReplicaSet to roll out.

Secrets should not be generated from secret literals in committed Kustomize files. You can use `secretGenerator` with files excluded from Git or integrate with a secret management tool. In environments with strict security requirements, prefer an external secret manager and an audited synchronization workflow.

## 6. When Does a Configuration Change Trigger a Rollout?

Kubernetes does not trigger a Deployment rollout by default simply because a ConfigMap's contents are updated. The Deployment controller watches the Deployment's Pod template; if the template does not change, the existing ReplicaSet does not automatically create new Pods just because a referenced ConfigMap changed.

There are three common ways to apply new configuration:

1. **Update the Pod template:** add a checksum or version of the ConfigMap/Secret to an annotation in `spec.template.metadata`. When the value changes, the Pod template changes and the Deployment rolls out.
2. **Use versioned/hashed resource names:** create a new ConfigMap with a new name and update the reference in the Pod template. Kustomize generators support this approach.
3. **Explicitly restart the workload:** run `kubectl rollout restart deployment/catalog` after changing a ConfigMap/Secret if the application only reads configuration at startup.

Example restart after updating a ConfigMap:

```bash
kubectl apply -f catalog-config.yaml
kubectl rollout restart deployment/catalog -n shop
kubectl rollout status deployment/catalog -n shop
```

If the application supports safe reloading from a mounted file, a restart may not be necessary. Whichever approach you choose, verify when configuration takes effect and ensure compatibility between old and new Pods. For changes that may affect schemas or protocols, roll out sequentially and maintain a rollback plan.

## 7. Protecting Secrets in the Cluster

A Kubernetes Secret is a resource intended for sensitive data, but you should not assume that merely using a Secret automatically protects data completely.

Principles to apply:

- **Least-privilege RBAC:** grant `get`, `list`, or `watch` on Secrets only to principals that genuinely need them. `list` permission can expose many Secrets across a namespace.
- **Encryption at rest:** configure an encryption provider for Secret data stored in etcd; verify how encryption keys are managed and rotated.
- **TLS in transit:** protect connections to the API server and secret manager with TLS.
- **Namespaces and scoping:** isolate workloads by namespace and permissions; Secrets should only be referenced within the appropriate Pod scope.
- **Do not write secrets to logs:** avoid printing env vars, credential files, tokens, or sensitive request payloads.
- **Credential rotation:** maintain a schedule to rotate, revoke, and update Secrets; track credential expiration.
- **Protect backups:** etcd backups or manifests may contain Secrets; apply encryption, restricted access, and appropriate retention.
- **Restrict mounts:** only containers that require credentials should mount them or receive those environment variables.

A ServiceAccount token automatically mounted into a Pod is also a type of credential. If the application does not need to call the Kubernetes API, consider setting `automountServiceAccountToken: false` in the Pod spec or on the appropriate ServiceAccount. If API access is needed, grant a Role/RoleBinding with only the required resources and verbs.

### Using an External Secret Manager

For production systems, an organization can store secrets in a centralized key and secret management service. External Secrets Operator or the Secrets Store CSI driver can connect that source to workloads using platform mechanisms. The benefits are centralized lifecycle management, auditing, and rotation; however, you must configure identity, access permissions, and behavior when the secret manager is temporarily unavailable.

Do not put secrets into public Helm values, Git history, or CI logs. Check intermediate artifacts, pipeline outputs, and configuration backups as well to prevent leaks outside the cluster.

## 8. Validating Configuration and Avoiding Environment Drift

Separating configuration from images enables faster changes, but also introduces the possibility of deploying invalid configuration. Applications should validate configuration at startup:

- Check that required keys exist.
- Validate data types, numeric ranges, and URL formats.
- Reject conflicting configuration or missing critical dependencies.
- Do not silently fall back to development default endpoints in production when a key is missing.
- Log configuration key names and validation status without logging secret values.

CI/CD can validate YAML, configuration schemas, and policies before applying. After deployment, verify rollout status, readiness, and application metrics. For critical configuration, release incrementally or via canary to catch errors before replacing all replicas.

To reduce drift, manage manifests with GitOps or version-controlled pipelines. Each environment needs clear change history, approvers, and the ability to restore a previous configuration. Actual secrets can be supplied from a secret manager instead of storing values in Git.

## 9. Example Flow: Deploying the Same Image to Two Environments

Suppose the image `registry.example.com/shop/catalog:2.4.1` has been built and tested. Both environments use the same image but reference different ConfigMaps and Secrets.

| Component | Staging | Production |
|---|---|---|
| Image | `catalog:2.4.1` | `catalog:2.4.1` |
| ConfigMap | `catalog-runtime-staging` | `catalog-runtime-production` |
| Secret | `catalog-db-staging` | `catalog-db-production` |
| Replicas | 2 | 4 |
| Database | Staging endpoint | Production endpoint |

Typical workflow:

1. CI builds the image from a commit and attaches an immutable tag/version or digest.
2. CI runs tests and pushes the image to the registry.
3. The staging pipeline applies manifests, ConfigMaps, and staging Secret references.
4. Verify rollout, readiness, logs, and application functionality.
5. After approval, the production pipeline deploys the exact same image digest with production ConfigMaps and Secrets.
6. Monitor rollout and metrics; if configuration causes errors, restore the previous configuration version or roll back the workload according to procedure.

The key element to keep consistent is the artifact. If production uses a separately rebuilt image, the process can no longer prove that the exact image tested in staging is the one running in production.

## 10. Inspecting and Diagnosing Configuration

Useful commands:

```bash
kubectl get configmap -n shop
kubectl describe configmap catalog-runtime -n shop
kubectl get secret -n shop
kubectl describe secret catalog-db -n shop
kubectl describe deployment catalog -n shop
kubectl get pods -n shop -l app=catalog
kubectl rollout status deployment/catalog -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
```

`kubectl describe secret` shows metadata and key sizes rather than values; avoid running commands that dump an entire Secret or `kubectl get secret -o yaml` in logged terminals or shared sessions.

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Pod in `CreateContainerConfigError` | ConfigMap/Secret does not exist or referenced key is missing | Pod Events, resource name, namespace, and key |
| Application uses wrong endpoint | Wrong environment's ConfigMap or misapplied overlay | Deployment references, Kustomize output, and pipeline history |
| ConfigMap changed but app unchanged | Env vars do not update in running process or Deployment has not rolled out | Pod template, rollout history, how the app reads config |
| Mounted file still has old content | Using `subPath`, application cache, or kubelet sync delay | VolumeMount, file inside Pod, and reload mechanism |
| Secret access denied | Incorrect RBAC, ServiceAccount, or namespace | Role, RoleBinding, Pod identity, and Events |
| Pod starts then exits immediately | Missing/invalid configuration, parse error, or expired credentials | Container logs, exit code, and config check without printing secrets |
| Rollout does not complete | New Pods are not Ready or configuration is incompatible | `kubectl describe pod`, readiness probe, and application logs |

When debugging, only inspect non-sensitive keys or verify that a Secret exists. Never copy password/token values into tickets, chat, or logs. If you need to verify credentials, perform a controlled authentication check and record only pass/fail results.

## 11. Common Design Mistakes

**Building a separate image for each environment.** This increases artifact count and can result in staging testing a different image from production. Keep the same image digest and swap runtime config.

**Putting passwords in a ConfigMap or image.** ConfigMaps are not secret stores; images can be pulled and inspected by many components. Use Secrets or a secret manager and restrict permissions.

**Assuming Base64 is encryption.** Base64 only represents data. You still need encryption at rest, RBAC, and transport protection.

**Assuming updating a ConfigMap automatically restarts a Deployment.** The Pod template does not change automatically just because a ConfigMap is edited. Use a version/checksum mechanism or trigger a rollout explicitly.

**Mounting a single file with `subPath` and expecting automatic updates.** `subPath` does not receive projected volume updates. Use directory mounts or controlled rollouts/reloads.

**Using the same Secret across all environments.** An incident in one environment can compromise others. Separate credentials, identities, and access permissions.

**Logging the entire configuration at startup.** Configuration may contain credentials or tokens. Only log key names, sources, and validation results; mask or strip sensitive data.

## 12. Operational Principles

- **Build once, deploy to many environments:** use the same tested image digest; vary runtime configuration per environment.
- **Classify data:** ConfigMap for non-sensitive config; Secret/secret manager for credentials and keys.
- **Choose the right injection method:** env vars for simple values; volume mounts for config files or file-based credentials.
- **Define the reload mechanism:** know clearly whether changes require a restart, volume update, or dynamic reload.
- **Version configuration:** use GitOps, overlays, or config hashes for traceability and rollback.
- **Protect Secrets in depth:** least-privilege RBAC, encryption at rest, TLS, rotation, and safe logging.
- **Verify after release:** validate configuration, monitor rollout, readiness, errors, and application behavior.

Separating images from environment-specific configuration enables a single tested artifact to flow throughout the release process. ConfigMaps and Secrets supply runtime data within the proper scope; volumes or environment variables deliver data to containers; and rollouts and reload mechanisms help applications pick up changes. When configuration is version-managed and Secrets are properly protected, multi-environment deployments become consistent, controllable, and safer.

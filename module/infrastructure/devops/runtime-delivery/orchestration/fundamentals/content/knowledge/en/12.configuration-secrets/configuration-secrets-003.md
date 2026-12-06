# Distinguishing Public Configuration, Sensitive Data, and Secrets

## Why Classify Configuration Data?

A workload typically needs many pieces of information to start and operate: environment name, listening port, service addresses, log mode, feature flags, database connection details, and authentication credentials. These values do not carry the same level of sensitivity. Storing passwords or API keys in a ConfigMap, image, or configuration file committed to Git can expose information to people who should not have it. Conversely, managing every value as a secret adds unnecessary complexity to operations and configuration inspection.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to know how to supply configuration to workloads while preserving deployability, changeability, and self-healing on the cluster. Kubernetes provides ConfigMap for non-secret configuration data and Secret for data that must be protected. Both object types have similar referencing mechanisms, yet differ in purpose, access control, and security requirements.

Information can be classified into three groups:

| Data Group | Examples | Suitable Management Approach |
|---|---|---|
| Public configuration | Environment name, log level, application port, non-sensitive feature flags | ConfigMap or other non-secret configuration |
| Internal/sensitive data | Internal hostnames, schema names, tenant identifiers, operational info that could reveal system architecture | Evaluate per organizational policy; restrict read permissions and disclosure scope |
| Secrets | Passwords, tokens, private keys, certificates with private keys, API keys, registry credentials | Kubernetes Secret or a dedicated secret management system |

A value does not become a secret merely because it lives in an internal namespace. Consider the consequences if outsiders or unauthorized internal users gain access to it. For example, a database address might not be a credential yet still reveal infrastructure layout; a database password is always data that must be protected.

## 1. ConfigMap: Storing Non-Secret Configuration

ConfigMaps store configuration data as key-value pairs or file contents. Pods can reference a ConfigMap to pass configuration into containers as environment variables, command-line arguments, or mounted files.

ConfigMaps are suitable for:

- Environment names such as development, staging, or production.
- Log levels, feature flags, and application options that contain no credentials.
- Internal service addresses, database names, or connection ports when classification policy permits.
- Configuration files such as YAML, JSON, properties, or plain text.

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  namespace: store
data:
  APP_ENV: production
  LOG_LEVEL: info
  HTTP_PORT: "8080"
  DATABASE_HOST: postgres.data.svc.cluster.local
  app.yaml: |
    feature:
      recommendations: true
    request:
      timeoutSeconds: 5
~~~

The `data` field holds UTF-8 strings. For binary data, ConfigMaps can use `binaryData`; however, ConfigMaps are not a place to store secrets. Total data size of a single ConfigMap is limited, normally up to 1 MiB. Large configuration files or data needing other distribution patterns should use more appropriate mechanisms.

ConfigMaps are namespaced objects. A Pod can only reference ConfigMaps within the same namespace. Separating ConfigMaps per application and environment helps limit blast radius during changes and clarifies which configuration belongs to which workload.

## 2. Secret: Storing Data That Must Be Protected

A Secret is a Kubernetes object intended for sensitive data such as passwords, tokens, private keys, or credentials. Secrets have a structure similar to ConfigMaps, but are separated so the Kubernetes ecosystem can apply mechanisms and conventions for protecting secret data.

Common Secret types:

| Type | Purpose |
|---|---|
| Opaque | Arbitrary secret data in key-value form |
| kubernetes.io/tls | TLS certificate and private key, typically using keys `tls.crt` and `tls.key` |
| kubernetes.io/dockerconfigjson | Authentication credentials for pulling images from a registry |
| kubernetes.io/service-account-token | Token bound to a ServiceAccount in configured cases; modern workloads typically use automatically issued short-lived tokens |

Example Opaque Secret showing structure only, containing no real credentials:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db-credentials
  namespace: store
type: Opaque
stringData:
  username: <database-username>
  password: <inject-at-deploy-time>
~~~

Do not place real values into manifests committed to a repository. Placeholders in the example must be replaced by a secure secret-provisioning mechanism at deployment time, such as a secret manager or controlled pipeline.

### Base64 Is Not Secret Encryption

The `data` field of a Secret uses Base64 strings to represent bytes. Base64 is only a representation encoding, not encryption, and does not prevent anyone with read access to the Secret from recovering the original value.

The `stringData` field lets you send plaintext data when creating or updating a Secret; the API server converts those values into `data`. It makes operations more convenient without making data any safer. If a manifest containing `stringData` passes through Git, pipeline logs, or review tools, the secret remains at risk of exposure in plaintext.

Nor is a Secret automatically encrypted when stored in etcd simply because the resource type is named Secret. You must configure encryption at rest for API data, manage encryption keys, and verify cluster policies. Without it, Secret data can be stored in readable form in the control plane datastore, even though the API represents values in Base64.

## 3. Passing ConfigMaps and Secrets into a Pod

A Pod can receive configuration via environment variables or volumes. The choice affects how the application reads data and how updates work when configuration changes.

### Using Environment Variables

You can pull a specific key from a ConfigMap or Secret:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog
  namespace: store
spec:
  containers:
    - name: app
      image: example/catalog:v1
      env:
        - name: APP_ENV
          valueFrom:
            configMapKeyRef:
              name: catalog-config
              key: APP_ENV
        - name: DB_USERNAME
          valueFrom:
            secretKeyRef:
              name: catalog-db-credentials
              key: username
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: catalog-db-credentials
              key: password
~~~

When the container is created, kubelet retrieves the referenced values and injects them into the process environment. Environment variables are convenient for applications that already support environment-based configuration. However, values in a running process do not update automatically when the ConfigMap or Secret is updated. Recreating the Pod or rolling out the workload is typically needed for the process to receive new values.

Avoid passing secrets via command-line arguments whenever possible. Arguments can appear in process listings, logs, or diagnostic tools. Environment variables can also be leaked via process dumps, debug endpoints, or application logs; restrict access and avoid writing them to logs.

### Using Volume Mounts

ConfigMaps or Secrets can be mounted as files inside the container:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog
  namespace: store
spec:
  containers:
    - name: app
      image: example/catalog:v1
      volumeMounts:
        - name: app-config
          mountPath: /etc/catalog
          readOnly: true
        - name: db-credentials
          mountPath: /var/run/secrets/catalog-db
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: catalog-config
    - name: db-credentials
      secret:
        secretName: catalog-db-credentials
        defaultMode: 0400
~~~

Each key typically becomes a file in the mount directory. The application can read file contents at startup or re-read them as needed. Secret volumes are provided read-only; file permissions must be set appropriately for the container's UID/GID and security policy.

When a ConfigMap or Secret is updated, normal projected volumes are updated by kubelet after a delay depending on synchronization and caching mechanisms. The application must re-read files or support reloading to use new values. Mounts using `subPath` do not receive automatic updates from ConfigMap/Secret changes.

### `envFrom`

`envFrom` can inject all keys in a ConfigMap or Secret as environment variables. This is concise, but can expose more values to the container than necessary. For secrets, reference only the exact keys needed to reduce the scope of data present in the process.

## 4. Choosing ConfigMap or Secret

The practical rule is to place non-secret configuration in ConfigMaps and authentication data or keys in Secrets. Do not rely on a value looking hard to guess as a reason to treat it as protected without proper controls.

| Classification Question | If the Answer Is Yes | Handling Approach |
|---|---|---|
| Does the value grant authentication or authorization? | Passwords, tokens, API keys, private keys | Secret or secret manager |
| Can the value be made public without significant risk? | Log levels, ports, feature flags | ConfigMap |
| Does the value reveal internal structure or customer info? | Internal hostnames, sensitive tenant identifiers, operational metadata | Apply internal classification and restrict read access appropriately |
| Is the value a certificate or private key? | TLS certificate/private key | TLS-type Secret or PKI/secret manager system |
| Is the value only a reference to a secret? | Secret name, secret path, or version | Can be placed in a ConfigMap if the reference itself is non-sensitive |

Do not store passwords, tokens, private keys, kubeconfigs with credentials, or Secret contents in ConfigMaps. Likewise, do not assume every internal piece of data is safe to make public; classification must follow the organization's data policy.

## 5. Access Scope: Namespaces and RBAC

Both ConfigMaps and Secrets are namespaced resources. Pods reference them within the Pod's own namespace. Namespaces help separate management and apply policies, but do not automatically create an absolute security boundary.

RBAC controls which users or ServiceAccounts may read, create, edit, or delete Secrets. The `get`, `list`, and `watch` permissions on Secrets can all expose data. In particular, `list`/`watch` can allow reading many Secrets across a namespace, so they must be granted minimally.

Example Role allowing only one ServiceAccount to read one specific Secret:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: store
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-catalog-db-secret
  namespace: store
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["catalog-db-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-secret-reader
  namespace: store
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: store
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-catalog-db-secret
~~~

This Role restricts read access to a single Secret name. If a workload receives Secrets via volumes or env vars supplied by kubelet, the application normally does not need API permissions to read Secrets. Grant direct API access only when the application genuinely needs to query Secrets dynamically.

Permissions can be checked with:

~~~bash
kubectl auth can-i get secret/catalog-db-credentials -n store --as=system:serviceaccount:store:catalog-reader
kubectl auth can-i list secrets -n store --as=system:serviceaccount:store:catalog-reader
~~~

The first command should return `yes` under the example Role; the second should return `no`. In a real environment, the identity running the check must be permitted by an operator with impersonation privileges.

Avoid broadly granting permissions such as `cluster-admin`, `edit`, or `list`/`watch` on secrets to every workload. Anyone with permission to create Pods in a namespace may have indirect ways to read Secrets that Pods are allowed to mount. Therefore, workload creation permissions must also be treated as part of the secret protection boundary.

## 6. Protecting Secrets Stored in the Cluster

A Secret is only an API abstraction layer. Multiple measures must be combined:

1. **Encryption at rest:** configure an encryption provider for Secret data in etcd; manage and rotate encryption keys securely.
2. **RBAC least privilege:** grant only required permissions, preferring `get` scoped by `resourceNames` when appropriate; restrict `list`/`watch`.
3. **Network protection:** protect traffic to the API server with TLS and restrict network access.
4. **Audit:** record who accesses or modifies Secrets, protect audit logs, and avoid logging secret values.
5. **Control plane security:** restrict access to etcd, etcd backups, and encryption provider config files.
6. **Namespaces and policies:** separate workloads by trust level, apply admission policies, and restrict who can create Pods.
7. **Node security:** protect node filesystems, root access, swap, debug access, and temporary data that may hold Secret contents.

Encryption at rest protects data stored in the datastore or backups within the configured scope. It does not prevent a user authorized to read Secrets via the API, or a container permitted to mount a Secret, from retrieving the contents. RBAC and workload permission controls remain essential.

Kubernetes Secrets typically have a 1 MiB size limit per object. Do not use Secrets as storage for large files, large binary blobs, or dedicated key distribution systems.

## 7. Managing Secrets Outside the Cluster

In production environments, dedicated secret managers often provide stronger secret lifecycle capabilities: centralized access control, auditing, rotation, versioning, and KMS/HSM integration.

Common integration patterns:

| Pattern | How It Works | Considerations |
|---|---|---|
| Pipeline-injected Secret | Pipeline fetches secrets from a secret manager and creates/updates Kubernetes Secrets | Pipeline credentials carry high privilege; minimize logs and lifetime |
| External Secrets Operator | Controller syncs data from a secret manager into Kubernetes Secrets | Values are still stored in etcd per cluster config; protect both source and synced copies |
| Secrets Store CSI Driver | Mounts secrets from an external provider into Pods as volumes | Depends on provider, node plugin, rotation, and app reload capability |
| App calls secret manager directly | Workload authenticates with provider and retrieves secrets at runtime | Requires workload identity, network path, retries, and controlled caching |

An external system does not automatically make Kubernetes Secrets disappear. If an operator syncs values into Secret objects, continue applying encryption at rest and RBAC to those Secrets. If mounting directly from a provider via CSI, inspect how the driver retains data on nodes and how updates behave.

### Workload Identity

Applications should not use a shared administrative credential to read all secrets. Grant each workload its own identity—such as a ServiceAccount linked to cloud workload identity or an equivalent authentication mechanism. That identity should only be allowed to access the exact secret paths or versions required.

If an application does not need to call the Kubernetes API, disable automatic mounting of the ServiceAccount token:

~~~yaml
spec:
  serviceAccountName: catalog-reader
  automountServiceAccountToken: false
~~~

If the workload does need to call the API, issue tokens using the appropriate mechanism with least-privilege RBAC permissions. Do not mount tokens merely because it is the default; a token is an authentication credential and must be protected like a secret.

## 8. Rotation: Changing Secrets Without Disrupting Workloads

Secrets must be rotated upon expiration, when personnel or access permissions change, when exposure is suspected, or per security policy. Rotation has two parts:

- **Provider-side rotation:** generate new credentials or keys, update the secret manager, and optionally keep old credentials valid in parallel during a transition window.
- **Workload adoption:** deliver the new values to Pods and confirm the application uses them successfully before revoking old values.

If a Secret is injected via environment variables, running Pods do not receive new values automatically. A controlled rollout or restart is required for processes to pick up new variables. If a Secret is mounted as a volume, kubelet can update contents after a delay; the application must re-read files or have a reload mechanism. Mounts via `subPath` do not receive automatic updates.

A safe rotation workflow can follow these steps:

1. Create new credentials in the target system, keeping old credentials valid during the transition period if supported.
2. Update the secret manager or Kubernetes Secret over a secure channel.
3. Trigger a reload or workload rollout so the application receives the new values.
4. Verify readiness, secret-filtered logs, and connections to dependencies.
5. Confirm all replicas have switched to the new credentials.
6. Revoke old credentials and monitor for authentication errors after rotation.

Do not revoke old credentials before workloads have switched to the new ones if doing so could disrupt service. For TLS certificates, account for certificate distribution time, listener reloads, and old certificate expiration.

### Triggering a Rollout When Configuration Changes

A ConfigMap or Secret change does not automatically trigger a Deployment rollout. A common approach is placing a configuration checksum in the Pod template annotations so that whenever contents change, the template changes too:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "<computed-config-checksum>"
~~~

The checksum value should be computed by the pipeline or rendering tool from the appropriate configuration contents. Do not put raw secret values into annotations, labels, or metadata; metadata can be readable more broadly than Secrets. With a secret manager, you can use a version identifier or a safe trigger that does not reveal secret contents.

## 9. Immutable ConfigMaps and Secrets

ConfigMaps and Secrets can be set with `immutable: true` to prevent modifying `data` after creation. This is useful when you want to guarantee that a released configuration is not altered silently.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v1
  namespace: store
immutable: true
data:
  LOG_LEVEL: info
  HTTP_PORT: "8080"
~~~

When an immutable configuration needs to change, create a new object with a new name or version and update the Pod template to reference it. You cannot change `immutable` back to `false` or edit data on a locked object. Have a cleanup process for old objects once no Pods use them.

Immutable does not mean the data is encrypted or readable only by its creator. It only prevents post-creation data updates; RBAC and encryption at rest are still required.

## 10. Where Secrets Should Never Be Stored

Do not place credentials in:

- Git repositories, including values files, manifests, sample configs, or commits deleted in later versions.
- Dockerfiles, image layers, build arguments, or default image environments.
- ConfigMaps, labels, annotations, resource names, or broadly accessible metadata.
- Application logs, pipeline logs, traces, metric labels, error messages, or crash dumps.
- Command-line arguments observable via process listings.
- Unprotected temporary files or shared directories outside the required scope.
- Documentation guides, tickets, chats, or screenshots.

If a secret has been committed to Git, removing that line in a new commit does not erase the old secret from history. You must revoke or rotate the credential, remediate repository history per organizational procedure, and inspect related logs, artifacts, caches, or copies.

## 11. Troubleshooting Configuration and Secret Errors

When a Pod fails to start or an application cannot connect to dependencies, pinpoint whether the error occurs in referencing, distribution, access permissions, or configuration content:

~~~bash
# View Pods and events
kubectl get pods -n store
kubectl describe pod <pod-name> -n store

# List ConfigMap and Secret names without printing secret contents
kubectl get configmaps -n store
kubectl get secrets -n store

# Check ServiceAccount permissions
kubectl auth can-i get secret/catalog-db-credentials -n store --as=system:serviceaccount:store:catalog-reader

# View rollout status
kubectl rollout status deployment/catalog -n store
kubectl rollout history deployment/catalog -n store
~~~

Do not run commands that print an entire Secret to terminals or logs for routine checks. `get secret -o yaml` displays Base64 data and can expose secrets in terminal history or session recordings.

| Symptom | Common Cause | Resolution |
|---|---|---|
| `CreateContainerConfigError` | Referenced ConfigMap/Secret or key does not exist | Check name, namespace, and key in Pod spec |
| Pod cannot mount Secret volume | Secret does not exist yet, permission error, or kubelet/volume projection failure | Check Pod events, Secret metadata, and node/kubelet events |
| Application reports missing environment variable | `env`/`envFrom` references wrong key or Pod has not been recreated | Check Pod template and rollout |
| Application uses old value | Environment variables do not auto-update or app has not reloaded file | Perform controlled restart/rollout or implement reload mechanism |
| `Forbidden` reading Secret via API | ServiceAccount lacks RBAC permissions | Check Role, RoleBinding, and effective identity |
| Secret volume contents unchanged | Kubelet has not synced, `subPath` used, or app holds cache | Check mount type, sync time, and reload mechanism |
| Dependency authentication fails after rotation | Workload has not received new credential or provider revoked old credential | Check version, rollout, transition period, and credential status |
| Secret appears in logs | Application or pipeline wrote sensitive values | Restrict logging, purge/lock log access per procedure, and rotate secret |

## 12. Example Combining ConfigMap and Secret in One Deployment

The following example places non-secret configuration in a ConfigMap, credentials in a Secret, and mounts a configuration file for the application:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: store
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: app
          image: example/catalog:v1
          env:
            - name: APP_ENV
              valueFrom:
                configMapKeyRef:
                  name: catalog-config
                  key: APP_ENV
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-db-credentials
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-db-credentials
                  key: password
          volumeMounts:
            - name: app-config
              mountPath: /etc/catalog
              readOnly: true
            - name: tls
              mountPath: /var/run/tls
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: catalog-config
        - name: tls
          secret:
            secretName: catalog-tls
            items:
              - key: tls.crt
                path: tls.crt
              - key: tls.key
                path: tls.key
            defaultMode: 0400
~~~

This manifest assumes ConfigMap `catalog-config`, Secret `catalog-db-credentials`, and Secret `catalog-tls` have already been created in the `store` namespace through a secure workflow. Do not add real values to this YAML. Supply only the keys the application needs; do not mount an entire Secret if the workload only requires part of the data.

After deployment, verify that Pods are Ready, the application reads its configuration, TLS certificates are valid, and database connections succeed. During rotation, ensure the application reloads certificates/credentials or roll out Pods according to plan.

## 13. Configuration and Secret Design Checklist

- Classify each value by the impact if exposed.
- Place non-secret data in ConfigMaps; place credentials and keys in Secrets or a secret manager.
- Never commit real secret values to Git or manifests.
- Use separate namespaces, RBAC, and ServiceAccounts per workload.
- Grant `get`/`list`/`watch` on Secrets only when genuinely needed; prefer narrow per-resource permissions.
- Configure encryption at rest for Secrets in etcd and protect encryption keys.
- Choose env vars or volumes based on the application's reload capability.
- Test how ConfigMap/Secret updates and rollout triggers behave.
- Design rotation with a transition window, confirming workloads use new values before revoking old ones.
- Inspect logs, traces, metrics, debug endpoints, and artifacts to prevent secret leaks.
- Monitor audits and test recovery procedures when a secret manager or provider is temporarily unreachable.

## 14. Understanding Self-Check

1. Is a ConfigMap appropriate for storing a database password? **No.** Passwords are secret data and must be managed using a Secret or secret manager.
2. Is Base64 in a Secret's `data` field encryption? **No.** Base64 is only a byte representation; encryption at rest is needed to protect data stored in etcd.
3. Does changing a Secret update environment variables in a running process? **No.** Recreating Pods/rolling out is required for processes to receive new values.
4. Does a Secret volume update automatically when a Secret changes? **Kubelet can update volume contents after a delay; the application must re-read files. Mounts using `subPath` do not receive automatic updates.**
5. Why must `list` permission on Secrets be restricted? **Because `list` can expose many Secrets within a namespace, exceeding the need to read one specific secret.**
6. Does encryption at rest replace RBAC? **No.** Users with API read access can still retrieve decrypted Secret contents.
7. During rotation, why should old credentials not be revoked too early? **Because some replicas may not yet have received the new credentials; revoking early can disrupt the workload.**

Distinguishing public configuration, sensitive data, and secrets helps choose the right storage and access control mechanisms. ConfigMaps are for non-secret configuration; Secrets or secret managers are for credentials and keys. Base64 does not protect data, so encryption at rest, least-privilege RBAC, auditing, and node/control plane protection are required. When configuration or secrets change, account for how the application receives new values, reload/rollout mechanisms, and rotation workflows so workloads continue operating safely.

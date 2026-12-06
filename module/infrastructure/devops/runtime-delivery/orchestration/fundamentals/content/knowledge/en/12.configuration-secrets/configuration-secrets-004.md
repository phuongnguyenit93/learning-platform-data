# Restricting Access Permissions and Usage Scope of Secrets

## 1. Why Must Secrets Be Protected by Both Access Permissions and Usage Scope?

Applications running on a cluster often require sensitive information to connect to databases, call external APIs, authenticate with registries, or encrypt connections. This information can include passwords, tokens, private keys, and certificates. Storing it in images, public manifests, pipeline environment variables, or logs can expose secrets to people who should not use them.

Kubernetes provides the **Secret** resource to store and supply sensitive data to workloads. However, creating a Secret does not automatically make the data secure. You must control all of the following simultaneously:

- **Who is permitted access:** which users, groups, ServiceAccounts, or controllers can read, create, modify, or delete the Secret.
- **Where the Secret is used:** which namespace, Pod, container, ServiceAccount, and application truly need the data.
- **How the data is protected:** encryption at rest, transmission over secure channels, lifecycle management, and credential rotation.
- **Whether access is tracked:** audit logs, anomalous access detection, and permission revocation procedures.

The goal is to apply the principle of least privilege: each principal receives only the permissions required, on the exact resources required, and for the duration needed. An application that only needs a read-only database password should not be granted administrative access to every Secret in the cluster.

## 2. What Does a Kubernetes Secret Store?

A Secret is an API resource in the `v1` group stored inside a namespace. Data usually resides in the `data` field in Base64 format; the `stringData` field lets you submit string values when creating or updating, which the API server then converts into `data` upon storage.

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credentials
  namespace: production
type: Opaque
stringData:
  username: orders_reader
  password: REPLACE_WITH_SECRET_VALUE
```

This example illustrates structure only. The value `REPLACE_WITH_SECRET_VALUE` must be replaced by credentials provisioned through a secure workflow; never put real passwords in manifest files stored in Git.

### 2.1. Base64 Is Not Security Encryption

Base64 is merely a data encoding used for transport in YAML or JSON. Anyone who obtains a Secret's contents can decode Base64 without any secret key. Therefore, never treat the unreadable appearance of values in `data` as a security measure.

A Secret's level of protection depends on API access permissions, encryption-at-rest configuration, etcd security, transport channels, node permissions, and how workloads consume the data. If a user has permission to read a Secret, Base64 will not stop them from retrieving the original value.

### 2.2. Common Secret Types

| Type | Purpose | Data Examples |
| --- | --- | --- |
| `Opaque` | Arbitrary application-defined data | Username, password, token |
| `kubernetes.io/tls` | TLS certificate and private key | `tls.crt`, `tls.key` |
| `kubernetes.io/dockerconfigjson` | Image registry authentication credentials | `.dockerconfigjson` |
| `kubernetes.io/basic-auth` | Basic authentication credentials | `username`, `password` |
| `kubernetes.io/ssh-auth` | SSH authentication info | `ssh-privatekey` |
| `kubernetes.io/service-account-token` | Legacy token bound to a ServiceAccount | `token`, CA info, and namespace |

For modern Pods, prefer automatically provisioned and mounted time-bound ServiceAccount tokens via projected volumes/TokenRequest. Do not manually create legacy long-lived token Secrets unless there is an explicit compatibility requirement.

### 2.3. Secrets Can Be Marked Immutable

Secrets support `immutable: true`. Once marked immutable, the `data` field cannot be edited; changing its contents requires creating a new Secret and updating referencing workloads. Metadata can still be managed according to API rules. Immutability reduces the risk of accidental edits, though it does not prevent someone with delete permissions from deleting the Secret or creating a replacement resource with the same name afterward.

## 3. Namespaces Scope Names and Management Permissions

Secrets are namespaced resources. Two Secrets may share the same name if they reside in different namespaces, for example:

```text
production/orders-db-credentials
staging/orders-db-credentials
```

A Pod only references Secrets within the Pod's own namespace. A Pod in the `production` namespace cannot directly reference a Secret in `staging` using `secretKeyRef` or `volumes[].secret`. If multiple namespaces require the same credential, a controlled distribution workflow or an external secret management system is needed.

Namespaces help isolate naming scopes, apply RBAC, quotas, and certain policies. However, a namespace by itself is not an absolute security boundary. Anyone with cluster-wide permissions or permission to create or modify arbitrary Pods/Deployments in a namespace can create a workload referencing a Secret and read the data via a volume or environment variable, even if that principal lacks direct `get secrets` permission. Someone with node access may also have ways to retrieve data a workload is allowed to read. You must combine RBAC, admission policies, NetworkPolicies, node hardening, and data encryption.

### 3.1. Organizing Secrets by Application and Environment

A common organizational pattern is separating namespaces by environment or application group:

| Namespace | Example Secret | Workloads Permitted to Use |
| --- | --- | --- |
| `development` | `orders-db-credentials` | Development API and workers |
| `staging` | `orders-db-credentials` | Staging API and workers |
| `production` | `orders-db-credentials` | Only production workloads requiring the credential |

Never copy a production credential into a development environment merely for testing convenience. Each environment should have its own credentials and access permissions; if a test environment is compromised, the blast radius remains contained.

## 4. RBAC: Limiting Who Can Read or Modify Secrets

Kubernetes Role-Based Access Control (RBAC) determines which principals can perform which verbs on which resources at the namespace or cluster level.

Core components:

- **Role:** a set of permissions within a single namespace.
- **ClusterRole:** a set of cluster-wide permissions, or permissions that can be bound into a namespace.
- **RoleBinding:** binds a Role or ClusterRole to a user, group, or ServiceAccount within a namespace.
- **ClusterRoleBinding:** binds a ClusterRole cluster-wide.

For Secrets, key verbs include `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete`. Granting read access does not always mean only granting `get`:

- `get` allows reading a specific Secret object if the principal can access its name.
- `list` returns a list of objects; Secret data contents in the response can be exposed.
- `watch` allows watching object changes and can receive resource contents via events.
- `create`, `update`, and `patch` allow creating or modifying credentials that workloads may actively use.
- `delete` can disrupt workloads or trigger Secret recreation workflows.

Therefore, do not grant `list` or `watch` simply because an application needs to read one Secret. If an application only needs a single fixed-name Secret, restrict it using `resourceNames` where the API and verb support it.

### 4.1. Example: Allowing Only One ServiceAccount to Read One Specific Secret

Suppose Pod `orders-api` in the `production` namespace needs to read Secret `orders-db-credentials`. We create a dedicated ServiceAccount and a Role that only allows `get` on that named Secret.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-orders-db-credentials
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-db-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-read-db-credentials
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-orders-db-credentials
```

The RoleBinding above limits permissions to the `orders-api` ServiceAccount in `production`. `resourceNames` narrows `get` access to that exact Secret. If a client needs `list` or `watch`, scoping by `resourceNames` has special requirements around field selectors and is not a simple substitute for reading by name; avoid granting those verbs unless truly needed.

If this ServiceAccount is used by a process calling the Kubernetes API, its token must be supplied to the Pod; the example above retains default mount behavior. If the application only receives credentials via Secret volumes or environment variables and does not need to call the API server, set `automountServiceAccountToken: false` on the ServiceAccount or Pod to eliminate unnecessary credentials. If automount is disabled while the app still needs API access, configure a projected service account token intentionally with matching RBAC permissions.

### 4.2. Avoid Granting Read Access to All Secrets

The following Role is much broader:

```yaml
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
```

A principal holding these permissions in a namespace can read the data of many Secrets within that scope. Use this only when a controller genuinely must watch all Secrets by design and is secured accordingly. Do not assign this broad Role to every application ServiceAccount.

### 4.3. Verifying Effective Permissions

You can use `kubectl auth can-i` to check whether a principal has permission to perform an action:

```bash
# Check if the ServiceAccount can read the specified Secret
kubectl auth can-i get secret/orders-db-credentials \
  --as=system:serviceaccount:production:orders-api \
  -n production

# Check if the ServiceAccount can list all Secrets
kubectl auth can-i list secrets \
  --as=system:serviceaccount:production:orders-api \
  -n production
```

The expected output in this example is `yes` for `get` and `no` for `list`. Ensure the user running the command has permission to impersonate the tested principal; otherwise, the check may be denied due to missing impersonation privileges.

## 5. ServiceAccounts and Workload Identity

A Pod can use a ServiceAccount to establish identity when calling the Kubernetes API or integrated systems. If unspecified, Pods typically use the `default` ServiceAccount in the namespace. Sharing `default` across all applications makes permissions hard to separate and widens the blast radius if one workload is compromised.

Create a separate ServiceAccount for each application or workload group sharing the same permission needs. Attach the ServiceAccount to the Pod template:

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
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
```

When `automountServiceAccountToken` is disabled, the Pod does not automatically receive an API token via the default mount. The application can still use Secrets explicitly declared in the Pod spec if permissions and namespace allow. If API server access is needed, enable tokens intentionally or configure a projected service account token with an appropriate audience and expiration.

### 5.1. Modern ServiceAccount Tokens

Modern Kubernetes uses the TokenRequest API to issue ServiceAccount tokens with a defined expiration and audience. Tokens are mounted into Pods via projected volumes, and kubelet can automatically refresh them before expiration. This mechanism is safer than creating long-lived token Secrets and attaching them manually.

A ServiceAccount token is a credential for authenticating a principal to the API server; it does not determine what the principal may do. RBAC still governs the ServiceAccount's permissions. A short or long token lifetime does not replace least-privilege authorization.

## 6. Providing Secrets to Containers Without Expanding API Permissions

If an application only needs credentials at runtime, you can usually mount the Secret into the Pod or pass a specific key into an environment variable. Kubelet handles fetching the Secret via cluster mechanisms; the application does not necessarily need API permissions to read Secrets.

### 6.1. Mounting a Secret as a Volume

```yaml
spec:
  containers:
    - name: api
      image: registry.example.com/orders-api:1.4.0
      volumeMounts:
        - name: db-credentials
          mountPath: /var/run/secrets/orders-db
          readOnly: true
  volumes:
    - name: db-credentials
      secret:
        secretName: orders-db-credentials
        defaultMode: 0440
        items:
          - key: username
            path: username
          - key: password
            path: password
```

The application reads the two files `/var/run/secrets/orders-db/username` and `/var/run/secrets/orders-db/password`. Read-only mounts reduce the risk of a process accidentally overwriting files in the container. Configure UID/GID and file permissions appropriately for the user running the application; never assume every image runs as root.

When a mutable Secret is updated, volume contents are updated by Kubernetes on an eventual consistency basis. The application must be able to re-read files or reload credentials. If a Secret is mounted via `subPath`, file contents do not update automatically when the Secret changes.

### 6.2. Using a Key as an Environment Variable

```yaml
spec:
  containers:
    - name: api
      image: registry.example.com/orders-api:1.4.0
      env:
        - name: DB_USERNAME
          valueFrom:
            secretKeyRef:
              name: orders-db-credentials
              key: username
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: orders-db-credentials
              key: password
```

Environment variables integrate easily with many applications, but values are fixed in the process environment when the container starts. When the Secret changes, running containers do not automatically receive new values. Recreating Pods or rolling out the workload is needed for the application to pick up new credentials.

Environment variables can also leak through environment dumps, debugging tools, crash reports, or logs if the application inadvertently prints its entire environment. If safe reloading is needed, mounting a Secret volume and reading files is often preferable, provided the application supports reloading.

### 6.3. Providing Only the Required Subset of Data

If a Secret contains multiple keys, use `items` or `secretKeyRef` to pass only the necessary keys into the container. Do not mount a large Secret wholesale into every container if each container only needs one credential. Splitting Secrets by purpose and usage scope helps limit impact if a single container is compromised.

## 7. Protecting Secrets at Rest and in Transit

### 7.1. Encryption at Rest

Secrets are stored in etcd. Under default configurations, Secret data is not necessarily encrypted at rest. Base64 in the API object is not a substitute for encryption. For production clusters, configure encryption at rest for Secret resources using a suitable provider and manage encryption keys securely.

Some environments use Kubernetes' built-in encryption providers; others integrate with an external KMS. When configuring this, determine:

- Which provider and encryption algorithm are used.
- Where encryption keys are created, stored, and who can access them.
- Procedures for rotating keys and re-encrypting existing data.
- Recovery capability if the KMS or key management system becomes temporarily unavailable.
- Whether etcd backups contain sensitive data and how backups are protected.

Enabling encryption at rest does not automatically encrypt older backups. Review backup procedures, backup file access permissions, and corresponding restore procedures.

### 7.2. Protecting Transport Channels and Node Access

The Kubernetes API should be accessed over TLS with proper authentication. Etcd access must be restricted to the control plane and authorized backup systems. On nodes, root access or container runtime access can allow reading data mounted into containers; therefore harden nodes, restrict privileged containers, avoid unnecessary `hostPath` mounts, and control `exec` access into Pods.

Secret volumes are normally delivered by kubelet to Pods as files on the node. Anyone with node administrative rights or sufficient execution rights inside a Pod can retrieve data used by the workload. Thus, Kubernetes RBAC is only one layer in the defense model; node security and operational privileges are equally critical.

### 7.3. Avoid Putting Secrets in Inappropriate Places

Do not:

- Commit passwords, tokens, or private keys to Git, even in private repositories.
- Put credentials into Dockerfiles, image layers, or build arguments that may remain in metadata/logs.
- Print Secret values to stdout/stderr, exceptions, traces, or audit messages.
- Place credentials in command-line arguments if they can appear in process listings or logs.
- Share a single credential across development, staging, and production.
- Grant `get/list/watch secrets` to an account that only needs to use one Secret.

If a Secret has been committed or written to logs, deleting the line from the repository does not invalidate the old credential. You must revoke or rotate the credential, audit access history, and handle distributed copies.

## 8. Managing Secrets Outside the Cluster

For production systems or multi-cluster organizations, an external secret manager can serve as a centralized store. Kubernetes workloads fetch credentials through a CSI driver, External Secrets Operator, or platform-native integration.

Two common patterns:

| Pattern | How It Works | Key Considerations |
| --- | --- | --- |
| Sync to Kubernetes Secrets | A controller reads the external secret manager and creates/updates Secrets in the namespace | Credentials still exist in the Kubernetes API and etcd; requires RBAC and encryption at rest |
| Direct mount via Secrets Store CSI Driver | Pods mount data from the secret provider into the filesystem via a CSI volume | Must protect provider identity, node plugin, rotation, and file access permissions |

An external secret manager centralizes rotation, auditing, and access control. However, it does not eliminate risk by itself: workloads still need an identity to authenticate with the provider, and provider permissions must be scoped per application and environment. If a controller syncs data into Kubernetes Secrets, protect the copies in etcd like any other Secret.

### 8.1. Using Workload Identity Instead of Static Credentials

When supported by the platform, use workload identity or federation mechanisms so Pods receive short-lived identities from the cloud/secret provider. This reduces the need to store a long-lived access key inside a Kubernetes Secret.

Workload identity permissions should be scoped by namespace, ServiceAccount, audience, cluster, or appropriate workload attributes. If multiple applications share one ServiceAccount or identity, the impact of one compromised application expands.

## 9. Secret Rotation and Revocation

Credentials can be exposed, expire, or require periodic replacement by policy. Rotation is the process of replacing old values with new ones while keeping the application running. A solid workflow coordinates the credential issuer, secret store, Kubernetes, and the application.

A typical rotation cycle includes:

1. Generate new credentials in the target system, optionally keeping both old and new credentials valid during a transition window.
2. Update the Secret or secret manager with the new values.
3. Ensure Pods receive the new values: reload volumes, restart containers, or roll out as supported by the application.
4. Verify connectivity and authentication using the new credentials.
5. Revoke the old credentials after clients have switched over.
6. Monitor authentication errors, connections, and any lingering usage of the old credentials.

Do not revoke old credentials immediately after writing a new Secret if Pods are still using old environment variables or the application has not reloaded files. Doing so can cause in-flight requests or un-rolled-out workloads to fail.

### 9.1. Secret Volumes and Environment Variables During Rotation

| Delivery Method | When the Secret Changes | What the Application Must Do |
| --- | --- | --- |
| Standard Secret volume | Files are updated after a delay per kubelet mechanisms | Re-read files or reload configuration |
| Secret volume via `subPath` | Mounted file does not update automatically | Recreate the Pod or change mount method |
| `secretKeyRef` to environment variable | Process environment does not change | Restart/roll out Pods to receive new values |
| Secret manager via CSI | Depends on driver/provider and rotation configuration | Watch mount updates and reload per driver guidance |

Applications should handle credential rotation as a runtime change. For connection pools, this may mean creating new connections, closing old ones over time, and avoiding dropping active requests.

## 10. Auditing and Monitoring Secret Access

Kubernetes API audit logs can record which principal performed an action on Secret resources, at what time, and from which source. Configure an appropriate audit policy to track sensitive operations such as `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete` on Secrets.

When designing auditing, weigh the level of detail recorded. Do not send request/response bodies containing Secret data into logging systems unnecessarily. The goal is to record who accessed a resource and what action was taken, while protecting the audit system itself from unauthorized access.

Activities to alert on or review:

- New principals granted read access to multiple Secrets.
- An application ServiceAccount performing `list` or `watch` across all Secrets in a namespace.
- Users or workloads accessing Secrets outside their normal job scope.
- Production Secrets modified or deleted outside change windows.
- Creation of new Pods mounting sensitive Secrets or changing a workload's ServiceAccount.
- Unusual node access, container `exec` sessions, or RBAC changes.

## 11. Example: Scoping Secrets for API and Worker

Suppose the `orders` system has two workloads:

- `orders-api` only needs read credentials for the database.
- `orders-worker` needs separate credentials to write results to a background processing service.

Do not issue a combined Secret containing both credentials for both workloads. Instead, create two Secrets and two ServiceAccounts, with each Role allowing reads only on its respective Secret. Workloads consume Secrets via volumes or key references and do not need API permissions to read other Secrets.

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-api-db
  namespace: production
type: Opaque
stringData:
  username: orders_reader
  password: REPLACE_WITH_API_DB_PASSWORD
---
apiVersion: v1
kind: Secret
metadata:
  name: orders-worker-token
  namespace: production
type: Opaque
stringData:
  token: REPLACE_WITH_WORKER_TOKEN
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-worker
  namespace: production
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-secret-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-api-db"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-secret-reader
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-api-secret-reader
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-worker-secret-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-worker-token"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-worker-secret-reader
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-worker
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-worker-secret-reader
```

This example illustrates the principle of privilege separation for a case where a process inside the Pod calls the Kubernetes API to read a Secret by name; the ServiceAccounts keep default token mounting enabled so they can authenticate to the API server. If the Pod only mounts Secrets via the Pod spec, kubelet handles provisioning and the application normally does not need a Role to `get` the Secret. In that case, omit the Role/RoleBinding and set `automountServiceAccountToken: false` on the ServiceAccount or Pod if Kubernetes API calls are unnecessary; you can still maintain separate ServiceAccounts to segregate workload identities.

## 12. Permission and Scope Review Workflow

When deploying a new Secret, review in this order:

1. **Identify the data:** which credentials does the Secret hold, which system issues them, and when must they rotate?
2. **Identify consumers:** which Pods/containers need the data? Do any sidecars or init containers truly need it?
3. **Choose the scope:** place the Secret in the workload's namespace; separate environments and applications per governance needs.
4. **Choose delivery method:** volume, environment variable, CSI driver, or secret manager; select one supporting reload if rotation is needed.
5. **Apply least privilege:** separate ServiceAccount; Role with only needed verbs and resources; use `resourceNames` where suitable.
6. **Protect storage:** encryption at rest, backups, etcd, nodes, and transport channels.
7. **Verify in practice:** confirm granted and denied permissions; verify Pods receive only the exact keys needed.
8. **Monitor and revoke:** audit access, rotate, remove old credentials, and prune unneeded permissions.

Useful commands:

```bash
# List Secret names in a namespace without displaying values
kubectl get secrets -n production

# View metadata and type of a Secret
kubectl describe secret orders-api-db -n production

# Check whether a ServiceAccount has permission to get a named Secret
kubectl auth can-i get secret/orders-api-db \
  --as=system:serviceaccount:production:orders-api \
  -n production

# Check Secret list permission
kubectl auth can-i list secrets \
  --as=system:serviceaccount:production:orders-api \
  -n production

# Inspect which Secrets a Pod references in its spec
kubectl get pod <pod-name> -n production -o yaml
```

Avoid running `kubectl get secret -o yaml` in shared terminals or logs unnecessarily, as the output can contain Base64-represented Secret data. When inspecting contents is necessary, do so in a controlled environment and never save the output into public logs or tickets.

## 13. Common Security Mistakes

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Assuming Base64 is encryption | Credentials can be decoded directly | Use encryption at rest and RBAC controls |
| Sharing the `default` ServiceAccount | Workloads inherit the same permission scope | Create dedicated ServiceAccounts per application |
| Granting broad `list`/`watch` on Secrets | Principals can read many credentials | Grant only `get` scoped by `resourceNames` if sufficient |
| Putting all credentials in one Secret | Containers receive more data than needed | Split Secrets by consumer and purpose |
| Storing Secrets in Git or images | Data persists in history and artifacts | Use a secret manager, secure provisioning, and rotate if exposed |
| Tightening RBAC but ignoring node access | Anyone with node rights can read mounted data | Harden nodes, runtime, and `exec` permissions |
| Using env vars without rolling out on rotation | Pods continue using old credentials | Design restart/reload and transition workflows |
| Deleting old Secret immediately after update | Workloads not yet updated may fail | Confirm rollout/reload before revoking old credentials |
| Leaving `automountServiceAccountToken` enabled unnecessarily | Pods hold API server access credentials | Disable automount or use intentional projected tokens |
| Not auditing sensitive operations | Hard to investigate who read or modified Secrets | Enable audit policies, store logs securely, and alert on anomalies |

## 14. Self-Check Questions

1. Why does Base64 in a Secret's `data` field not protect data?
2. How do namespaces scope Secrets, and why are they not an absolute security boundary?
3. How do `get`, `list`, and `watch` on Secrets differ in the scope of data they can expose?
4. How does `resourceNames` narrow RBAC permissions?
5. When a Pod only mounts a Secret via a volume, does the application necessarily need `get secrets` permission? Why or why not?
6. What risks do dedicated ServiceAccounts and `automountServiceAccountToken: false` reduce?
7. How do Secret volumes, `subPath`, and environment variables behave differently when a Secret is rotated?
8. Which layer does encryption at rest protect, and what additional measures are needed for backups, nodes, and auditing?
9. Why should old credentials not be revoked before verifying that workloads have received the new credentials?

A Secret is merely a mechanism for supplying sensitive data to workloads. Actual security comes from restricting who can read or alter Secrets, limiting which workloads receive the data, protecting storage and transport, and maintaining rotation and audit processes. When every application has its own identity and uses only the exact credentials it needs, an incident in one workload is far less likely to spread to other applications and environments.

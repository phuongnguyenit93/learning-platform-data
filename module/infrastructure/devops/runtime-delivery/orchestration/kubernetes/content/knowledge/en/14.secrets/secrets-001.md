# Secret Types and Choosing the Right Data Representation in Kubernetes

## Learning Objectives

Applications on Kubernetes often need information that should not be made public: database passwords, TLS private keys, container registry credentials, or API access tokens. Kubernetes provides the **Secret** object to store sensitive data and supply it to Pods or appropriate controllers. However, a Secret **does not automatically become a completely secure vault** simply because it is named "Secret"; security also depends on RBAC, encryption at rest, how data is introduced into the cluster, read permissions on the node, and key rotation lifecycles.

This lesson belongs to the **Secret** chapter of the Kubernetes curriculum, connecting secure configuration management with Pods, Deployments, Services, networking, RBAC, storage, and deploying, updating, monitoring, and troubleshooting workloads according to desired-state principles and safe operations.

After completing this lesson, you will be able to:

1. Distinguish between a Secret and a ConfigMap, and between sensitive data and non-sensitive configuration data.
2. Identify built-in Secret types and determine the right `type` for credentials, TLS, SSH, registries, service accounts, or bootstrap tokens.
3. Understand `data`, `stringData`, Base64, key rules, namespaces, and size limits.
4. Create and inspect Secrets with YAML and `kubectl` without putting real credentials into shell history, terminal logs, or Git.
5. Choose the right consumption method via **environment variables**, **Secret volumes**, **imagePullSecrets**, or projected service account tokens for each purpose.
6. Explain updates, rotation, `immutable`, RBAC access permissions, encryption at rest, and leak risks through Pods and logs.
7. Practice in a dedicated namespace using dummy values and verify that an application receives the Secret without printing secret contents.

## 1. What Does a Secret Solve, and What Does It Not Solve?

**A Secret is an API resource with `apiVersion: v1`, `kind: Secret`** and always belongs to a namespace. The object stores key–value pairs as bytes (in a manifest, `data` is Base64-encoded). When a Pod or controller is configured to use a Secret, kubelet or the corresponding component can retrieve the data and supply it to the process.

~~~mermaid
flowchart LR
    O["Managed secret source<br/>vault / provisioning system / pipeline"]
    S["Kubernetes Secret<br/>namespace: app-lab"]
    API[("kube-apiserver / etcd<br/>RBAC + encryption at rest if enabled")]
    K["kubelet on the node running the Pod"]
    P["Application container<br/>env or volume mount"]
    C["Integrated controller<br/>Ingress, registry, operator"]
    O -->|"controlled creation / sync workflow"| S
    S --> API
    API -->|"controlled API"| K --> P
    API -->|"if permitted and supported"| C
~~~

Secrets help **decouple credentials from application images** and provide a distribution mechanism through the Kubernetes API, but they do not automatically:

- Encrypt data just because `data` contains Base64 strings.
- Prevent anyone with `get`/`list` Secret permissions, or anyone allowed to create a Pod using Secrets in the same namespace, from reading the values.
- Guarantee that credentials will not appear in logs, environment variables, process memory, backups, or observability tools.
- Rotate passwords at the source system or force an application to reload new values.
- Replace a dedicated secret management system, HSM/KMS, or short-lived identity solution when risk is high.

### Secret vs. ConfigMap

| Criterion | Secret | ConfigMap |
|---|---|---|
| Purpose | Sensitive data and data requiring access control | Non-sensitive configuration |
| Examples | API credentials, passwords, private keys, registry auth | Public service URLs, non-sensitive feature flags, ports, standard templates |
| API | `kind: Secret` | `kind: ConfigMap` |
| Data format | `data` (bytes, Base64 in YAML) and `stringData` (input strings) | `data` (string) and `binaryData` (bytes, Base64) |
| Controls | RBAC, admission, encryption at rest, Pod access; requires proper configuration | RBAC still matters, but not designed to hold credentials |
| Automatically secured? | **No**; requires cluster and workflow configuration | **No**; does not store secrets |

**Practical boundary:** a public-style database host like `db.internal.svc` can usually go into a ConfigMap, whereas the password/access credentials must be a Secret. However, a URL **containing a username/password or token** is sensitive data, even if the field is named `DATABASE_URL`.

## 2. Eight Built-in Kubernetes Secret Types

The `type` field is a **string identifying a data convention**, helping Kubernetes or consuming tools recognize the meaning of a Secret. Not every type is used automatically by Kubernetes in all cases; many types are only useful when a Pod or controller is configured to reference them.

| `type` | Used For | Common Data Keys | Notes |
|---|---|---|---|
| `Opaque` | Application-specific sensitive credentials/data | Arbitrary keys such as `password`, `api-token` | Default when `type` is omitted; no dedicated credential schema. |
| `kubernetes.io/service-account-token` | Token attached to a ServiceAccount via the **legacy** mechanism | `token`, `namespace`, `ca.crt`; annotation `kubernetes.io/service-account.name` | Do not create long-lived tokens for ordinary workloads; prefer TokenRequest/projected tokens. |
| `kubernetes.io/dockercfg` | Registry credentials in the legacy Docker format | `.dockercfg` | Legacy; usually choose `dockerconfigjson` for modern setups. |
| `kubernetes.io/dockerconfigjson` | Docker registry authentication | `.dockerconfigjson` | Used via `imagePullSecrets`; data is valid JSON matching the config structure. |
| `kubernetes.io/basic-auth` | Username/password for apps or services using Basic Auth | `username`, `password` | Data must be paired with transport protection; the type does not enable HTTP Basic Auth on its own. |
| `kubernetes.io/ssh-auth` | SSH private key | `ssh-privatekey` | Private keys are highly sensitive; the application implements the connection and host key verification itself. |
| `kubernetes.io/tls` | TLS certificate and private key | `tls.crt`, `tls.key` | Commonly used with supporting Ingress/controllers; expiration and key/cert compatibility must be managed. |
| `bootstrap.kubernetes.io/token` | Bootstrap token when a node joins a cluster via the bootstrap flow | `token-id`, `token-secret`, and bootstrap config fields | Usually in the `kube-system` namespace; intended for cluster administration, not application credentials. |

### 2.1. When to Choose `Opaque`?

Choose `Opaque` when sensitive data **does not belong to a special format contract** of the built-in types—for example, an application API key, database password, signing secret, or webhook secret.

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-api-credentials
  namespace: secrets-lab
type: Opaque
stringData:
  username: "demo-user"
  api-token: "DEMO_ONLY_NOT_A_REAL_TOKEN"
~~~

**These are only dummy values** for learning syntax. For real credentials, **do not** store plaintext values in manifests committed to Git or posted in chat/tickets. Use your organization's secure secret creation and synchronization workflow.

`Opaque` does not require keys to be named `username` or `api-token`. **The application itself determines** which keys must exist, the value format, and how they are used.

### 2.2. `kubernetes.io/basic-auth` for Basic Authentication

Some applications require an explicit username/password pair. The `basic-auth` type uses the `username` and `password` convention:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-basic-auth
  namespace: secrets-lab
type: kubernetes.io/basic-auth
stringData:
  username: "demo-user"
  password: "DEMO_ONLY_NOT_A_REAL_PASSWORD"
~~~

This Secret type **does not configure an HTTP server or reverse proxy to turn on authentication automatically**. Only a controller or application that knows how to read the Secret enforces Basic Auth. HTTP Basic Authentication sends identity information in headers that can be decoded; in real transit, TLS and appropriate access policies are required.

### 2.3. `kubernetes.io/ssh-auth` for SSH Private Keys

The `ssh-auth` type uses the `ssh-privatekey` key. In operations, it can be created from a file containing a private key at a protected path:

~~~bash
# Syntax example; DO NOT execute unless you have an authorized test private key.
kubectl -n secrets-lab create secret generic demo-ssh-key \
  --type=kubernetes.io/ssh-auth \
  --from-file=ssh-privatekey=/secure/path/to/test_private_key
~~~

Kubernetes validates the format/key to a certain extent based on the Secret type, but **does not replace verifying that the private key is valid, has proper permissions, is uncompromised, or matches the server/host key**. SSH host verification remains a separate concern (for example, a properly managed `known_hosts` file).

Do not embed real private keys directly into example YAML, command lines, or documentation; do not use Secrets as a way to bypass key protection and rotation requirements.

### 2.4. `kubernetes.io/tls` for TLS Certificates and Private Keys

The `tls` type mandates two required keys in the data:

- `tls.crt`: the PEM certificate (and intermediate chain if required by the controller).
- `tls.key`: the corresponding PEM private key.

It can be created from managed files:

~~~bash
# Only run if the files are authorized for use and the cluster/namespace has been verified.
kubectl -n secrets-lab create secret tls demo-web-tls \
  --cert=/secure/path/to/tls.crt \
  --key=/secure/path/to/tls.key
~~~

A Kubernetes Secret object **does not automatically make port 443 serve HTTPS**. An Ingress controller, gateway, application, or TLS termination component must be configured to reference the Secret; you also must verify the domain name, certificate chain, expiration, algorithm, and that the private key matches the certificate. Successful creation of the Secret **does not prove the certificate is trusted by browsers**.

Example of an Ingress referencing a Secret in the **same namespace**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-web
  namespace: secrets-lab
spec:
  ingressClassName: your-controller
  tls:
    - hosts:
        - demo.example.com
      secretName: demo-web-tls
  rules:
    - host: demo.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
~~~

This is an **illustrative structure**, not a ready-to-deploy manifest: `ingressClassName`, DNS, the controller, the Service, and the certificate must exist and be satisfied first. Do not use `demo.example.com` or test keys in production.

### 2.5. `kubernetes.io/dockerconfigjson` for Pulling Images from a Private Registry

For registries requiring authentication, a Secret of type `kubernetes.io/dockerconfigjson` contains the `.dockerconfigjson` key, typically supplied to kubelet via `imagePullSecrets`.

~~~bash
# Syntax to create from a verified test Docker config JSON.
kubectl -n secrets-lab create secret generic demo-registry-auth \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure/path/to/config.json
~~~

Example Pod reference:

~~~yaml
spec:
  imagePullSecrets:
    - name: demo-registry-auth
  containers:
    - name: app
      image: registry.example.com/team/app:1.0.0
~~~

The registry Secret must exist in the **same namespace as the Pod**. `imagePullSecrets` supplies credentials for pulling images; it **does not** mean the registry data is mounted as environment variables in the application.

**Source file security:** A Docker config may contain reversibly encoded credentials or login details for multiple registries. Do not copy `~/.docker/config.json` wholesale into a cluster if it holds unnecessarily broad permissions. Some configs only reference a credential helper and do not contain inline auth suitable for direct use. Prefer pull credentials restricted to read-only access, scoped to specific repositories, with a TTL/rotation schedule.

The `kubernetes.io/dockercfg` type uses the `.dockercfg` key for the legacy Docker format. Only choose it when tooling requires that format; most modern workflows should use `dockerconfigjson`. The API validates JSON syntactically according to the type, **and does not automatically verify that the credentials are actually accepted by the registry**.

### 2.6. `kubernetes.io/service-account-token`: Legacy Mechanism, Avoid by Default

A Secret of type `kubernetes.io/service-account-token` is bound to a ServiceAccount via an annotation such as `kubernetes.io/service-account.name`. A controller can populate the token and related data for the long-lived/legacy token mechanism.

**For ordinary workloads, do not manually create this Secret type.** Modern Kubernetes prefers **projected service account tokens** with TokenRequest: tokens are bound to an expiration and audience, and kubelet can refresh them as appropriate. If a token is needed for a controlled administrative task, a temporary token request mechanism can be used:

~~~bash
# This command prints a sensitive credential to stdout; run only under an authorized procedure.
kubectl -n secrets-lab create token demo-service-account --duration=10m
~~~

`demo-service-account` must exist and the caller must have appropriate permissions. `--duration` is the requested lifetime; the actual lifetime is subject to API server policy. Do not paste tokens into logs, chat, or tickets, and do not assume having a token means the desired RBAC permissions are in place.

For Pods that do not need to call the Kubernetes API, consider:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

For Pods that need the API, design a dedicated ServiceAccount with least-privilege RBAC, favoring short-lived/rotated tokens instead of issuing static long-lived tokens.

### 2.7. `bootstrap.kubernetes.io/token`: For Cluster Administration

The `bootstrap.kubernetes.io/token` type serves the **bootstrap token** mechanism when a node registers with the control plane through a configured bootstrap flow. It is not a Secret for issuing API keys to applications.

It is typically named in the format `bootstrap-token-<token-id>` and managed in `kube-system` with fields such as `token-id`, `token-secret`, `expiration`, and `usage-bootstrap-...` flags. Actual usage depends on bootstrap policy and cluster management tools such as kubeadm.

Do not create, edit, or delete bootstrap tokens in an operating cluster just to test Secret types. Mistakes can disrupt node join workflows and authentication permissions.

### 2.8. Custom Secret Types

Kubernetes also allows custom `type` values, such as `secrets.example.com/vendor-credential`. In that case, the data keys and their meanings are defined by your organization's **controller or application**; the core API does not interpret custom formats the way it does built-in types.

If a controller requires a specific type, do not substitute `Opaque` just because the internal data looks similar: the controller may select Secrets based on `type` or require dedicated keys.

## 3. Choosing a Secret Type by Use Case

| Need | Consider Using | Data to Verify | When to Consider Another Option |
|---|---|---|---|
| Database password / application API token | `Opaque` | Keys defined by the app, e.g., `db-password` | If workload identity or short-TTL dynamic secrets are available, long-lived static credentials may not be needed. |
| Username/password for Basic Auth protocol | `kubernetes.io/basic-auth` | `username` and `password` | An app with its own contract may use `Opaque` if it does not consume this type. |
| TLS certificate and private key | `kubernetes.io/tls` | `tls.crt`, `tls.key` | A certificate management service/operator can issue and rotate the Secret automatically per policy. |
| SSH private key | `kubernetes.io/ssh-auth` | `ssh-privatekey` | Prefer short-lived identity/tokens or keyless mechanisms where supported. |
| Pulling images from a private registry | `kubernetes.io/dockerconfigjson` | `.dockerconfigjson` | Registries with node/workload identity or a suitable credential provider can avoid static Secrets. |
| Legacy Docker config compatibility | `kubernetes.io/dockercfg` | `.dockercfg` | For new configurations, migrate to `dockerconfigjson` whenever possible. |
| Workload calling the Kubernetes API | Projected ServiceAccount token (no need to manually create a legacy Secret) | System-issued short-lived token | Only use legacy `service-account-token` Secrets when compatibility requires it and controls are explicit. |
| Node bootstrap | `bootstrap.kubernetes.io/token` | Bootstrap token and cluster join metadata | Reserved for cluster administrators and approved bootstrap workflows. |
| Non-sensitive configuration | **ConfigMap**, not Secret | Feature flags, URLs without credentials | If a value contains a password/token, move it to a Secret or appropriate secret source. |

**Principle:** choose based on the **data consumer** and sensitivity level, not merely on the name. The TLS type does not replace verifying the certificate chain; the Docker config type does not guarantee an image pull succeeds; the basic-auth type does not turn on authentication in the application.

## 4. `data`, `stringData`, and Base64: Read Carefully Before Storing

### 4.1. `data` Is Bytes Represented in Base64

In Kubernetes Secret YAML/JSON, `data` is a map of key → byte string; in the JSON/YAML representation, values are Base64-encoded:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-encoded
  namespace: secrets-lab
type: Opaque
data:
  message: ZGVtby1vbmx5
~~~

`ZGVtby1vbmx5` is the Base64 encoding of the string **`demo-only`**. Anyone who has the Base64 value can decode it. Therefore:

- **Base64 is encoding, not encryption**—there is no decryption key or security boundary.
- A YAML file containing Base64 `data` for a real password still **contains the password** in terms of exposure risk.
- `kubectl get secret ... -o yaml/json` can expose these values; `kubectl describe secret` typically shows only key names and sizes, making it safer for routine inspection, though metadata still requires control.

### 4.2. `stringData` for String Input

`stringData` lets you write values as plain strings, which the API server converts into `data` upon storage:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-strings
  namespace: secrets-lab
type: Opaque
stringData:
  username: "demo-user"
  api-token: "DEMO_ONLY_NOT_A_REAL_TOKEN"
~~~

When reading back the live object, you normally see the data under `data` in Base64; `stringData` is a **write-only** input field. If the same key appears in both `data` and `stringData` during creation/update, the value from `stringData` takes precedence when merging.

**Warning on server-side apply:** `stringData` **does not work well with server-side apply / field ownership** because it is not persisted as an ordinary field. In GitOps/SSA workflows, consult your Secret management tool's documentation and consider external provisioning rather than storing plaintext in Git.

### 4.3. Key Rules, Size, and Namespace

- Keys under `data`/`stringData` use alphanumeric characters, `-`, `_`, `.`; with `envFrom`, any name that is invalid under environment variable naming rules may be skipped.
- A Secret has a size limit, typically **up to 1 MiB**. Secrets are not meant for storing database dumps, media files, or arbitrary large certificate bundles.
- Secrets are **namespaced** resources. A Pod and a Secret referenced through standard Pod mechanisms must reside in the **same namespace**; do not assume a Pod can mount a Secret directly from another namespace using only its name field.
- Secret names and keys are configuration metadata and should not themselves contain credentials or sensitive personal data.
- Creating too many very large Secrets also incurs memory and API overhead, especially when many Pods/volumes must synchronize data.

### 4.4. Do Not Confuse `type` with How Data Is Protected

`Opaque`, `tls`, and `basic-auth` all store data through the same Kubernetes Secret mechanism. `type` selects the **structure and consumption contract**, not "stronger encryption." Different Secret types may have different **required-key validations**, but they do not guarantee that the internal data is valid for the target system.

## 5. Injecting Secrets into Pods: env, volume, and imagePullSecrets

### 5.1. Referencing a Single Key via Environment Variable

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-env-consumer
  namespace: secrets-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "test -n \"$DEMO_TOKEN\" && echo 'token is present' && sleep 3600"]
      env:
        - name: DEMO_TOKEN
          valueFrom:
            secretKeyRef:
              name: demo-strings
              key: api-token
~~~

When the container starts, kubelet passes the `api-token` value as the `DEMO_TOKEN` environment variable. **Do not print `$DEMO_TOKEN` to logs.** Values passed via env can leak through the process itself, crash reports, debug shells, or high-privilege observability tools.

**Updating a Secret does not automatically update environment variables of a running container.** You must actively restart the application/Pod via a rollout workflow to receive the new env values. Also, do not confuse changing `Secret.data` with changing `Deployment.spec.template`: Kubernetes does not automatically create a new Deployment revision just because a Secret changed.

### 5.2. `envFrom` Loads Multiple Keys, Requiring Key Name Control

~~~yaml
envFrom:
  - secretRef:
      name: demo-strings
~~~

`envFrom` loads keys that are valid as environment variable names; if a key is invalid as an environment variable name under the applicable rules, kubelet may skip that key and emit an Event. With a key like `api-token` containing a hyphen `-`, **do not rely on `envFrom` when you specifically expect `DEMO_TOKEN` to be created**. Use `env[].valueFrom.secretKeyRef` to name the variable explicitly.

Loading an entire Secret also widens the scope of data visible to the container; pass only the keys it actually needs.

### 5.3. Mounting a Secret as a File

~~~yaml
spec:
  volumes:
    - name: app-credentials
      secret:
        secretName: demo-strings
        items:
          - key: api-token
            path: token
        defaultMode: 0400
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "test -s /run/credentials/token && echo 'token file exists' && sleep 3600"]
      volumeMounts:
        - name: app-credentials
          mountPath: /run/credentials
          readOnly: true
~~~

Kubelet projects the selected keys as files inside the Secret volume. `defaultMode: 0400` illustrates owner-read-only mode according to filesystem semantics; actual access also depends on user/group, fsGroup, security policies, and the container runtime.

**Key points to remember during rotation:**

- For a normally mounted Secret volume, kubelet updates the data **eventually**, not synchronously in real time. The application must also **re-read the file** or reload its configuration to pick up the new value.
- A Secret mounted via `subPath` **does not receive automatic updates** through the standard Secret volume mechanism.
- When a Secret is marked `immutable`, `data` cannot be modified; rotation typically requires creating a new Secret and updating the reference.
- If the application holds onto an old file descriptor or caches the credential, even when the new file appears, the process may continue using the old value.

### 5.4. Secrets for Pulling Images

`imagePullSecrets` lives in the **Pod spec** (or can be configured via a ServiceAccount for Pods to inherit through the corresponding mechanism). Kubelet uses these credentials to authenticate with a registry when pulling an image.

~~~yaml
spec:
  imagePullSecrets:
    - name: demo-registry-auth
  containers:
    - name: app
      image: registry.example.com/team/app:1.0.0
~~~

Do not mix up `imagePullSecrets` with `env` or `volumeMounts`: the first provides credentials for **image pulling**, while the latter two supply data to the application process. On `ImagePullBackOff`, investigate the registry, image, token scope, network/TLS, and Events rather than assuming an application Pod bug.

### 5.5. Optionality and Missing-Key Errors

If a Pod references a Secret or required key that does not exist, the container may fail to be created properly; Events will indicate the reason (such as missing configuration). The `optional: true` flag where supported can allow a missing Secret or key, but **should not be used** to mask a credential that is genuinely required for startup.

When a Secret is updated while a Pod is running, there is no guarantee that all external components (Ingress, CSI, operators) reload automatically the way a Secret volume does. Always check the documentation of the **consuming component**.

## 6. Security Model: Who Can See the Data?

### 6.1. Reading a Secret Is Reading the Credential

A Secret holds sensitive data in a recoverable form; a user or service account with `get`/`list` Secret permissions in a namespace can generally retrieve those values. **`list` permission** can also expose many Secrets at once. Never treat Secret naming conventions or Base64 as a security layer.

~~~bash
# Permission-check commands; they do not display Secret data
kubectl auth can-i get secrets -n secrets-lab
kubectl auth can-i list secrets -n secrets-lab
kubectl auth can-i create pods -n secrets-lab
kubectl auth can-i update secrets -n secrets-lab
~~~

When RBAC allows creating Pods in a namespace, an actor may have an **indirect** way to access Secrets in that namespace by creating a Pod that references the Secret, even without direct read permission on Secrets, depending on active admission/security policies. Therefore, restricting `get secrets` alone while granting arbitrary Pod creation rights is **not enough** to establish a strong secret boundary.

Apply the following practices:

- Separate namespaces by appropriate trust boundaries, not just by application name.
- Use dedicated ServiceAccounts for workloads with least privilege; many applications **do not need API permissions to use mounted Secrets**.
- Control both `create/patch/update pods` and permissions to edit Deployments/StatefulSets, because Pod templates can be used to reference Secrets.
- Use admission policies and cluster controls to restrict images, runtimes, namespaces, mounts, service accounts, and network access.
- Protect `kubectl exec` and ephemeral debug containers, because anyone permitted to attach to a container or run commands inside it can read environment variables and mounted files.

### 6.2. Encryption at Rest: Different from Base64

Kubernetes provides an **encryption at rest** mechanism for supported API resources, including Secrets, when properly configured by an administrator. In a cluster without this enabled, Secrets may be stored in etcd unencrypted at the Kubernetes storage layer. Systems should consider:

1. `EncryptionConfiguration` and the encryption providers supported by the API server.
2. Envelope encryption/KMS when centralized key management is required.
3. Access permissions to etcd, snapshots/backups, disks, and control plane infrastructure.
4. Encryption key rotation and re-encryption procedures per policy.
5. API access auditing and log protection so credentials are not inadvertently captured.

Encryption at rest protects stored data **within its design scope**; it does not make data unreadable to principals with valid API permissions. Kubelet and containers still must receive plaintext values to use them.

### 6.3. Nodes and Applications Remain Attack Surfaces

When a Pod needs a Secret, kubelet on the node retrieves and supplies the data to that Pod. Secret volumes are backed by temporary storage on the node (commonly RAM-backed), yet an attacker with privileged access on the node or access to the process can still read the relevant data.

Common risks:

| Leak Vector | Example | Mitigation |
|---|---|---|
| Source control | Committing YAML with real `stringData.password` | Use secret provisioning systems and secret scanning; never store plaintext in Git. |
| Terminal and CI | `--from-literal=password=...` saved in shell history, process args, or pipeline logs | Prefer protected files/stdin or vault/CI secret stores; do not enable shell tracing. |
| Application logs | Printing all env vars for debugging | Redact/do not log credentials; inspect frameworks and exception handlers. |
| Container debugging | Someone with `exec` access reading env or Secret volumes | Least-privilege RBAC, admission/runtime policies, auditing, and debug restrictions. |
| Node | Privileged process reading memory/mounts | Harden nodes, restrict `privileged`/`hostPath`, control root and kubelet access. |
| API/etcd backups | Extracting Secrets via `get -o yaml` or snapshots | Encryption at rest, protect backups, restrict read access, and audit. |
| Temporary files | Copying PEM/private keys into shared directories | Restrict source file permissions, clean up securely, never bake into images. |

**Do not use Secrets as an arbitrary data-passing mechanism across untrusted groups in the same namespace.** Namespaces, RBAC, and Pod access must be designed cohesively with data sensitivity.

## 7. Lifecycle: Create, Update, Rotate, and Revoke

A Secret rarely exists in isolation; it is tied to the **credential lifecycle** at a source system:

~~~mermaid
flowchart LR
    A["Issue credential<br/>scope and TTL"]
    B["Deliver to cluster<br/>secure workflow"]
    C["Pod/controller<br/>consumes Secret"]
    D["Rotate<br/>issue new version"]
    E["Verify workload<br/>uses new version"]
    F["Revoke old credential<br/>after transition period"]
    A --> B --> C --> D --> E --> F
~~~

### 7.1. Changing Secret Data Does Not Mean Every App Has the New Value

| Consumption Method | When Secret Is Updated | Action Needed |
|---|---|---|
| `env.valueFrom.secretKeyRef` | Existing container environment variables **do not change automatically** | Controlled Pod rollout/restart or another credential-fetching mechanism. |
| `envFrom.secretRef` | Same as `env`: loaded values do not change for running processes | Controlled Pod replacement/restart. |
| Standard Secret volume | Kubelet may update files **after a delay** | App must re-read or reload the file; verify propagation. |
| Secret volume using `subPath` | Does not receive dynamic updates like a normal volume mount | Avoid `subPath` if automatic rotation is needed; replace Pod as needed. |
| `imagePullSecrets` | Used when pulling images / authenticating with registry | Check subsequent pulls and registry permissions; running Pods do not re-pull just because the Secret changed. |
| TLS Secret used by Ingress/controller | Depends on the controller's watch/reload capability | Check controller documentation, live served certificate, and expiration time. |
| Projected service account token | Kubelet can refresh the token as needed via TokenRequest | App/client must re-read the token properly; do not cache expired tokens. |

Do not look solely at `kubectl get secret` to conclude rotation succeeded. You must verify the **credential source**, the **actual Pods/applications**, and **when the old key is revoked**. Revoking too early can break Pods that have not reloaded yet; revoking too late leaves the old key as an active risk surface.

### 7.2. `immutable: true`

For Secrets whose data **should not change** during their lifecycle, you can use:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-immutable-v1
  namespace: secrets-lab
type: Opaque
immutable: true
stringData:
  token: "DEMO_ONLY_IMMUTABLE_V1"
~~~

When `immutable: true` is set, the Secret data cannot be modified in place; nor can you simply flip `immutable` back to `false` to lift the constraint. For rotation, create a **new Secret with a different name** (for example, `demo-immutable-v2`), update Pod/Deployment references, and perform a controlled rollout.

Do not assume that deleting and recreating an immutable Secret **with the same name** will automatically update all containers/volumes using the old Secret. Kubelet and existing Pods may continue using the old data; plan Pod replacement. Immutability can reduce watch overhead and prevent accidental edits, but it does not replace credential governance.

### 7.3. Shorten Credential Lifetimes

Whenever possible, prefer:

- Workload identity/federation instead of storing long-lived access keys.
- Credentials with only required permissions, scoped by service and environment.
- Short-lived tokens refreshed automatically with revocation/reconciliation paths.
- Managed secret managers/KMS and controllers to sync data into Kubernetes only when truly needed.
- Read-only image pull credentials scoped per registry/repository.

**External Secrets Operator**, **Secrets Store CSI Driver**, **Sealed Secrets**, and similar solutions are **add-on components**, not how every Kubernetes cluster works by default. They have different security properties; for instance, some sync into **Kubernetes Secrets** while others mount directly from an external secret store. You must understand where plaintext resides, provider permissions, rotation flows, and disconnect handling.

## 8. Safe Hands-On Practice: Dummy Secret and Consumer Pod

**Goal:** create an `Opaque` Secret with **dummy data**, have a Pod read it via env and file, and inspect the structure without printing credentials. Do not use real passwords, tokens, certificates, or registry credentials.

**Prerequisites:** a lab cluster (`kind`, `minikube`, or an assigned test cluster), `kubectl`, the right kubeconfig, and permissions to create a namespace, Secret, and Pod. If you cannot create namespaces, use an assigned lab namespace **after** adjusting all manifests/commands; never use a production namespace for learning.

### Step 1 — Verify Context and Permissions

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

If the context points to the right test cluster and is authorized, create a dedicated namespace:

~~~bash
kubectl create namespace secrets-lab
kubectl auth can-i create secrets -n secrets-lab
kubectl auth can-i create pods -n secrets-lab
~~~

**Stop before writing** if the context is wrong or policy forbids it. `kubectl auth can-i` only evaluates described RBAC permissions; admission policies, quotas, or cluster configuration can still reject the operation.

### Step 2 — Create a Secret Containing Only Dummy Values

Save as `lab-secret.yaml` on your lab machine:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: secrets-lab
  labels:
    purpose: training
type: Opaque
stringData:
  username: "demo-user"
  api-token: "DEMO_ONLY_NOT_A_REAL_TOKEN"
~~~

Preview and apply:

~~~bash
kubectl apply --dry-run=server -f lab-secret.yaml
kubectl apply -f lab-secret.yaml
kubectl -n secrets-lab get secrets
kubectl -n secrets-lab describe secret lab-credentials
~~~

Check `Type`, `Data`, key names, and sizes in `describe`; avoid dumping the whole Secret to the terminal because commands like `get -o yaml` contain decodable Base64 data. Because the lab only uses dummy values, you can learn the format without risking exposure of real credentials.

### Step 3 — Create a Pod Reading the Secret via Both Mechanisms

Save as `lab-pod.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-consumer
  namespace: secrets-lab
  labels:
    app: demo-consumer
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          test -n "$DEMO_USER"
          test -n "$DEMO_TOKEN"
          test -s /run/credentials/token
          echo "PASS: env and mounted secret file exist; values not printed"
          sleep 120
      env:
        - name: DEMO_USER
          valueFrom:
            secretKeyRef:
              name: lab-credentials
              key: username
        - name: DEMO_TOKEN
          valueFrom:
            secretKeyRef:
              name: lab-credentials
              key: api-token
      volumeMounts:
        - name: credential-files
          mountPath: /run/credentials
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: credential-files
      secret:
        secretName: lab-credentials
        items:
          - key: api-token
            path: token
~~~

The Pod uses `DEMO_USER`/`DEMO_TOKEN` from `secretKeyRef` and mounts the same `api-token` key as `/run/credentials/token`. The script only checks for **existence**, never logging the contents. `automountServiceAccountToken: false` avoids automatically mounting an unnecessary Kubernetes API token for the lab Pod.

~~~bash
kubectl apply --dry-run=server -f lab-pod.yaml
kubectl apply -f lab-pod.yaml
kubectl -n secrets-lab get pod demo-consumer -o wide
kubectl -n secrets-lab wait --for=condition=Ready pod/demo-consumer --timeout=120s
kubectl -n secrets-lab logs pod/demo-consumer -c app
~~~

Expected output when the Pod runs and the check script succeeds:

~~~text
PASS: env and mounted secret file exist; values not printed
~~~

In the example, the Pod sleeps for about two minutes and then exits `0`; if you read logs or `wait` after it has completed, the `Ready` condition may no longer apply. In that case, inspect `status.containerStatuses` and logs instead of re-running everything. If the Pod is `Pending`, `ContainerCreating`, or has a mount error, use `describe pod` and Events.

### Step 4 — Diagnose a Missing Secret/Key Without Exposing Contents

Safer commands for structural investigation:

~~~bash
kubectl -n secrets-lab describe secret lab-credentials
kubectl -n secrets-lab describe pod demo-consumer
kubectl -n secrets-lab get events --sort-by=.lastTimestamp
kubectl -n secrets-lab get pod demo-consumer -o wide
~~~

If `secretKeyRef.key` in the Pod does not match a key name in the Secret, the container may fail to start because configuration cannot be retrieved. If the Secret is in another namespace, referencing it by name will not cross namespace boundaries. If the key exists yet the script still fails, check the mount path, file permissions, environment variable name, and script—**never print real credentials to debug**.

### Step 5 — Observe the Difference Between env and Volume During Rotation

With the **lab's dummy values**, you can edit `lab-secret.yaml` to:

~~~yaml
stringData:
  username: "demo-user"
  api-token: "DEMO_ONLY_ROTATED_V2"
~~~

This is an **excerpt to replace inside the existing Secret**, not a standalone manifest. Then run:

~~~bash
kubectl apply -f lab-secret.yaml
kubectl -n secrets-lab describe secret lab-credentials
~~~

If the Pod is still running, the standard Secret volume may be refreshed by kubelet after a delay, while the `DEMO_TOKEN` environment variable received at container startup **does not change automatically**. This lab does not ask you to print or compare values; understand the behavior from the underlying mechanics. For real applications, use probes/metrics or non-sensitive credential version checks that do not expose values.

Because `stringData` is write-only and does not work well with SSA, production rotation workflows must follow your organization's configuration management tooling. Do not turn a lab example into a habit of storing real plaintext in Git.

### Step 6 — Cleanup

Re-verify the context and namespace before deleting:

~~~bash
kubectl config current-context
kubectl -n secrets-lab get pods,secrets
~~~

Only if `secrets-lab` was created specifically by you for this lesson and **contains no one else's data or workloads**:

~~~bash
kubectl delete namespace secrets-lab
~~~

Deleting a namespace deletes all namespaced resources inside it. For real credentials, deleting a Secret from the cluster **does not replace revoking the credential at the source** if the key was ever used or at risk of exposure.

## 9. Diagnosing by Secret Type and Consumption Path

| Symptom | Likely Causes | Verification Steps |
|---|---|---|
| API rejects TLS Secret | Missing `tls.crt` or `tls.key`, malformed data | Check keys and type; validate cert/key files before creation. |
| Ingress still does not serve HTTPS | Wrong Secret namespace/name, controller cannot read it, DNS or cert mismatch | `describe ingress`, Events, and authorized controller logs. |
| Pod `ImagePullBackOff` despite registry Secret | Secret in wrong namespace, `imagePullSecrets` not referenced, auth/token scope error, unreachable registry | `describe pod`, `ServiceAccount`, image name, registry, and network. |
| Pod fails to create container due to missing key | `secretKeyRef`/Secret volume references nonexistent key or Secret not yet created | `describe pod`, `describe secret`, verify names/namespace. |
| Secret changed but app still uses old password | Env does not auto-refresh, app caches credentials, or `subPath` mount used | Consumption path, rollout schedule, application reload logic. |
| Secret volume updated but TLS endpoint still serves old cert | Controller does not auto-reload or retains old TLS sessions/config | Check controller documentation, live served cert, and reconciliation status. |
| ServiceAccount token expired | App caches token, unsuitable token TTL/audience | Check projected token, client reload, and RBAC; do not revert arbitrarily to static legacy tokens. |
| Secret created but app gets Unauthorized | Invalid/revoked credentials or insufficient scope | Verify credentials at source and permission policy; `type` only describes data. |
| `Forbidden` when reading Secret | RBAC does not allow verb/resource/namespace | `kubectl auth can-i` with the right context, ServiceAccount, and namespace. |
| `data` shows Base64 causing misconception of "encrypted" | Base64 is merely byte encoding | Do not treat it as security; review RBAC and encryption at rest. |
| Secret overwritten after patch | GitOps/operator/ExternalSecret controller is reconciling | Check managing source, field ownership, policy, and sync loop. |
| Cannot edit Secret with `immutable: true` | Data is locked as immutable | Provision a newly named Secret, update Pod references, and roll out. |
| Secret too large or quota exceeded | Secret size > limit or namespace quota hit | Use another storage/config system for large files; reduce data footprint. |

### Controlled Troubleshooting Workflow

1. **Verify context and namespace**; never borrow credentials from another environment to test.
2. **Identify the consumer**: Pod env, volume, registry pull, Ingress TLS, or external controller.
3. **Check type/key/reference**, focusing on structure without printing sensitive values.
4. **Check permissions**: RBAC, ServiceAccount, policies, and connectivity to the secret manager/registry.
5. **Check lifecycle**: whether the Secret rotated, whether Pods restarted/reloaded, and whether controllers watch and handle updates.
6. **Inspect real errors**: Events, Pod conditions, redacted application logs, and metrics.
7. **Remediate at the managing source** rather than repeatedly patching live objects while GitOps/Helm/operators overwrite them.

## 10. Principles for Secret Selection and Governance

### Pre-Deployment Checklist

- [ ] Classify data: genuinely sensitive or just ordinary configuration.
- [ ] Choose the `type` matching the consumption contract: `Opaque`, `tls`, `dockerconfigjson`, `basic-auth`, `ssh-auth`, or dedicated token mechanisms.
- [ ] Use required keys accurately; validate certificates, private keys, Docker configs, and token formats **at the source**.
- [ ] Never store plaintext credentials or Base64 of real credentials in Git, code, images, tickets, or pipeline logs.
- [ ] Define least-privilege namespaces, ServiceAccounts, and RBAC; also control who can create Pods/Deployments.
- [ ] Verify encryption at rest, KMS, and etcd backup protection per infrastructure policy.
- [ ] Supply only the required keys to the right containers; avoid unnecessarily broad `envFrom`.
- [ ] Know whether the app consumes the Secret via env, volume, image pull, or controller and how it reloads data.
- [ ] Have a rotation plan and a revocation timeline for old keys; test in staging before applying.
- [ ] If using `immutable`, use versioned Secret names and a reference-update workflow.
- [ ] Prefer short-lived credentials / workload identity when feasible.
- [ ] Maintain metrics/alerts for expiring certificates, auth failures, Secret sync errors, and unused Secrets.
- [ ] Restrict debug/log access and prevent credentials from appearing in support command outputs.

### Comparing Common Options

| Scenario | Preferred Approach |
|---|---|
| App needs a small static secret token in a lab cluster | `Opaque` with application-defined keys; use dummy tokens only for learning. |
| Production needing credentials with automatic rotation | Secret manager and appropriate controller/CSI/workload identity; verify plaintext boundaries. |
| Pod needing to call the Kubernetes API | ServiceAccount + least-privilege RBAC + short-lived projected token; avoid creating static legacy tokens unnecessarily. |
| Private registry pull | `dockerconfigjson` registry auth Secret or supported credential provider/identity; read-only scope. |
| TLS termination | `kubernetes.io/tls` and configured controller; establish proper cert issuance/renewal. |
| Public configuration values | ConfigMap or app configuration; do not inflate Secrets unnecessarily. |

**Core takeaway:** Secret types solve **formatting and data identification**, while real security requires systems governing issuance, storage, reading, rotation, and revocation.

## 11. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "`data` Base64 means it is securely encrypted." | Base64 is only encoding and can be decoded without a key. |
| "Secrets are completely safer than ConfigMaps without extra config." | Secrets require RBAC, encryption at rest, node protection, and secure workflows. |
| "Using the TLS type makes Kubernetes automatically enable HTTPS." | An Ingress/controller/app reference and a valid TLS cert are still required. |
| "`imagePullSecrets` provides login tokens for the app." | It serves image pulling; env/volumes are separate flows. |
| "A Secret in namespace A can be mounted directly into a Pod in namespace B." | Pods and Secrets normally must be in the same namespace; there is no direct cross-namespace reference in Pod specs. |
| "Updating a Secret makes all Pods receive the new value right away." | Env requires container restarts; volumes have propagation delays; apps/controllers must reload. |
| "`stringData` should be used by default in all GitOps server-side apply." | `stringData` is write-only and has limitations with SSA; never store real credentials in Git. |
| "Creating a Secret guarantees registry/TLS login will succeed." | Kubelet/controllers still need proper networking, scope, formatting, and consumption contracts. |
| "Just create a `service-account-token` Secret for workloads calling the API." | Prefer modern short-lived projected tokens / TokenRequest. |
| "`immutable: true` makes credential rotation easier." | Data is locked; typically you must create a new Secret and update references. |
| "Without `get secret`, nobody can read the Secret." | Principals permitted to create Pods/Pod templates in the namespace may gain indirect access depending on policies. |
| "Deleting a Secret from the cluster also revokes the credential at the source." | You must revoke/rotate the credential at the issuing system. |

## 12. Self-Check Questions

1. When should you use a ConfigMap instead of a Secret, and which type does a database connection URL containing a password belong to?
2. Distinguish `Opaque`, `kubernetes.io/basic-auth`, and `kubernetes.io/tls` by how consumers interpret the data.
3. Why is `ZGVtby1vbmx5` not a form of encryption? If a manifest file containing Base64 of a real token is leaked, what is the risk?
4. How does `stringData` differ from `data` regarding input, storage, and server-side apply?
5. With a private registry, why does `imagePullSecrets` serve a different purpose from `env.valueFrom.secretKeyRef`?
6. A Secret contains `api-token`; when should you use `env` with variable name `DEMO_TOKEN` instead of `envFrom`?
7. Why does modern Kubernetes prefer projected ServiceAccount tokens over creating legacy `kubernetes.io/service-account-token` Secrets?
8. When a Secret volume changes, why might an application still use the old value? How does `subPath` affect this?
9. A Secret is marked `immutable: true`; how do you rotate the credential without modifying data in place?
10. Why can granting `get secrets` only to admins while letting every developer create arbitrary Pods in a namespace still pose a risk?
11. A `kubernetes.io/tls` Secret exists, yet HTTPS is not working. Which components do you check first?
12. When `ImagePullBackOff` occurs, what evidence distinguishes bad registry credentials from a wrong image/tag?
13. What boundary does encryption at rest protect, and why does it not replace RBAC or log protection?
14. When rotating a production credential, why shouldn't you revoke the old key immediately after updating the Secret without confirming every consumer has received the new value?

**Remember:** choose a Secret based on the **credential type and consumption contract**, not merely because a string looks secret. Use `Opaque` for app-specific data, `tls` for TLS certs/keys, `dockerconfigjson` for registries, and other types when appropriate; for service accounts, prefer short-lived tokens. Base64 does not secure data. Real security comes from **provisioning sources, RBAC, encryption at rest, how data is mounted/injected, rotation, log controls, and timely credential revocation**.

# Creating Secrets with data, stringData, or Secret Management Tools

Applications running in Kubernetes often need database passwords, API tokens, TLS certificates, or credentials to pull images from private registries. Placing these values directly inside container images, Deployment manifests, ConfigMaps, or unprotected pipeline environment variables can expose them via Git, logs, API read permissions, or deployment systems. Kubernetes provides the **Secret** object to manage sensitive data and inject it into Pods, yet simply creating a Secret **does not mean the secret is protected end-to-end**.

This lesson belongs to the **Secret** chapter of the Kubernetes orchestration curriculum: from Pods, Deployments, and Services to networking, storage, RBAC, deployment, and safe desired-state operations. The focus is on three ways to introduce secret data into deployment workflows: declaring `data`, declaring `stringData`, and using external **secret management tools** outside Kubernetes.

After this lesson, you will be able to:

- Distinguish between `Secret.data` (base64-represented values) and `Secret.stringData` (plaintext string input), including how the API server processes both together.
- Create Secrets via YAML, `kubectl create secret generic`, files, TLS certs, or Docker registry configs without accidentally leaking credentials.
- Choose the appropriate `type`, key names, namespace, and Pod consumption mechanism: `env`, `envFrom`, volumes, or `imagePullSecrets`.
- Explain when Secret updates propagate to Pods, when Pod recreation/rollouts are needed, and the impact of `immutable`.
- Compare using SOPS, Sealed Secrets, External Secrets Operator, Secrets Store CSI Driver, or cloud secret managers/Vault.
- Identify risks involving etcd, RBAC, auditing/logging, GitOps, and Pod creation permissions within a namespace.
- Practice creating Secrets **containing only dummy values**, mounting them into a Deployment, updating the Secret, and observing the difference between environment variables and files.

> **Safety convention:** All credential-like values in this lesson are illustrative data, such as `demo-v1` or `demo-user`, **not real secrets**. Do not replace them with production passwords or tokens when running sample commands, sharing screens, recording logs, or committing lab exercises.

## 1. What Problem Does a Secret Solve, and What Does It Not Solve?

A Secret is a **namespaced** API object; it holds key–value data under `data` and can include `type` and `immutable`. Kubelet can pass needed data into containers according to the PodSpec or use credentials to pull images. The Secret object establishes a separation between **workload configuration** and **secret values**, aiding RBAC, credential rotation, and deployment automation.

~~~mermaid
flowchart TD
    SOURCE["Secret source: administrator / secret manager"] --> PROVISION["Create or sync Secret via controlled workflow"]
    PROVISION --> API["Kubernetes API server"]
    API --> STORE["etcd and encryption-at-rest if enabled"]
    API --> KUBELET["Kubelet on the node running the Pod"]
    KUBELET --> POD["Pod: env / file volume"]
    API --> POLICY["RBAC / admission / audit"]
    POD --> APP["Application consumes credential"]
~~~

This is a high-level diagram; CSI drivers or credential providers may follow different paths. **Kubernetes Secrets do not automatically encrypt data inside the application, rotate tokens, prevent keys from being logged, or replace a dedicated secret vault.**

| Component | Responsibility | What Must Be Protected |
| --- | --- | --- |
| **Secret source** | Create, manage lifecycle, and revoke credentials | Who can create, read, change, and revoke |
| **Kubernetes API/etcd** | Store Secret objects and serve authorized queries | RBAC, encryption at rest, auditing, etcd backups |
| **Kubelet/node** | Distribute Secrets to Pods that need them | Node admin rights, data in memory/volumes, container runtime |
| **Pod/application** | Use credentials to connect to DB/API or read keys | Logs, dumps, app error messages, debug endpoints |
| **CI/CD/GitOps** | Deliver references/ciphertext to cluster, trigger rollouts | Runners, repositories, deployment tokens, pipeline history |

### 1.1. How Does a Secret Differ from a ConfigMap?

At the API level, both Secrets and ConfigMaps carry key–value configuration, but **Secrets are designed for sensitive data** and provide specialized Secret types for specific workflows. Even so, a Secret **does not automatically provide absolute security**: if API permissions are too broad or encryption at rest is not enabled, unauthorized parties can extract the contents.

Do not store passwords in a ConfigMap just because ConfigMaps are convenient for GitOps. Conversely, there is no need to put non-sensitive parameters like ports, feature flags, or public endpoints inside Secrets; separate data by sensitivity and access policy.

## 2. Secret Structure and the `data` and `stringData` Fields

A typical `Opaque` Secret looks like:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-credentials
  namespace: team-a
type: Opaque
data:
  username: ZGVtby11c2Vy
  password: ZGVtby1wYXNzd29yZA==
~~~

The `username` value is the base64 representation of `demo-user` and `password` is the base64 representation of `demo-password`. Both are dummy values. **Base64 is encoding, not encryption**: anyone who sees the base64 string can decode it back to the original content.

### 2.1. `data`: Byte Arrays Represented in Base64

The `data` field maps keys to **bytes**. When transmitted over Kubernetes API JSON/YAML, bytes are represented as valid base64 strings. Example in Bash/Unix:

~~~bash
# Dummy data demo only; printf avoids trailing newline characters
printf '%s' 'demo-user' | base64
# Illustrative output: ZGVtby11c2Vy
~~~

If you use `echo`, the shell usually appends a newline character. Then:

~~~bash
echo 'demo-user' | base64
~~~

produces different base64 output because it encodes the newline as well, leaving an unwanted trailing newline inside the stored Secret credential. For real credentials, **do not put values on the command line or into terminal history** just to base64-encode them; use a proper secret management workflow.

A Secret can hold binary files such as certificates or keys in `data`. Thus `data` is not limited to plain text. Kubernetes Secrets have a typical size limit of **1 MiB per Secret**, making them unsuitable for database dumps, large files, or application data needing storage.

### 2.2. `stringData`: Convenient Plaintext String Declaration

When writing Secret YAML, you can write plain strings in `stringData`:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-credentials
  namespace: team-a
type: Opaque
stringData:
  username: demo-user
  password: demo-password
~~~

The API server converts `stringData` entries into bytes stored under `data`. When reading the object back:

~~~bash
kubectl -n team-a get secret app-credentials -o yaml
~~~

you normally see base64-encoded `data` and **no literal `stringData`**. The `stringData` field is a **write-only input field**, not a separate long-term plaintext store. Therefore, it is convenient for authoring manifests in test environments, yet it offers zero protection if the manifest is committed, backed up, or logged in pipelines.

**Do not place real secrets inside `stringData` in plaintext Git repositories.** Even though Kubernetes shows `data` after storage, the plaintext already existed in source manifests, code reviews, commit history, and pipeline logs. Base64 encoding by the API server does not "fix" that leak.

### 2.3. If Both `data` and `stringData` Contain the Same Key

Example solely to illustrate the merge rule:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: overlap-demo
type: Opaque
data:
  mode: b2xk
stringData:
  mode: new
~~~

`b2xk` is base64 for `old`. When processing the object, **`stringData.mode` overrides `data.mode`**, so the stored value for key `mode` becomes the bytes of `new`. Avoid declaring duplicate keys so manifests remain easy to audit.

### 2.4. `stringData` and Server-Side Apply

Per Kubernetes documentation, `stringData` **does not work well with server-side apply (SSA)**. It is an input field merged into `data`, making field ownership and merge tracking in SSA unintuitive. In a GitOps workflow using SSA to manage desired state, consider:

- Using dedicated Secret-syncing tools or manifests with properly protected `data` from the source.
- Using a secret manager/CSI instead of passing plaintext through YAML.
- Testing how your GitOps controller handles updates, drift, and field ownership.

**Do not use `stringData` as a workaround for storing data in Git**: it provides no encryption and is not the persisted API field of a Secret.

### 2.5. Key Rules, Type, and Namespace

Keys under `data`/`stringData` are used as filenames when mounted or as environment variable names per PodSpec. Key names must obey Secret key syntax; when used with `envFrom`, keys must also be valid environment variable names for the container/runtime. Invalid keys may be skipped during environment variable mapping, generating Events that aid diagnosis.

Secrets belong to **a single namespace**, such as `team-a`. A Pod in namespace `team-b` cannot directly reference Secret `team-a/app-credentials` via `secretKeyRef` or a secret volume. Provision appropriate credentials in the target namespace or use a secret manager with clear access policies.

## 3. Common Secret Types

`type` helps the API, clients, and other components interpret data according to intent:

| `type` | Purpose | Important Keys |
| --- | --- | --- |
| `Opaque` | General user-defined Secret | App-specific: `username`, `password`, `token`… |
| `kubernetes.io/tls` | TLS certificate and private key | `tls.crt`, `tls.key` |
| `kubernetes.io/dockerconfigjson` | Docker config JSON credentials for image pulling | `.dockerconfigjson` |
| `kubernetes.io/dockercfg` | Legacy Docker credential format | `.dockercfg` |
| `kubernetes.io/basic-auth` | Username/password for basic authentication | Usually `username`, `password` in the expected format |
| `kubernetes.io/ssh-auth` | SSH private key | `ssh-privatekey` |
| `kubernetes.io/service-account-token` | Legacy long-lived ServiceAccount token Secret | Avoid as the default choice for modern workloads |
| `bootstrap.kubernetes.io/token` | Bootstrap token for certain node-joining workflows | Dedicated structure and purpose |

### 3.1. Choosing the Right Type Without Confusing It with Security Controls

A `kubernetes.io/tls` Secret requires a matching key and certificate; if an application expects `tls.crt` and `tls.key` files, this type expresses that intent. However, having the right type **does not prove the certificate is valid, unexpired, signed by a trusted CA, or that the private key is secured on nodes**. You must still manage the full certificate lifecycle.

Similarly, `kubernetes.io/dockerconfigjson` holds registry authentication details; if the token has expired or lacks pull permission for a repository, Pods can still hit `ImagePullBackOff`.

### 3.2. Avoid Manually Creating Legacy ServiceAccount Tokens Unless Required

Workloads calling the Kubernetes API should prefer **ServiceAccount tokens issued via the TokenRequest API**, typically mounted as projected tokens with bounded lifetimes and automatic rotation. Do not manually create long-lived `kubernetes.io/service-account-token` Secrets simply for easy token copying: they expand leak exposure and are hard to revoke. If a legacy system strictly requires a long-lived token, enforce dedicated permission scoping and a rotation plan.

## 4. Creating Secrets with `kubectl` or Manifests

There are three common groups of operations:

1. **`data` / `stringData` manifests:** suitable for illustrating structure, labs, or when manifest sources are protected by encryption tooling.
2. **`kubectl create secret`:** creates Secrets from files or inputs on an administrative workstation, avoiding manual base64 encoding.
3. **Secret management tools:** retrieve values from a dedicated vault, either syncing them into Kubernetes Secrets or mounting them into Pods without necessarily creating Secret objects.

### 4.1. Creating from YAML and Inspecting Metadata

Save a Secret manifest with **dummy values**:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: sample-config
  namespace: demo
type: Opaque
stringData:
  demo-key: training-not-secret
~~~

Only after creating the `demo` namespace in a **test** cluster can you apply it:

~~~bash
kubectl -n demo create -f sample-secret.yaml
kubectl -n demo get secret sample-config
kubectl -n demo describe secret sample-config
~~~

`kubectl describe secret` typically shows only **key names and data sizes**, without printing Secret values. `kubectl get secret -o yaml/json` returns base64-encoded data and other metadata; still treat that output as **sensitive** because it can be decoded.

**Caution with client-side `kubectl apply`:** the `kubectl.kubernetes.io/last-applied-configuration` annotation can record the applied manifest and expose plaintext if the manifest uses `stringData`. For real Secrets, use a verified secure GitOps/secret-manager workflow—never treat "apply and read back only base64" as proof of protection.

### 4.2. Creating a Generic Secret from a File

If an application needs a secret configuration file `app.properties`, sample command:

~~~bash
kubectl -n team-a create secret generic app-properties \
  --from-file=app.properties=/secure/input/app.properties
~~~

The declared key name is `app.properties`, and the value is the **bytes of the file**. The path `/secure/input/app.properties` is an example; it must exist on the machine running `kubectl`. The resulting Secret is in the same namespace. If you omit `app.properties=` and pass only `--from-file=/secure/input/app.properties`, the key defaults to the filename.

The advantage over typing a password directly is avoiding placing secrets on the command line. However, you must still protect the source file: permissions, backups, disk storage, temporary memory, command history, and secure deletion per organizational policy. Never copy secret files into a Git repository just to create a Secret.

### 4.3. Creating from an env-file

Example `app.env` file containing **only dummy data**:

~~~text
API_USER=demo-user
API_TOKEN=training-not-secret
~~~

Create:

~~~bash
kubectl -n team-a create secret generic app-env \
  --from-env-file=./app.env
~~~

`--from-env-file` parses key–value pairs from the file according to supported CLI syntax. Key names must fit the application's requirements; verify how the environment handles special characters or quotes before putting real `.env` files into production workflows. **An env file is not automatically encrypted** just because `kubectl` loads it into a Secret.

### 4.4. Creating from Literals: Convenient but Risks Command Exposure

~~~bash
# DUMMY DATA ONLY; never substitute real tokens in shared terminals.
kubectl -n team-a create secret generic app-literal \
  --from-literal=API_TOKEN=training-not-secret
~~~

The `--from-literal=...` argument appears in the command line; depending on the environment, it may be recorded in shell history, command telemetry, or process listings. Do not use this method with production credentials unless strict controls limit exposure. For real Secrets, prefer protected input files or a secret manager.

### 4.5. Creating a TLS Secret

~~~bash
kubectl -n team-a create secret tls web-tls \
  --cert=/secure/certs/tls.crt \
  --key=/secure/certs/tls.key
~~~

The private key in `tls.key` must be protected. This Secret has `type: kubernetes.io/tls`; values must still be managed across issuance, renewal, certificate revocation, and filesystem/node protection. If an Ingress/controller or workload uses the TLS Secret, verify how that component detects rotation.

### 4.6. Creating a Registry Pull Secret

One way to create from a Docker config file:

~~~bash
kubectl -n team-a create secret generic private-registry \
  --from-file=.dockerconfigjson=/secure/docker/config.json \
  --type=kubernetes.io/dockerconfigjson
~~~

`private-registry` is usually referenced via `spec.imagePullSecrets` on a Pod or configured on a ServiceAccount. The Docker config file must have valid structure and pull credentials for the intended registry. Do not put passwords into `--docker-password` flags inside scripts/logs if safer options exist; both the config file and the Kubernetes Secret must be protected.

## 5. Injecting Secrets into Pods: `env`, `envFrom`, File Volumes, and `imagePullSecrets`

Different consumption mechanisms have different update behaviors and security characteristics.

### 5.1. Single Environment Variable via `secretKeyRef`

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-demo
  namespace: team-a
spec:
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      env:
        - name: API_TOKEN
          valueFrom:
            secretKeyRef:
              name: app-credentials
              key: token
~~~

Kubelet fetches the `token` value from Secret `app-credentials` in the **same namespace** and passes it into the container's `API_TOKEN` environment variable at startup. The application sees the plaintext value in its environment even though it does not appear directly in the PodSpec.

**Risks:** environment variables can be printed by the application, crash dumps, debug endpoints, or observability agents. Never log full process environments in production. A missing Secret or missing key usually prevents the container from starting as expected; check `kubectl describe pod` and Events.

### 5.2. `envFrom`: Loading Multiple Keys as Environment Variables

~~~yaml
envFrom:
  - secretRef:
      name: app-env
~~~

Valid keys are exposed as environment variables. If a key is invalid as an environment variable name under the runtime/API version rules, it may be skipped and kubelet records an Event. When multiple sources define overlapping variable names, understand precedence rules and verify actual behavior rather than assuming every key lands "naturally."

`envFrom` can be convenient, but it increases the number of secret values injected into a container. Expose only **the keys the application genuinely needs**; explicit per-field `secretKeyRef` is usually clearer for permissions and reviews.

### 5.3. Secret Volume: Each Key as a File

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: file-reader
  namespace: team-a
spec:
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: credentials
          mountPath: /etc/credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: app-credentials
        items:
          - key: token
            path: token
        defaultMode: 0440
~~~

The file `/etc/credentials/token` contains the **raw bytes**, not the base64 string. Volume mounts are generally read-only inside the container. To limit which keys are exposed to the container, use `items` to select only required keys; if a required key is missing, volume setup can fail.

`defaultMode` only sets OS file permission bits; it **does not replace RBAC**, does not guarantee the app runs with a matching UID/GID to read it, and does not cover all Windows/CSI semantics. Verify `securityContext`, filesystem permissions, and how the application handles files.

### 5.4. Projected Volumes

Kubernetes also offers projected volumes to combine sources such as Secrets, ConfigMaps, or ServiceAccount tokens in a single directory. For short-lived ServiceAccount tokens, a projected `serviceAccountToken` is usually preferable to a legacy token Secret. Each source has distinct update mechanics and permissions; never assume mounting a projected volume automatically rotates every credential and makes the app reload it.

### 5.5. `imagePullSecrets` Is Not Equivalent to `env`/Volumes

~~~yaml
spec:
  imagePullSecrets:
    - name: private-registry
  containers:
    - name: app
      image: registry.example.com/team/api:2.0.0
~~~

`imagePullSecrets` enables kubelet/runtime to authenticate to a container registry to **pull images**; it does not turn the secret into application environment variables. The Secret must reside in the same namespace as the Pod, use the proper credential type/format, be unexpired, and have repository pull permissions. Some platforms use node identity or registry credential providers instead of `imagePullSecrets`; follow your cluster's guidelines.

## 6. Rotation: When a Secret Changes, What Do Running Containers See?

A common mistake is thinking `kubectl patch secret ...` immediately changes every value inside running processes so applications start using the new credential. In reality, it depends on how the Secret is consumed:

| Consumption Method | After Secret Is Updated | Typical Action Needed |
| --- | --- | --- |
| `env.valueFrom.secretKeyRef` | Values in **running processes** do not change automatically | Recreate containers/Pods; with Deployments, typically roll out / reconcile |
| `envFrom.secretRef` | Environment variables in running processes remain a startup snapshot | Recreate Pods to read new values |
| Standard Secret volume | Kubelet updates file contents **eventually**, not synchronously | Application must re-read/reload files; verify propagation |
| Secret volume with `subPath` mount | **Does not receive automatic Secret updates** like standard volume mounts | Replace Pods or redesign the mount |
| `immutable: true` Secret | Existing object's `data` cannot be modified | Planned new Secret + Pod replacement workflow; do not patch directly |
| CSI external secret mount | Depends on driver, provider, and rotation/sync settings | Consult driver docs, refresh behavior, and app reload logic |

### 6.1. Kubelet Updates Secret Volumes with Latency

For standard Secret volumes, kubelet watches for changes through its sync/caching mechanisms; updates do not happen synchronously the instant the API server returns success. Delay depends on Secret change detection policy, cache/watch latency, and kubelet sync intervals.

If an application reads the file only once at startup, **even an updated file will not change the application's behavior**. You need an app reload handler, SIGHUP, or a controlled Pod rollout. For TLS certificates, verify whether your library/server reloads files automatically or requires a restart.

### 6.2. Rotation Requires Overlap with the Old Credential

When passwords or tokens can coexist across multiple versions during transition:

1. Create/enable the new credential in the source system.
2. Update the Secret or external provider and verify sync.
3. Roll out/reload the application and confirm new Pods connect successfully.
4. Monitor traffic, error rates, connection pools, and credential usage.
5. Revoke the old credential **only once no consumers depend on it**.

For systems **that do not support overlap** (e.g., only one active DB password), plan an appropriate cutover/maintenance window to avoid a partial rollout where some Pods hold the old credential and others hold the new one.

### 6.3. Benefits and Limitations of `immutable` Secrets

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-token-v1
type: Opaque
immutable: true
stringData:
  token: training-not-secret
~~~

`immutable: true` prevents modifying `data` and cannot be reverted to mutable on the existing object. It is helpful for configurations tied to a fixed release, reducing watch overhead and preventing accidental edits. However, rotating the value requires **creating a new Secret** (usually versioned by name) and updating Pod references, or deleting/recreating per runbook. Pods referencing a deleted-and-recreated immutable Secret are not guaranteed to see new data until recreated, so avoid `immutable` if workflows still require patching Secrets in place.

## 7. Secret Security: Base64, etcd, RBAC, and Pod Creation Rights

### 7.1. Base64 Does Not Protect Against API Readers

Kubernetes normally displays `data` values in base64. Anyone with `get/list/watch` Secret permissions can retrieve the bytes and decode them. A command like:

~~~bash
kubectl -n <NAMESPACE> get secret <SECRET_NAME> -o yaml
~~~

prints the entire Secret in decodable form. **Do not paste this output into issues, chat, wikis, or CI logs.** `kubectl describe secret` is generally safer for inspecting keys/type/sizes, though even metadata (credential names, key structures) may warrant protection.

### 7.2. Encrypting Secrets at Rest in etcd

Secret objects in Kubernetes may be stored in etcd **unencrypted at the application layer** unless the cluster has encryption at rest configured. Verify your cluster's **EncryptionConfiguration** policy or the encryption guarantees enabled by your managed Kubernetes provider. Encryption at rest reduces the risk of data exposure from direct access to the storage backend, but **does not prevent identities with valid API permissions from reading Secrets**.

Additionally:

- Protect etcd backups/snapshots as sensitive data.
- Use TLS and proper authorization between API server ↔ etcd and node ↔ API.
- Protect nodes and kubelet: anyone with root or container-read access on a node can inspect Secret values used by Pods there.
- Restrict who can view logs, `exec` into Pods, attach debug containers, or read crash dumps.

### 7.3. RBAC and Namespace Boundaries

Secret RBAC should follow least privilege:

- Grant `get` only on specific named Secrets if an application/operator truly calls the Kubernetes API to read Secrets.
- Avoid namespace-wide `list`/`watch` on Secrets unless needed; these permissions can expose many objects.
- Never grant `cluster-admin` to a controller that only needs to sync a single Secret type.
- Separate namespaces/teams and ServiceAccounts per system; audit who holds `create/update` Pod and `pods/exec` permissions.

**Important:** anyone permitted to create Pods in a namespace can craft a Pod referencing and mounting a Secret in that namespace and read its values through the Pod, even without direct RBAC `get secret` permission. Therefore, never inspect only Roles/ClusterRoles for Secret read access: also evaluate workload creation rights, admission policies, and tenant trust boundaries.

### 7.4. Keeping Secrets Out of Manifests, Logs, and Pipelines

Common leak locations:

| Location | Risk | Mitigation |
| --- | --- | --- |
| Plaintext Git repository | Data persists in commit history/forks | Never commit real secrets; use encrypted manifests or external sources |
| `stringData` in client-side apply | `last-applied` annotations or CI artifacts may hold plaintext | Use verified secure deployment workflows |
| Shell command history | `--from-literal` and password flags | Use protected input files / secret managers, minimize shell logging |
| Pod logs / debug endpoints | Printing environment, exceptions, or config | Redaction, never log secrets, restrict log read permissions |
| CI/CD stdout and artifacts | Tool arguments, diffs, kubeconfigs, decoded results | Masking, runner isolation, artifact retention, auditing |
| Container images/layers | Baking keys into Dockerfile/`ENV` and image history | Never bake secrets into images; use BuildKit secret mounts properly |
| Secrets mounted to too many Pods | Expands blast radius upon compromise | Split Secrets by function; mount only required keys |

If real credentials are ever found in commits or logs, **simply deleting the line from the manifest is not enough**. Treat the credential as compromised, rotate/revoke it, review audit logs, and address copies in history/storage per security procedures.

## 8. Secret Management Tools: Choosing by Responsibility Model

In GitOps/CI/CD operations, the real requirement is not "the fastest way to base64-encode" but **how secrets reach the cluster without leaking through source control, reviews, runners, and APIs**. Common models:

| Model | Value Source | What Kubernetes Receives | Strengths | Risks / Limitations |
| --- | --- | --- | --- | --- |
| Manual YAML `data`/`stringData` | Plaintext files or pipeline variables | Native Kubernetes Secret | Simple and clear for labs | Easily leaks in Git/CLI/logs; base64 is not secure |
| **SOPS** | Manifests encrypted with KMS/age/PGP | Secret decrypted during deployment | Can store **ciphertext** in Git and review structure | Must protect decryption keys and CI/controller rights; avoid plaintext artifacts/logs |
| **Sealed Secrets** | `SealedSecret` encrypted with controller public key | Controller decrypts and creates native Secret | Git holds ciphertext scoped to controller/namespace | Must back up/rotate controller keys; does not replace native Secret security |
| **External Secrets Operator (ESO)** | External store such as cloud secret manager or Vault | Controller syncs into native Secret | Decouples values from Git, central management, refresh support | Requires CRDs/controller, provider auth, and securing Secrets in etcd after sync |
| **Secrets Store CSI Driver** | External secret store via node provider | Mounts data as Pod files; optional sync to native Secret | Pods can use external data without creating Secret objects in some setups | Depends on driver/provider/node and rotation settings; syncing native Secrets reintroduces API/etcd scope |
| **App calls Vault/cloud API directly** | Secret manager accessed directly | App receives data at runtime | Enables short-lived/dynamic credentials and central policy | App must handle auth, caching, expiry/retries, networking, and rotation |

No tool eliminates every risk automatically. For example, ESO avoids putting passwords in Git, yet once synced into a native Secret, read permissions and encryption at rest **still require controls**. CSI mounting from an external store can avoid creating native Secrets, yet a process on the node or container with file read access can still extract the credential.

### 8.1. SOPS: Encrypting Before Committing

Conceptual model:

~~~mermaid
flowchart LR
    EDIT["Secret manifest in protected environment"] --> ENC["SOPS + KMS/age: encrypt"]
    ENC --> GIT["Git: ciphertext only"]
    GIT --> CTRL["CI/GitOps controller authorized to decrypt"]
    CTRL --> K8S["Kubernetes Secret"]
    K8S --> POD["Pod consumes Secret"]
~~~

Principles:

1. Define which humans and controllers can decrypt; manage KMS/age keys per policy.
2. Ensure CI/GitOps never prints plaintext into diffs/logs/artifacts.
3. Restrict Git repository read access; review key/recipient changes, not only values.
4. Maintain key recovery backups and a rotation plan when team members change.
5. Verify GitOps reconciliation creates Secrets in the right namespace/type without leaving plaintext in metadata.

SOPS **does not rotate database passwords** when an encrypted file updates; it protects manifest storage and delivery. Source rotation still has to happen separately.

### 8.2. Sealed Secrets: Controller-Scoped Ciphertext

Sealed Secrets typically stores a `SealedSecret` Custom Resource in Git. The controller holds the private key to decrypt it and create a native Secret. Ciphertext can be bound to a namespace/Secret name depending on scope; renaming or moving namespaces may require re-sealing based on the configured scope.

**Never lose the controller's private key without a recovery plan:** older sealed ciphertexts cannot be decrypted on a new cluster without it. Nor does public-key encryption mean ciphertext can be broadcast everywhere without scope and access rules.

### 8.3. External Secrets Operator: Syncing from Secret Managers

ESO commonly uses resources like `SecretStore`/`ClusterSecretStore` and `ExternalSecret` to define how values are fetched from an external secret provider and written to a native Secret in a namespace.

Pattern flow:

~~~text
Cloud Secret Manager / Vault
        ↓ (workload identity / token / IAM)
External Secrets Operator
        ↓ (periodic reconciliation per config)
Kubernetes Secret team-a/app-credentials
        ↓
Deployment mounts Secret or env
~~~

Benefits: rotate secrets at the source, centralized access control, provider auditing. You must evaluate refresh intervals, behavior when the provider is unreachable, controller permissions, multi-tenancy, `deletionPolicy`/ownership, and recovery plans. Synced Secrets are still native Kubernetes Secrets and require RBAC and encryption at rest.

### 8.4. Secrets Store CSI Driver: Mounting from Providers

The CSI driver can mount data from an external store into Pods as files, depending on the provider and `SecretProviderClass`. Some setups allow **syncing into a Kubernetes Secret** if supported by the feature/provider, yet you should never assume every mount creates a Secret object or that every source rotates instantaneously.

When choosing this model:

- Identify the Pod/node identity used to authenticate with the provider.
- Verify mount lifecycle, refresh/rotation, and behavior if the provider or CSI node plugin fails.
- Ensure the app reloads when files change, or apply controlled rollouts.
- Evaluate restrictions on `exec`/host access and node-level data protection.

## 9. GitOps, CI/CD, and Secure Secret Rotation Workflows

A Kubernetes pipeline typically manages Deployments/Services/Secrets via GitOps. However, **Secret values must not be reviewed and stored like ordinary plaintext configuration**.

### 9.1. Recommended Workflow for High-Sensitivity Credentials

1. **Identify the secret source owner:** DBA, security, cloud secret manager, or token issuer. Define TTL, authorized consumers, and rotation schedule.
2. **Classify delivery method:** native Secret from encrypted manifest, external store sync, CSI mount, or direct app fetch.
3. **Create dedicated namespaces and ServiceAccounts:** assign scoped RBAC and cloud IAM; audit who has Pod creation, `exec`, and log permissions.
4. **Keep values out of images/Git/logs:** pipelines hold only ciphertext or appropriate references/identities.
5. **Ensure versioning/rotation:** update source, verify sync, confirm Pods receive it and apps reload; roll out via rolling update if needed.
6. **Monitor failures:** `CreateContainerConfigError`, `FailedMount`, `ImagePullBackOff`, expired credentials, external DB/API 401/403 responses.
7. **Revoke old credentials at the right time:** only after all consumers have switched over or the planned overlap window ends.
8. **Audit and incident response:** redact logs, alert on anomalous access, and have an immediate revocation runbook for leaks.

### 9.2. Newly Updated Secrets Do Not Restart Deployments Automatically

When a Secret value changes:

- A Deployment's `spec.template` **does not change merely because Secret data changed**.
- Running Pods continue holding their old environment variables.
- Secret volumes update eventually, yet apps may need to reload.
- To make new Pods pick up rotated env secrets, introduce a Pod template change or use a controller supporting controlled restarts/reconciliation.

Example on a Deployment in a test environment:

~~~bash
kubectl -n <NAMESPACE> rollout restart deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

`rollout restart` **should not be a blind reflex in production**: it replaces Pods and can cause disruption if readiness, availability, or capacity is insufficient. For stateful systems, understand active connections and replacement ordering before restarting.

### 9.3. When a System Uses Both Secrets and ConfigMaps

ConfigMaps can hold endpoints, timeouts, or non-sensitive feature flags; Secrets hold credentials. A Pod may use both, while tracking rotation distinctly: both env-injected configs and env-injected secrets normally require container recreation to update inside the process. Organizations may place a configuration checksum annotation on the Pod template to trigger rollouts; **never place plaintext secrets into annotations** for checksums or debugging.

## 10. Hands-On Lab: `data`, `stringData`, and Updating Secrets in Pods

This lab uses only dummy values, creates no real API tokens, and requires neither external secret managers nor node admin privileges. You need a test cluster with `kubectl`, permissions to create namespaces/Secrets/Deployments, and nodes able to pull BusyBox.

### 10.1. Create a Test Namespace

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace secret-lab
~~~

Ensure kubeconfig points to the right **test cluster** before proceeding. Creation and deletion steps are strictly confined to the `secret-lab` namespace.

### 10.2. Create a Secret Containing Both `data` and `stringData`

Save `demo-credentials.yaml` (dummy data only):

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-credentials
  namespace: secret-lab
  labels:
    app: secret-reader-demo
type: Opaque
data:
  username: ZGVtby11c2Vy
stringData:
  token: demo-v1
~~~

`username` decodes to `demo-user`; `token` is declared as a string and the API server converts it into `data.token` when stored.

~~~bash
# Using create in the lab namespace avoids needing to demonstrate
# client-side apply / last-applied annotations with stringData.
kubectl -n secret-lab create -f demo-credentials.yaml
kubectl -n secret-lab get secret demo-credentials
kubectl -n secret-lab describe secret demo-credentials
~~~

Check the Secret name and type without printing data:

~~~bash
kubectl -n secret-lab get secret demo-credentials \
  -o custom-columns='NAME:.metadata.name,TYPE:.type'
~~~

**Note:** do not add a `.data` column to `custom-columns` on real Secrets, as it displays encoded values rather than only key names. To inspect key names and sizes on real systems, prefer `kubectl describe secret`.

To verify base64 encoding locally in the lab on a Unix machine with `base64`:

~~~bash
# Demo-value Secret only; this command prints decoded plaintext.
kubectl -n secret-lab get secret demo-credentials \
  -o jsonpath='{.data.username}' | base64 --decode
~~~

The output is `demo-user`. For real Secrets, do not decode and print values to terminals or logs just to verify "it was created"; use non-disclosing checksum/health/reload checks.

### 10.3. Create a Deployment Consuming the Secret Both Ways

Save `secret-reader.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-reader
  namespace: secret-lab
  labels:
    app: secret-reader-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-reader-demo
  template:
    metadata:
      labels:
        app: secret-reader-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: reader
          image: docker.io/library/busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c", "while true; do sleep 300; done"]
          env:
            - name: API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: demo-credentials
                  key: token
          volumeMounts:
            - name: credentials
              mountPath: /etc/credentials
              readOnly: true
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
      volumes:
        - name: credentials
          secret:
            secretName: demo-credentials
            items:
              - key: token
                path: token
~~~

Deploy and wait:

~~~bash
kubectl -n secret-lab create -f secret-reader.yaml
kubectl -n secret-lab rollout status deployment/secret-reader --timeout=180s
kubectl -n secret-lab get pods -l app=secret-reader-demo -o wide
~~~

Once running, the Pod holds an **env snapshot `API_TOKEN`** and a **Secret volume file `/etc/credentials/token`**. The dummy container simply sleeps without printing credentials to stdout.

### 10.4. Verify Initial Values Without Printing the Token

The following commands return test status text only, **without printing the full environment**:

~~~bash
kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$API_TOKEN" = "demo-v1" && echo "env-v1-ok"'

kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$(cat /etc/credentials/token)" = "demo-v1" && echo "file-v1-ok"'
~~~

If both checks succeed, you will see `env-v1-ok` and `file-v1-ok`. They check **known dummy values** for illustration only; in real systems, never embed credentials into shell comparisons or logs.

### 10.5. Update the Secret and Observe env vs. File Behavior

Patch only the lab Secret with a dummy value:

~~~bash
kubectl -n secret-lab patch secret demo-credentials --type=merge \
  -p '{"stringData":{"token":"demo-v2"}}'
~~~

At this point:

- The Secret object in the API has the new `token` value.
- **The running process** still has `API_TOKEN=demo-v1` from container creation.
- The file at `/etc/credentials/token` **will eventually be updated by kubelet** to `demo-v2` through projection/sync; this can take a little time.

Verify the env snapshot remains unchanged:

~~~bash
kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$API_TOKEN" = "demo-v1" && echo "env-still-v1"'
~~~

After kubelet updates the volume, check the file:

~~~bash
kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$(cat /etc/credentials/token)" = "demo-v2" && echo "file-updated-v2"'
~~~

If `file-updated-v2` does not appear yet, check Pod status and mount permissions and retry once projection converges; do not declare the update failed immediately after patching. This lab **does not use `subPath`**, because `subPath` mounts do not receive automatic Secret updates.

### 10.6. Recreate the Pod via Rollout so env Reads the New Secret

~~~bash
kubectl -n secret-lab rollout restart deployment/secret-reader
kubectl -n secret-lab rollout status deployment/secret-reader --timeout=180s
kubectl -n secret-lab exec deployment/secret-reader -- \
  sh -c 'test "$API_TOKEN" = "demo-v2" && echo "env-updated-v2"'
~~~

After the rollout, the new container receives an env snapshot from the updated Secret. This confirms **changing a Secret does not change running process environments**, and a controlled rollout is one way for new containers to obtain updated credentials.

### 10.7. Observing Missing Secret Reference Errors (Optional)

In a lab cluster, you can create a Pod that **cannot start** because `secretKeyRef.name` points to a nonexistent Secret. Use `kubectl describe pod` and Events to analyze errors like `CreateContainerConfigError` rather than looking only at `STATUS`. This lesson does not require creating that failing resource; if you test it, do so only in the lab namespace and clean up the Pod afterward.

### 10.8. Clean Up the Lab

After confirming the namespace is dedicated solely to this practice lab and holds no real data:

~~~bash
kubectl delete namespace secret-lab
~~~

This deletes **all namespaced resources** inside the namespace, including the Secret and Deployment. Never run this on a shared or production namespace. If you stored demo manifests locally on an administrative machine, dispose of them per lab policy; for real data, follow security revocation procedures rather than manually deleting objects and assuming credentials are revoked.

## 11. Troubleshooting: Secret Exists, Yet the App Still Fails

Do not conclude from `kubectl get secret` returning an object that the application has valid, working credentials. Distinguish between the API, kubelet, files/env, and the target system:

~~~bash
# Metadata-only commands; do not attempt to decode credentials.
kubectl config current-context
kubectl -n <NAMESPACE> get secret
kubectl -n <NAMESPACE> describe secret <SECRET_NAME>
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| `CreateContainerConfigError` | Required Secret/key does not exist, wrong namespace/name/key reference | Inspect PodSpec, namespace, Secret metadata, Events |
| `FailedMount` | Secret volume missing, key in `items` missing, kubelet cannot fetch Secret | `describe pod`, volume spec, Events, and node/kubelet health |
| Pod runs but env var holds old value | Env captured at container creation; Secret rotated afterward | Check Pod age/revision; perform controlled rollout |
| Secret file unchanged after patch | Kubelet projection/sync delay; app only read once | Verify sync; reload app if needed |
| Secret volume permanently keeps old value | `subPath` used or Secret is `immutable`; Pod not recreated | Change mount type or rotation workflow |
| Pod has file yet app reports `Permission denied` | UID/GID permissions, mount/`defaultMode`, filesystem/`securityContext` | Check process user, permissions, and Pod security config |
| `ImagePullBackOff` on private registry | Wrong `imagePullSecrets` type, expired credential, denied pull, node network/TLS | Check registry credentials in right namespace, node→registry path, Events |
| TLS still serves old certificate | Ingress/app has not reloaded file; Secret updated but controller caches | Check certificate expiry, controller logs, rotation/reload runbook |
| Secret created from file has unexpected key name | `--from-file` uses filename as key when no key is specified | Check key names via `describe secret` |
| Base64 encoding error | `data` value is not valid base64; accidental newline/whitespace copy | Provide clean byte input, inspect API validation, avoid hand-editing real credentials |
| Cannot create/edit Secret | Denied by RBAC/admission/namespace policy | Run appropriate `kubectl auth can-i create/get/patch secrets -n ...` |
| GitOps keeps overwriting patched Secret | Secret is managed by a controller from another source | Update the secret manager/encrypted manifest at source; avoid manual drift |
| Secret missing after switching namespaces | Secrets are namespace-scoped resources | Provision appropriate Secret in new namespace; do not reference cross-namespace |
| Secret exists yet backend API returns 401 | Wrong/revoked token, insufficient scope, or app still uses old version | Cross-check provider audit logs, app health, and rotation timeline |

### 11.1. Layered Investigation Workflow

1. **Context/namespace:** confirm the right cluster, Pod, and namespace.
2. **Secret metadata:** object exists, correct type, expected keys, not blocked by `immutable`.
3. **PodSpec:** `env.valueFrom`, `envFrom`, `volumes.secret`, or `imagePullSecrets` reference the right names/keys.
4. **Kubelet/Pod Events:** separate missing Secrets, mount failures, image pull failures, and application crashes.
5. **Runtime data:** whether the app uses an env snapshot or files, and whether it reloads; avoid printing plaintext.
6. **Secret source:** whether the secret manager rotated it and whether the credential is valid with the right scopes.
7. **Owning controller:** whether GitOps/ESO/CSI is syncing or overwriting the Secret.
8. **Safe recovery:** fix at the source, verify sync, roll out if needed, and confirm application operation.

### 11.2. Verifying RBAC Permissions

~~~bash
kubectl auth can-i get secrets -n <NAMESPACE>
kubectl auth can-i list secrets -n <NAMESPACE>
kubectl auth can-i create pods -n <NAMESPACE>
kubectl auth can-i create pods/exec -n <NAMESPACE>
~~~

`can-i` checks evaluate capabilities for the current identity; they do not replace reviewing RoleBindings/ClusterRoleBindings, admission policies, and trust boundaries. In multi-tenant environments, Pod creation and `exec` permissions can provide indirect paths to read Secrets.

## 12. Scenarios for Choosing the Right Tool

### Scenario A: Local Lab with Dummy Tokens Only

**Choice:** `stringData` in manifests for illustration, or `kubectl create secret generic --from-literal` with **dummy data**.  
**Why:** Learn syntax and Pod delivery paths without installing operators.  
**Do not:** Use production passwords, commit real credentials, or treat base64 as encryption.

### Scenario B: CI/CD Managing Multi-Cluster Apps via GitOps

**Choice:** SOPS or Sealed Secrets per organizational policy, or ESO from a central store.  
**Why:** Git should hold reviewable configuration without plaintext credentials.  
**Trade-offs:** Must govern decryption keys, CI/controller permissions, namespace scoping, rotation, and recovery if controllers/KMS fail.

### Scenario C: Secrets Requiring Daily Rotation

**Choice:** Secret manager with lifecycle/rotation, ESO sync, or CSI/provider support; apps designed to reload or roll out cleanly.  
**Why:** Operators should not manually patch dozens of Secrets every day.  
**Trade-offs:** Account for propagation delays, overlap of old credentials, and dependency stability; env-based apps still need recreation to pick up new values.

### Scenario D: Pods Pulling Images from a Private Registry

**Choice:** `kubernetes.io/dockerconfigjson` via `imagePullSecrets`, or an appropriate node credential provider/identity.  
**Why:** Authentication is needed by node/runtime **before the app runs**.  
**Trade-offs:** Secret must match namespace/registry, node networking/TLS must work, and tokens must remain valid.

### Scenario E: Minimizing Secret Footprint in etcd

**Choice:** Consider CSI external mounts or direct app fetch from a secret manager instead of syncing native Secrets, if availability, latency, and policy allow.  
**Why:** Avoids creating an extra copy of secret data inside Kubernetes API/etcd in certain setups.  
**Trade-offs:** Data still exists on nodes/runtime, and provider/network/identity becomes a startup or rotation dependency; volumes, logs, and `exec` rights still require protection.

### Scenario F: Critical Secrets Must Be Immutable per Release

**Choice:** Versioned Secret names with `immutable: true`, updating Pod templates via pipeline to reference the new Secret version.  
**Why:** Prevents accidental edits and simplifies revision traceability.  
**Trade-offs:** Must manage retention and cleanup of old Secrets, ensure Pods roll out, and avoid garbage-collecting Secrets still used by older Pods.

## 13. Production Operations Checklist

- **Source and identity:** Who issues credentials, who can read/rotate them, what is the app identity, and when do they expire?
- **Manifests:** Secrets have the right namespace/type/keys; no plaintext or base64 of real secrets in unprotected Git.
- **Storage:** Cluster has appropriate encryption at rest enabled; etcd backups and node access are protected.
- **RBAC:** Least privilege on `get/list/watch secrets`, Pod creation, `pods/exec`, logs, and GitOps/controller permissions.
- **Workload:** Mount only required keys, disable ServiceAccount token automount if unused, minimize env/log leak risks.
- **Rotation:** Distinguish env snapshots, projected volumes, `subPath`, `immutable`, and app reload capabilities.
- **Registry:** `imagePullSecrets` kept separate from app credentials; nodes can pull expected images/digests.
- **Pipeline:** Credentials never appear in command history, CI output, `last-applied` annotations, debug artifacts, or container images.
- **External tools:** SOPS/Sealed Secrets/ESO/CSI deployed at supported versions with availability policies; keys/identities backed up and rotated.
- **Telemetry:** Alerts configured for expiring credentials, sync errors, mount failures, 401/403 auth errors, and abnormal rollouts.
- **Recovery:** Runbook tested for revoking/rotating upon leaks, rehearsed with test data, with audit trails verified.

## 14. Self-Check Questions

**1. Why is base64 `data.password` still unsafe to commit to Git?**  
Because base64 can be decoded directly without protecting confidentiality; anyone reading Git/manifests recovers the plaintext.

**2. Is `stringData` stored as plaintext in the API after Secret creation?**  
`stringData` is write-only; the API converts those strings into bytes in `data`. However, the source manifest or logs transmitting plaintext can still expose it.

**3. When the same key appears in both `data` and `stringData`, which value wins?**  
The value from `stringData` overrides the corresponding `data` entry during storage.

**4. Why can `stringData` cause trouble with server-side apply?**  
Because it is converted into `data` and does not remain as a persisted field, making SSA field ownership and reconciliation awkward.

**5. Can a Secret be referenced directly across namespaces via `secretKeyRef`?**  
No. Secrets are namespaced resources; a Pod must reference Secrets in its own namespace.

**6. Does creating a Secret with `kubectl create secret generic --from-file` guarantee the source file is safe?**  
No. The source file still requires permissions, lifecycle management, backup protection, and revocation handling; it only avoids inline CLI typing/manual base64.

**7. When a Secret is updated, do environment variables of running containers change?**  
They do not change automatically inside running processes. Usually containers/Pods must be recreated or the Deployment rolled out.

**8. Do Secrets mounted via volumes receive updates?**  
Standard Secret volumes are eventually updated by kubelet through its sync loop; **mounts using `subPath` do not auto-update**.

**9. Do `imagePullSecrets` automatically become environment variables inside a Pod?**  
No. They serve registry authentication for kubelet/runtime during image pulls, separate from app credentials in env/volumes.

**10. Does ESO syncing external secrets into native Secrets eliminate the need for RBAC and encryption at rest?**  
No. Native Secrets still exist in the Kubernetes API/etcd and can be read if permissions are overly broad.

**11. Why can someone with Pod creation permission indirectly read Secrets without direct `get secret` access?**  
They can create a Pod mounting a Secret in the same namespace and access the data via the Pod, subject to `exec`/log permissions and admission policies. Workload creation permissions must also be evaluated.

**12. Can you patch `data` on an `immutable: true` Secret to rotate it?**  
No. You must switch to a new Secret or plan a delete/recreate and Pod recreation workflow while accounting for availability.

**13. What happens if the Sealed Secrets controller's private key is lost?**  
Older sealed manifests can no longer be decrypted after losing the key; backup/restore and key rotation workflows are essential.

**14. Does `kubectl --dry-run=client` hide credential values from the terminal?**  
No. Dry-run only changes whether/how Kubernetes objects are persisted; it does not mask plaintext from command observers or outputs.

**15. What should you verify before running `rollout restart` to refresh env-based Secrets?**  
Verify the source Secret rotated, the app accepts the new credential, Deployment readiness/rolling update capacity is sufficient, and rollback/credential overlap is prepared.

## 15. Cheat Sheet and References

| Need | Field / Tool |
| --- | --- |
| Declare base64-encoded bytes | `Secret.data` |
| Declare plaintext string input | `Secret.stringData` |
| Secret data type | `Secret.type` |
| Prevent editing existing Secret data | `Secret.immutable` |
| Create Secret from YAML | `kubectl create -f <FILE>` |
| Create Secret from file | `kubectl create secret generic --from-file=...` |
| Create Secret from env-file | `kubectl create secret generic --from-env-file=...` |
| Create TLS Secret | `kubectl create secret tls --cert=... --key=...` |
| Create registry pull Secret | `kubernetes.io/dockerconfigjson` and `imagePullSecrets` |
| Consume one key in env | `env[].valueFrom.secretKeyRef` |
| Consume multiple keys in env | `envFrom[].secretRef` |
| Consume as file | `volumes[].secret` + `volumeMounts[]` |
| Rotate env-based secrets | Recreate Pods / roll out as needed |
| Keep plaintext Secrets out of Git | SOPS / Sealed Secrets or external secret manager |
| Sync external store → native Secret | External Secrets Operator |
| Mount out-of-cluster secrets into Pods | Secrets Store CSI Driver / compatible provider |
| View metadata without printing values | `kubectl describe secret <NAME>` |
| Diagnose failures | `kubectl describe pod`, Events, controller/provider logs |

Official and project documentation for version-specific syntax:

- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — `data`, `stringData`, Secret types, and security notes.
- [Managing Secrets using kubectl](https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-kubectl/) — creating from CLI/files and editing Secrets.
- [Managing Secrets using configuration files](https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-config-file/) — Secret manifests and value declarations.
- [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) — injecting Secrets into Pods.
- [Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — API/etcd data encryption.
- [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, permissions, and secret protection.
- [SOPS](https://github.com/getsops/sops) — configuration file encryption tool.
- [Sealed Secrets](https://github.com/bitnami-labs/sealed-secrets) — encrypting secrets for storage in Git.
- [External Secrets Operator](https://external-secrets.io/) — syncing external secret providers.
- [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — mounting secrets from external secret stores.

**Conclusion:** `data` and `stringData` are simply **two ways to supply bytes to a Kubernetes Secret**, not two levels of encryption. `data` uses base64; `stringData` accepts plaintext input and converts it into `data`; tools like SOPS, Sealed Secrets, ESO, and CSI help protect or decouple secret sources from manifest pipelines in different ways. Safe operations require combining **least privilege, encryption at rest, pipeline/Git protection, controlled rotation, application reload capability, and access monitoring**, rather than assuming that creating a Secret object solves security.

# Managing Configuration and Secrets for Kubernetes Workloads on Alibaba Cloud ACK

## 1. Context and Objectives

In the **Kubernetes Deployment and Operations** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, applications typically run as Deployments, StatefulSets, Jobs, or CronJobs on **Container Service for Kubernetes (ACK)**. A Spring Boot application may require an ApsaraDB RDS address, OSS bucket name, internal endpoints, timeouts, feature flags, and database passwords. Baking everything into the container image forces a rebuild on every config tweak; dumping everything into a ConfigMap risks exposing sensitive credentials.

Kubernetes separates configuration from container images using resources like **ConfigMap** and **Secret**, injecting values into Pods via **environment variables**, **files/volumes**, or secret-management integrations. Alibaba Cloud complements this operational model with **ACK**, **Resource Access Management (RAM)**, **Key Management Service (KMS)**, and Secrets Manager integrations depending on version, region, and product support.

Lesson objectives:

1. Classify data that belongs in images, ConfigMaps, Secrets, external secret managers, or business data stores.
2. Understand how ConfigMaps and Secrets are created, named, namespace-scoped, and referenced in Deployments/Pods.
3. Inject configuration via **env**, **envFrom**, **valueFrom**, **ConfigMap volumes**, **Secret volumes**, and **projected volumes**.
4. Explain configuration update behavior: why env vars do not auto-refresh, why volumes update with latency, and the **`subPath`** exception.
5. Protect Secrets using RBAC, cloud permissions, encryption at rest, key management, Pod/namespace boundaries, and log hygiene.
6. Design workflows for **secret rotation**, rollouts, verifying apps pick up new values, and rollbacks.
7. Compare native Kubernetes Secrets against syncing/mounting secrets from KMS or external secret stores when supported by ACK.
8. Operate config via CI/CD, Helm, Kustomize, or GitOps without committing plaintext secrets.
9. Diagnose Pod failures caused by missing keys, wrong namespaces, file permissions, app config issues, and expired tokens.
10. Practice with a Spring Boot workload connecting to a database/OSS using non-sensitive config and separated credentials.

**Scope:** YAML examples use standard stable Kubernetes APIs; ACK/KMS features, add-on names, integrations, quotas, and costs must be verified for your **ACK version, region, cluster type, and account** at deployment time. Examples contain no real credentials and are not drop-in production configs.

## 2. Why Separate Configuration from Images?

Images should package immutable **code, runtime, and dependencies**, while each deployment environment supplies environment-specific parameters.

| Data Category | Examples | Suitable Storage | Reason |
|---|---|---|---|
| Immutable build artifacts | JAR, libraries, non-sensitive defaults | Container image | Reproducible builds |
| Non-secret deployment config | Log level, timeouts, feature flags, internal endpoint names | ConfigMap or deployment config | Varies per environment |
| Authentication credentials | DB passwords, API keys, signing tokens, private keys | Secret or managed secret store | Requires strict read controls, rotation, and audit |
| Temporary cloud service credentials | OSS access via workload identity | RAM role / RRSA where supported | Eliminates long-lived AccessKeys |
| Business data | User profiles, orders, large tenant configs | Database / OSS / business service | Not static Pod configuration |
| Public certificates | CA bundles / public certificates | ConfigMap or managed trust store | Not all certificates are secrets |
| TLS private keys | TLS signing keys | TLS Secret or external secret manager | Key leakage causes severe compromise |

Separating config lets you promote **one immutable image digest** across dev, staging, and production while preventing staging from reading production credentials. Running the same image does not grant every environment the same permissions.

### 2.1. Questions to Ask Before Storing Any Value

- Who needs to read it: the app, operators, CI, nodes, or the entire namespace?
- If leaked, what could an attacker do?
- Does it need hot reloading, and can the app reload it?
- Does it have an expiry or rotation policy?
- Do its size and update frequency fit ConfigMap/Secret limits?
- What versioning, auditing, rollback, and approval rules apply?
- Can a RAM role/workload identity replace static tokens?

**Never put passwords in a ConfigMap just because it is convenient. Never abuse Secrets as a blob store for large files or application databases.**

## 3. ConfigMap and Secret Overview

**ConfigMaps** store key/value pairs for **non-sensitive** data—either single strings or full configuration file contents under a key.

**Secrets** share a similar API shape but are intended for sensitive data. Kubernetes supports multiple Secret types, such as **Opaque**, **`kubernetes.io/tls`**, and **`kubernetes.io/dockerconfigjson`**.

| Property | ConfigMap | Secret |
|---|---|---|
| Purpose | Non-secret configuration | Credentials, tokens, private keys |
| Scope | Namespaced | Namespaced |
| Data fields | `data`, `binaryData` | `data`, `stringData` (on write) |
| Format in `data` | UTF-8 strings | Base64-encoded in API YAML/JSON |
| Injectable as env vars? | Yes | Yes |
| Mountable as files? | Yes | Yes |
| Auto-updates env in running containers? | No | No |
| Volume receives updates? | With delay under supported setups | With delay under supported setups |
| Automatically encrypted strongly at rest? | No such guarantee | Not by default solely from being a Secret |
| Requires Kubernetes RBAC? | Yes | Especially strict |
| Recommended size | Small; typically max 1 MiB | Small; typically max 1 MiB |

### 3.1. Secret Does Not Automatically Mean Fully Protected

**`data`** in a Secret manifest uses **Base64**, not encryption. Anyone authorized to read the Secret value can easily decode it. Kubernetes Secrets require defense in depth:

- Kubernetes API access controls and **RBAC**.
- **Encryption at rest** in etcd when configured on the control plane/ACK.
- Transport security via TLS and node/kubelet identities.
- Strict Secret-access permissions for Pods and deployers.
- Keeping Secrets out of Git, with auditing, rotation, and revocation.
- Hardening process environments, memory, mounted files, and application logs.

Enabling control-plane encryption at rest **does not stop** an authorized Pod from reading its mounted Secret; encryption at rest protects a different threat layer.

### 3.2. Size Limits and Namespace Scope

ConfigMaps and Secrets are meant for small configs. Even with the ~**1 MiB per object** limit, avoid approaching the ceiling because frequent updates and watches strain API server, etcd, and node memory.

A ConfigMap in namespace **`team-a`** cannot be mounted by a Pod in **`team-b`**, and the same holds for Secrets. When multiple namespaces need shared config, manage distribution through governed pipelines rather than dumping shared Secrets into `default`.

## 4. ConfigMap Structure and Examples

A simple ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-api-settings
  namespace: shop-lab
  labels:
    app: shop-api
    managed-by: platform
data:
  LOG_LEVEL: "INFO"
  REQUEST_TIMEOUT_SECONDS: "10"
  FEATURE_NEW_CHECKOUT: "false"
  OSS_BUCKET_NAME: "shop-assets-sandbox"
~~~

Values under **`data`** are strings. Never leave booleans or numbers unquoted expecting Kubernetes to preserve native types; inside container env vars, everything arrives as a **string** that the app must parse cleanly.

### 4.1. Storing File-Style Configuration

One ConfigMap key can hold an entire YAML file:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-spring-config
  namespace: shop-lab
data:
  application.yaml: |
    server:
      port: 8080
      shutdown: graceful
    spring:
      datasource:
        url: jdbc:mysql://db.example.internal:3306/shop
    logging:
      level:
        root: INFO
    shop:
      feature:
        checkout-v2: false
      external:
        request-timeout: 10s
~~~

The database URL above is a **placeholder**, not a real ApsaraDB RDS endpoint. If internal infrastructure hostnames are considered sensitive under your policies, guard access appropriately. **Usernames/passwords** are intentionally excluded from this ConfigMap.

When mounted at **`/etc/shop/config`**, the **`application.yaml`** key becomes **`/etc/shop/config/application.yaml`**, which Spring Boot can be configured to read.

### 4.2. Key Naming Considerations

- Keys in **`data`** often become filenames; follow valid Kubernetes key rules.
- With **`envFrom`**, keys invalid as environment variable names are skipped (or emit warning Events depending on version).
- Dotted filenames like **`application.yaml`** work well for volume mounts, but should not be blindly fed through `envFrom` as env var names.
- Keep uppercase underscore-separated keys for env vars distinct from dotted YAML/JSON filenames.

## 5. Creating, Inspecting, and Updating ConfigMaps

The commands below target a **sandbox namespace**; never run them on production without approval.

~~~bash
# Ensure the test namespace has appropriate admin permissions
kubectl create namespace shop-lab

# List ConfigMaps in the namespace
kubectl -n shop-lab get configmaps

# After applying an operations-approved manifest:
kubectl -n shop-lab get configmap shop-api-settings
kubectl -n shop-lab describe configmap shop-api-settings
~~~

In real deployments, store **non-secret** ConfigMap manifests in Git and deploy via **`kubectl apply -f`**, Helm, Kustomize, or GitOps:

~~~bash
# Assumes the file was generated by a config pipeline without secrets.
kubectl apply -f shop-api-configmap.yaml
kubectl -n shop-lab get configmap shop-spring-config
~~~

### 5.1. Creating from Files via CLI

~~~bash
# Syntax reference only; application.yaml must contain no passwords or tokens.
kubectl -n shop-lab create configmap shop-spring-config \
  --from-file=application.yaml=./application.yaml
~~~

`create` fails if the ConfigMap already exists—handle that cleanly rather than deleting live ConfigMaps. With GitOps, prefer declarative manifests with controlled reconciliation.

### 5.2. `binaryData` Is Not a Secret

ConfigMaps support **`binaryData`** for Base64-encoded binary payloads in the API. Never mistake it for encryption: anyone with ConfigMap read rights can decode it. Use Secrets or a dedicated secret store for private keys or credentials.

## 6. Secret: Types and Lifecycle

Common Kubernetes Secret types:

| Secret Type | Purpose | Notes |
|---|---|---|
| **Opaque** | DB passwords, API tokens, app keys | General-purpose arbitrary key/value secrets |
| **`kubernetes.io/tls`** | TLS certificate and private key | Keys `tls.crt`, `tls.key`; manage rotation |
| **`kubernetes.io/dockerconfigjson`** | Private registry image pulls | Referenced via `imagePullSecrets`; not for app DB passwords |
| **`kubernetes.io/basic-auth`** | Basic username/password | Standardized key names |
| **`kubernetes.io/ssh-auth`** | SSH private key | Needs special protection and minimal usage |
| **`bootstrap.kubernetes.io/token`** | Cluster bootstrap tokens | Not for general application credentials |

Modern **ServiceAccount tokens** are usually issued as **projected, time-bound tokens** via the TokenRequest API. Avoid manually creating legacy **`kubernetes.io/service-account-token`** Secrets for every Pod.

### 6.1. `data` vs. `stringData`

Illustrative Secret with placeholder values:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: shop-db-credentials-demo
  namespace: shop-lab
type: Opaque
stringData:
  username: "DEMO_USER_NOT_FOR_PRODUCTION"
  password: "REPLACE_FROM_APPROVED_SECRET_SOURCE"
~~~

**Warning:** This manifest is purely illustrative. **Never commit plaintext production secrets** to Git, tickets, logs, or docs. The **`stringData`** field is converted into **`data`** by the API server on ingestion and is not returned verbatim on reads. **`stringData`** also has caveats with server-side apply; check Kubernetes docs if using SSA.

In **`data`**, values are Base64-encoded. Never assume Base64 hides passwords from anyone reading manifests or logs.

### 6.2. How Should Secrets Be Created in Real Systems?

Options depending on sensitivity and platform support:

1. Secrets synced by an **external secret management controller** from an out-of-cluster vault.
2. Mounting secrets directly via **CSI Secrets Store** or supported integrations to avoid long-lived copies in the Kubernetes API.
3. CI/CD fetching secrets from an approved vault and creating/updating Kubernetes Secrets securely without logging plaintext or committing to Git.
4. Platform-provisioned Secrets with tightly scoped RBAC and rotation schedules.

An anti-pattern to avoid in production:

~~~text
kubectl create secret generic shop-db --from-literal=password=REAL_PASSWORD
~~~

This leaks values into shell history, process arguments, and CI logs—listed here strictly as an **anti-pattern**. Deliver credentials via approved secret managers or workload identities.

## 7. Injecting ConfigMaps/Secrets into Pods via Environment Variables

Convenient when applications accept env-based configuration.

### 7.1. One Env Var per Key

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api-env-demo
  namespace: shop-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api-env-demo
  template:
    metadata:
      labels:
        app: shop-api-env-demo
    spec:
      containers:
        - name: api
          image: registry.example.invalid/learning/shop-api:v1
          env:
            - name: APP_LOG_LEVEL
              valueFrom:
                configMapKeyRef:
                  name: shop-api-settings
                  key: LOG_LEVEL
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: password
~~~

Image domain, resource names, and passwords are **placeholders**; this manifest will not run without provisioning valid resources, a real image, and cluster prerequisites.

### 7.2. `envFrom` for Importing Multiple Keys

~~~yaml
envFrom:
  - configMapRef:
      name: shop-api-settings
  - secretRef:
      name: shop-runtime-flags
~~~

Valid keys become container environment variables. When using `envFrom`, guard against **key collisions**: source ordering and explicit `env` entries follow Kubernetes precedence rules, so verify the resulting PodSpec and live behavior rather than guessing. Importing an entire Secret via `envFrom` may also expose keys the container does not need.

**Prefer `secretKeyRef` for individual required keys** to minimize exposure and simplify audits.

### 7.3. `optional` Does Not Replace Governance

You can set **`optional: true`** on key/ConfigMap/Secret references when missing config is genuinely safe to ignore. Never mark mandatory passwords `optional: true`: the app could boot with insecure defaults or fail later under live traffic.

## 8. Does Editing a ConfigMap/Secret Automatically Update Env Vars?

**No.** Container environment variables are fixed at process creation. Editing a ConfigMap or Secret in the Kubernetes API **does not automatically refresh** env vars inside already-running containers.

Example:

~~~text
10:00  ConfigMap LOG_LEVEL=INFO
10:05  Pod A starts, receives APP_LOG_LEVEL=INFO
10:10  ConfigMap updated to LOG_LEVEL=DEBUG
10:11  Pod A still sees APP_LOG_LEVEL=INFO
10:15  New Pod B starts, receives APP_LOG_LEVEL=DEBUG if referenced properly
~~~

For an application to read new env vars, you must **recreate containers/Pods**, typically via a Deployment rollout.

### 8.1. Rollout Restart

~~~bash
# Run only after assessing rollout impact and verifying write permissions
kubectl -n shop-lab rollout restart deployment/shop-api-env-demo
kubectl -n shop-lab rollout status deployment/shop-api-env-demo --timeout=180s
~~~

Run these only on a **verified cluster and namespace**, never blindly against shared production. If a new database secret hasn't been activated yet, restarting every Pod can sever DB access; stage rotation steps first.

### 8.2. Never Rely on Accidental Restarts

If config/secrets change without rolling Pods, two Pods in the same Deployment run with diverging settings. A subsequent node replacement gives new Pods the new config while older Pods keep stale config, creating hard-to-reproduce bugs.

Define clearly **who/what triggers rollouts when config changes** and what verification gates apply.

## 9. Mounting ConfigMaps and Secrets as Files

Volume mounts fit applications reading config files like **`application.yaml`**, truststores, TLS certificates, or file-based secrets.

### 9.1. ConfigMap Volume

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api-config-file
  namespace: shop-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api-config-file
  template:
    metadata:
      labels:
        app: shop-api-config-file
    spec:
      containers:
        - name: api
          image: registry.example.invalid/learning/shop-api:v1
          volumeMounts:
            - name: app-config
              mountPath: /etc/shop/config
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: shop-spring-config
~~~

Once mounted, the container sees **`/etc/shop/config/application.yaml`**. The application must still be pointed at that path; Kubernetes does not force Spring Boot to load arbitrary files without configuration.

### 9.2. Secret Volume

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-volume-demo
  namespace: shop-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/learning/shop-api:v1
      volumeMounts:
        - name: db-secret
          mountPath: /run/app-secrets
          readOnly: true
  volumes:
    - name: db-secret
      secret:
        secretName: shop-db-credentials
        defaultMode: 288
~~~

Here **`defaultMode: 288`** is the decimal representation of Unix mode **`0440`**. This is an illustrative choice; verify container UID/GID ownership so the process **can actually read the file** without granting overly broad permissions. A `readOnly` mount does not prevent another container in the same Pod from reading the Secret if it also mounts that volume.

### 9.3. Mounting Only Allowed Keys

Use **`items`** to select specific keys and filenames:

~~~yaml
volumes:
  - name: db-secret
    secret:
      secretName: shop-db-credentials
      items:
        - key: password
          path: db-password
~~~

Only the selected key appears inside the volume. If a required key is missing, the mount fails; use **`optional`** only when the app explicitly handles missing files.

## 10. Feeding Secrets into Spring Boot Configuration

Spring Boot supports env vars, config files, and config trees. Pick **one testable configuration contract** rather than scattering duplicate keys across multiple overlapping sources.

### 10.1. Common Pattern Using Env Vars for Passwords

For example, Spring Boot receives:

~~~text
SPRING_DATASOURCE_URL=jdbc:mysql://db.example.internal:3306/shop
SPRING_DATASOURCE_USERNAME=<from-secretKeyRef>
SPRING_DATASOURCE_PASSWORD=<from-secretKeyRef>
~~~

The DB URL can come from a ConfigMap, with username/password from a Secret. The drawback is that env values **never change inside a running process**, so rotation requires rolling/restarting Pods and verifying new DB connections.

### 10.2. Config Tree from a Secret Volume

On Spring Boot versions supporting **`configtree`**, mount a Secret where each key is a property name and import the directory:

~~~yaml
# Container snippet inside an existing Deployment
env:
  - name: SPRING_CONFIG_IMPORT
    value: "optional:configtree:/run/app-secrets/"
volumeMounts:
  - name: db-secret
    mountPath: /run/app-secrets
    readOnly: true
volumes:
  - name: db-secret
    secret:
      secretName: shop-spring-db-secret
~~~

The corresponding Secret contains keys named **`spring.datasource.username`** and **`spring.datasource.password`**. Check your Spring Boot version docs for import syntax and precedence. Note that updating the Secret file **does not automatically make a DataSource/JDBC pool reconnect with the new password**: apps often read datasource credentials once at startup.

### 10.3. Pros and Cons: Env vs. File-Mounted Secrets

| Criterion | Env Secret | File-Mounted Secret |
|---|---|---|
| Framework compatibility | High | App must support file paths or `configtree` |
| Auto-updates in running process | No | File updates, yet app must reload it |
| Exposure via crash dumps / env inspection | Possible | Different exposure risks via filesystem/debug |
| Key filtering | Via `secretKeyRef` | Via `items` |
| Unix file permissions | Not applicable | Requires `defaultMode`/ownership/`fsGroup` |
| App reload capability | Typically needs restart | Can reload if app implements file watching |
| Stale secret lingering in memory | May persist until process exits | Can also persist in app/caches |
| Multi-line keys/certificates | Awkward escaping | Usually cleaner |

Never claim volume mounts are universally safer: a compromised Pod can read any Secret it has access to, whether injected via env or file.

## 11. Volume Updates, Kubelet Sync, and the `subPath` Exception

For standard ConfigMap/Secret directory mounts, Kubernetes **can propagate updates to mounted files** after the source changes, though **not instantaneously**. Kubelet receives changes via watch/cache and syncs the volume with a delay.

~~~mermaid
sequenceDiagram
    participant O as Platform/GitOps
    participant A as Kubernetes API
    participant K as Kubelet
    participant V as ConfigMap/Secret volume
    participant P as App process
    O->>A: Update ConfigMap or Secret
    A-->>K: Watch/cache notification
    K->>V: Sync volume files with delay
    P->>V: Re-read file if app supports reload
    V-->>P: Updated content
~~~

**Requirement:** The application must **actively reload files** or run a file-watch mechanism. If it reads config once on startup, updated files on disk will not change runtime behavior.

### 11.1. `subPath` Does Not Receive Automatic Updates

Example:

~~~yaml
volumeMounts:
  - name: app-config
    mountPath: /app/application.yaml
    subPath: application.yaml
    readOnly: true
~~~

**ConfigMaps or Secrets mounted with `subPath` do not receive automatic updates like normal directory mounts.** This is a common operational surprise: an operator updates a ConfigMap, yet the file inside the Pod stays unchanged. When dynamic reload is needed, mount a directory or trigger explicit Pod rollouts.

### 11.2. File Watchers Must Handle Atomic Symlink Swaps

Kubernetes updates projected volume files using atomic symlink swaps. A naive watcher tracking only the old inode may miss updates. Test reload behavior on your exact container runtime and library rather than assuming every `FileWatchService` behaves identically.

## 12. Projected Volumes and Multi-Source Configuration

**Projected volumes** combine multiple supported sources—such as ConfigMap, Secret, and Downward API—into a single mount point.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: projected-demo
  namespace: shop-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/learning/shop-api:v1
      volumeMounts:
        - name: runtime-data
          mountPath: /run/runtime-data
          readOnly: true
  volumes:
    - name: runtime-data
      projected:
        sources:
          - configMap:
              name: shop-api-settings
              items:
                - key: LOG_LEVEL
                  path: config/log-level
          - secret:
              name: shop-db-credentials
              items:
                - key: password
                  path: secrets/db-password
          - downwardAPI:
              items:
                - path: pod/name
                  fieldRef:
                    fieldPath: metadata.name
~~~

Projected volumes are handy for sidecars or apps expecting a unified directory tree, though watch out for **path collisions** and file permissions. Avoid relying on ambiguous path overwrites across sources.

### 12.1. Downward API Is Not a Secret Store

The Downward API exposes Pod metadata such as Pod name, namespace, selected labels/annotations, and resource fields. It is not a mechanism for delivering DB passwords or API keys.

### 12.2. ServiceAccount Projected Tokens

Projected volumes can also project time-bound, audience-scoped **`serviceAccountToken`** files for Kubernetes API calls or supported workload identity integrations. This token differs from **`imagePullSecrets`**, which kubelet uses to pull private images before the container starts.

Never assume a Kubernetes token can call Alibaba Cloud OSS, ACR, or KMS unless a compatible RRSA/federation/identity integration is configured.

## 13. Secret Encryption and Key Management in ACK

### 13.1. Three Distinct Protection Layers

A Kubernetes Secret traverses several components:

~~~mermaid
flowchart TD
    Source["Secret vault or authorized CI"] --> API["Kubernetes API Server"]
    API --> ETCD["Control plane / etcd storage"]
    API --> KUBELET["Worker node kubelet"]
    KUBELET --> VOL["Secret volume or env on container start"]
    VOL --> APP["Application in Pod"]
    APP --> TARGET["ApsaraDB RDS / external service"]
~~~

Mitigations across surfaces:

| Surface | Threat | Control |
|---|---|---|
| Git/CI | Plaintext secrets committed or printed in logs | Secret manager, CI masking, code review |
| Kubernetes API | Unauthorized Secret reads | RBAC, admission policies, audit logs |
| Control plane storage | Unauthorized access to at-rest data | Encryption at rest, KMS key governance |
| Node/kubelet | Credentials cached on worker nodes | Node hardening, minimal access, patching |
| Pod volume/env | Compromised app/process reads credentials | Least privilege, file modes, Pod isolation |
| Logs/debug | Secrets leaked via env dumps, stack traces, crash dumps | Redaction, restrict `exec`/debug, retention |
| Network | Sniffing Secrets or backend traffic | TLS, certificate verification, network policies |
| Downstream | Leaked token has excessive scope | Short TTLs, rotation, revocation, scoped DB accounts |

**Encryption at rest does not replace API/Pod access control.** A Pod authorized to mount a Secret can still read its plaintext content from its volume or env.

### 13.2. Kubernetes Encryption at Rest and Alibaba Cloud KMS

Vanilla Kubernetes supports API server **`EncryptionConfiguration`** to encrypt selected resources in etcd. On ACK managed clusters, control-plane configuration is cloud-managed; Secret encryption at rest and **Alibaba Cloud Key Management Service (KMS)** integration depend on official support for your cluster type.

Verification checklist:

1. Identify ACK cluster type, Kubernetes version, and region.
2. Check official docs/Console for supported **Secret encryption at rest** and KMS integration.
3. Clarify key ownership, IAM/RAM, key policies, rotation, backup/restore, and costs.
4. Enable encryption only through **ACK-supported administrative paths**—never edit managed control-plane files manually.
5. Verify encryption status, API/KMS audit logs, and recovery plans.
6. Assess the blast radius if KMS becomes unreachable or a key is disabled/deleted.

**Never assume every ACK cluster enables KMS Secret encryption by default.** Verify directly on your live cluster.

### 13.3. Two Distinct Types of Rotation

- **Rotate encryption key:** Changes the key encrypting data at rest or envelope keys. This **does not change** application database passwords.
- **Rotate application credential:** Changes the actual DB password, API token, or TLS private key, updates where apps read Secrets, and validates connectivity.

Both may be required, yet their sequencing and impact differ completely. Never disable an old KMS key before encrypted data has been re-encrypted per supported KMS procedures.

## 14. External Secret Stores: KMS Secrets Manager, CSI, and Controllers

For multi-cluster setups or centralized policies, auditing, and rotation, use a dedicated secret store rather than managing every credential manually in the Kubernetes API.

General patterns:

| Pattern | Data Flow | Pros | Responsibilities / Risks |
|---|---|---|---|
| Native Kubernetes Secret | Platform creates Secret via API | Simple, Kubernetes-native | Must manage encryption, RBAC, and rotation |
| External secret sync controller | Controller reads vault → creates/updates K8s Secret | Apps use standard env/Secret volumes | Credentials still live in K8s API/etcd |
| CSI Secrets Store | CSI provider fetches external secret → mounts into Pod | Can avoid storing long-lived Secrets in K8s API | Driver/provider support, refresh semantics, node permissions |
| Workload identity + direct vault SDK | App uses temporary token to fetch secret at runtime | Avoids mirroring secrets into Kubernetes | App must handle SDK, caching, refresh, and availability |
| IaC/CI secret injection | Pipeline fetches secret and creates K8s Secret | Fits centralized deploy pipelines | Keep pipeline/logs clean; avoid long-lived tokens |

### 14.1. ACK and KMS Secrets Manager

Alibaba Cloud offers key/secret management services and container integrations depending on product tier. Before choosing an add-on or CSI provider:

- Verify the **exact integration name** supported for your ACK version and region.
- Identify the auth mechanism: node RAM role, Pod identity/RRSA, or controller identity.
- Audit which Secrets can be mounted, who can read them, and RAM policy scope.
- Check refresh intervals, retries, caching, and behavior during KMS outages.
- Verify whether **sync as Kubernetes Secret** is enabled or avoided.
- Test whether rotation updates mounted files/Secrets and whether the app reloads them.
- Account for API call costs, key/secret fees, and rate limits.

**Never assume a `SecretProviderClass` or add-on name works identically across all ACK clusters.** Deploy manifests only after installing a supported driver/provider and checking version-specific docs.

### 14.2. CSI Mount Flow

~~~mermaid
sequenceDiagram
    participant P as Pod
    participant K as Kubelet / CSI
    participant M as Integration Provider
    participant SM as Secret Manager / KMS
    K->>M: Mount requested authorized Secret
    M->>SM: Authenticate with valid identity
    SM-->>M: Return secret data over secure channel
    M-->>K: Populate mounted volume
    K-->>P: Expose readable file
    P->>P: Load config and start
~~~

This is a **logical diagram**, not a claim that all CSI drivers store or sync data identically. Some drivers write node-local caches or sync to Kubernetes Secrets; securing nodes and providers remains critical.

### 14.3. Limitations and Failure Modes

- Secret manager outages can block new Pod startups or refreshes.
- Expired or revoked identities break mounts or reconciliation.
- When kubelet/CSI fails, Pods report volume errors rather than application errors.
- If mounted files refresh without app reload, processes keep using old credentials.
- If synced into Kubernetes Secrets, etcd/RBAC exposure risks still apply.
- If Pods call the secret manager directly, secure the SDK, caches, and tokens.

**A sound external-secret design must test provider failure scenarios**, not just the happy path.

## 15. Kubernetes RBAC, RAM, and Secret Access Control

### 15.1. Do Not Conflate Identity Types

| Identity | Auth System | Typical Permissions |
|---|---|---|
| Developer / Operator | Kubernetes API RBAC | Create/edit Deployments, ConfigMaps per role |
| CI / GitOps controller | Kubernetes RBAC + CI identity | Apply manifests in authorized namespaces |
| Kubelet / node | Kubernetes node identity | Read PodSpecs, fetch Secrets bound to scheduled Pods |
| Pod ServiceAccount | Kubernetes token / RRSA (if configured) | Call Kubernetes API or Alibaba Cloud APIs per policy |
| RAM role | Alibaba Cloud IAM/RAM | Access OSS, KMS, RDS APIs, etc. |
| DB user | Database auth/account | Connect and query database tables |

**An application ServiceAccount does not need Kubernetes RBAC `get` on Secrets just for kubelet to mount a Secret into its Pod.** Kubelet fetches Secrets via node-level flows while the app reads the mounted file or env.

### 15.2. Role Scoped to a Single Secret

RBAC example for a dedicated secret-audit principal (not for regular app Pods):

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: inspect-db-secret
  namespace: shop-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["shop-db-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: inspect-db-secret-binding
  namespace: shop-lab
subjects:
  - kind: ServiceAccount
    name: secret-audit-operator
    namespace: shop-lab
roleRef:
  kind: Role
  name: inspect-db-secret
  apiGroup: rbac.authorization.k8s.io
~~~

This assumes **`secret-audit-operator`** is an authorized organizational ServiceAccount. Granting **`get`** lets the principal read the Secret's data, so audit ownership and usage carefully. For routine compliance checks, prefer **reading metadata/audit logs** instead of plaintext Secrets.

Never grant namespace-wide **`list`/`watch` on Secrets** just to check one Secret's existence, as those verbs expose Secret contents broadly. Scoping by **`resourceNames`** also has special field-selector behavior for `list`/`watch`.

### 15.3. Pod Creation Rights Can Still Expose Secrets

Even without RBAC **`get` on Secrets**, any user permitted to create Pods in a namespace containing a Secret can launch a Pod that mounts that Secret and exfiltrates it. Therefore:

- Do not treat revoking `get secrets` as complete protection if arbitrary Pod creation is allowed.
- Separate namespaces and ServiceAccounts along trust boundaries.
- Use admission policies to restrict images, Secret references, host access, and `securityContext`.
- Restrict `exec`, ephemeral debug containers, and Deployment/Pod edits in sensitive namespaces.
- Add NetworkPolicies/egress controls to limit exfiltration paths alongside RBAC.
- Audit all workload creations and Secret reference edits.

### 15.4. RAM/RRSA on Alibaba Cloud

For apps calling **OSS** or KMS APIs, evaluate **RAM roles / RRSA or ACK-supported workload identities** to issue short-lived credentials instead of storing static **AccessKey Secrets** inside Kubernetes Secrets.

Avoid common confusions:
- A cloud RAM role **is not** Kubernetes RBAC by default.
- RRSA/workload identity does not replace SQL username/passwords if the database uses SQL auth.
- Running-Pod workload identity differs from **`imagePullSecrets`**, which kubelet uses before container launch.
- With CSI providers, check whether the provider authenticates using **node identity or Pod identity** and scope RAM policies tightly.

## 16. Consistently Wiring Configuration into a Spring Boot Deployment

Consider a Spring Boot API on ACK using ApsaraDB RDS for transactions and OSS for objects:

- Database URL, request timeout, log level, and bucket name: **no passwords in ConfigMaps**.
- Database username/password: **Secret provisioned from a secure source**.
- OSS permissions: **RAM role / workload identity** if supported, avoiding hardcoded static AccessKeys.
- Container image: pulled from an authorized registry via `imagePullSecrets` or ACK–ACR integration.
- Health probes, resource specs, and rollout strategy for safe updates.

### 16.1. ConfigMap for Non-Sensitive Settings

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-api-config-v1
  namespace: shop-lab
data:
  application.yaml: |
    server:
      port: 8080
      shutdown: graceful
    spring:
      datasource:
        url: jdbc:mysql://db.example.internal:3306/shop
    management:
      endpoint:
        health:
          probes:
            enabled: true
    logging:
      level:
        root: INFO
    shop:
      oss:
        bucket: shop-assets-sandbox
      http:
        timeout: 10s
~~~

Replace the URL and bucket with real sandbox resources. This illustrates logical Spring Boot configuration; ensure your app includes the right DB driver, JDK, profiles, and OSS SDK config.

### 16.2. Secret Provisioned Separately

The lab assumes the platform already provisioned a Secret:

~~~text
Namespace: shop-lab
Secret name: shop-db-credentials
Required keys:
  username
  password
Source: approved secret manager / pipeline
Do not store passwords in the lesson manifest files
~~~

If the Secret is missing, Pods referencing required keys will refuse to start—preventing silent boots with blank passwords.

### 16.3. Deployment Integrating ConfigMap and Secret

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-lab
  labels:
    app: shop-api
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
      annotations:
        app.example/config-release: "v1"
    spec:
      serviceAccountName: shop-api
      terminationGracePeriodSeconds: 40
      containers:
        - name: api
          image: registry.example.invalid/learning/shop-api:v1
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "optional:file:/etc/shop/config/"
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: password
          volumeMounts:
            - name: spring-config
              mountPath: /etc/shop/config
              readOnly: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 30
            periodSeconds: 15
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
      volumes:
        - name: spring-config
          configMap:
            name: shop-api-config-v1
~~~

**Prerequisites before applying:**

- Namespace, ConfigMap, Secret, and ServiceAccount **`shop-api`** must exist.
- Replace the placeholder image with a real, pullable image of matching architecture; `.invalid` does not exist.
- Health endpoints require Spring Boot Actuator configured; adjust probes otherwise.
- Database and OSS network routes and RAM roles must be ready.
- CPU/RAM, readiness timing, shutdown grace, and rollout settings must fit real SLOs/capacity.

Never copy this blindly to production expecting all prerequisites to exist; it is a **reference skeleton** illustrating the configuration contract.

### 16.4. Why Avoid Storing OSS AccessKeys in Secrets When Possible?

When an app on ACK uses Alibaba Cloud-supported workload identity, it receives **short-lived temporary credentials** tied to a RAM role for OSS calls. This eliminates distributing static AccessKey Secrets across Pods, lowers manual rotation toil, and narrows blast radius with tight RAM policies.

If your environment lacks workload identity support, build a secure Secret/refresh pipeline rather than pasting a primary account's AccessKey into `deployment.yaml`.

## 17. Configuration Update Strategies and Zero-Downtime Rollouts

Creating a new ConfigMap or Secret is not enough. You must know **which containers receive which version** and how to halt or roll back if bad values break the app.

### 17.1. Three Common Strategies

| Strategy | Execution | Best Fit |
|---|---|---|
| **Update in place + app reload** | Update mounted ConfigMap/Secret volume; app reloads | Dynamically reloadable config without env dependencies |
| **Update + rollout restart** | Update source, then spawn fresh Pods | Env vars and SDKs/frameworks that only read config on startup |
| **Immutable/versioned resources** | Create versioned/hashed ConfigMap/Secret names, update PodSpec ref | Exact per-release config tracking and clean rollbacks |

### 17.2. Versioned ConfigMaps and Explicit References

~~~text
shop-api-config-v1  -> Deployment revision A
shop-api-config-v2  -> Deployment revision B

When releasing B:
  Create ConfigMap v2
  Review diff (no secrets)
  Update Deployment template to reference v2
  RollingUpdate with readiness
  Monitor logs/metrics/SLOs
  If broken -> roll back to template v1
~~~

**Do not delete ConfigMap `v1` immediately** while revision A Pods or rollback windows remain active. Clean up `v1` only once all workloads run `v2` and retention allows.

### 17.3. Triggering Rollouts via Pod Template Changes

Kubernetes Deployments spawn a new ReplicaSet when the **Pod template** changes—for instance, switching a ConfigMap reference `v1`→`v2` or bumping a template annotation.

Manual sandbox trigger:

~~~bash
# After applying and verifying the updated ConfigMap/Secret
kubectl -n shop-lab rollout restart deployment/shop-api
kubectl -n shop-lab rollout status deployment/shop-api --timeout=180s

# If broken and rollback to previous revision is safe:
kubectl -n shop-lab rollout history deployment/shop-api
kubectl -n shop-lab rollout undo deployment/shop-api
~~~

**Warning:** Rolling back a Deployment **does not revert** the contents of a Secret or ConfigMap modified in place under the same name. To roll back config cleanly, keep versioned objects or proper history management. Likewise, if an old credential was already revoked, reverting the Pod template will not revive that password.

### 17.4. Kustomize, Helm, and GitOps

- **Kustomize `configMapGenerator`** appends content hashes to resource names and updates references automatically, forcing Pod template changes on config edits.
- **Helm** often uses checksum annotations on ConfigMap/Secret templates to trigger rollouts when values change—ensure plaintext secrets never enter Git or chart artifacts.
- **GitOps controllers** reconcile desired state; Secrets are managed via encrypted sources or dedicated external-secret controllers.
- If a secret rotates outside Git, Helm/GitOps checksum annotations based on templates **will not detect** the rotation automatically; coordinate secret controllers with reload/restart triggers.

Never run Secret generators against plaintext password files committed to Git. When using encrypted manifest tools like SOPS or Sealed Secrets, govern key access, decryption scope, and auditing; **ciphertext in Git does not replace cluster RBAC or Secret policies**.

## 18. Safely Rotating Passwords, API Tokens, and Certificates

Secret rotation is a **stateful operational workflow**, not merely overwriting a key in the Kubernetes API.

### 18.1. Two-Phase Workflow When Backends Support Overlapping Credentials

Suppose the backend allows **both old and new credentials** to work briefly:

~~~mermaid
sequenceDiagram
    participant O as Operator/Secret Manager
    participant B as DB or target service
    participant K as Kubernetes Secret/CSI
    participant D as Deployment Pods
    O->>B: Create new credential, keep old credential valid
    O->>K: Update Kubernetes Secret
    O->>D: Rollout/reload application
    D->>B: Verify connections succeed with new credential
    O->>B: Revoke old credential
    O->>O: Audit and verify service health
~~~

Steps:

1. Identify how many workloads/clusters share the credential.
2. Issue the new credential with least privilege; leave the old one active.
3. Distribute securely via Secret Manager, CSI, or Kubernetes Secret.
4. Trigger a rollout if env vars are used or the app does not hot-reload.
5. Verify live connections, health checks, error rates, and dependency logs.
6. Wait until every old Pod using the old credential has exited.
7. Revoke the old credential and verify unauthorized calls fail.
8. Close the change/incident ticket and continue monitoring.

If the backend **only permits one active password at a time**, design an explicit maintenance/rolling-compatibility plan. Never assume every ApsaraDB RDS instance or API supports dual simultaneous passwords without checking product capabilities.

### 18.2. Connection Pool Caveats

Even after a Secret updates, a JDBC pool may hold open connections authenticated under the old credential. If the old password is revoked before Pods cycle connections:
- Existing connections keep working briefly, then fail.
- All new connection attempts fail authentication.
- Readiness may stay green if health checks don't exercise real DB queries.

Verify **brand-new connection creation** after rotation and align pool lifetimes with rollout strategy, rather than checking only the Secret's generation number.

### 18.3. TLS Certificate Rotation

When rotating certificates/keys:
- Identify every app, Ingress, or controller consuming the TLS Secret.
- Verify the new certificate has valid hostnames/SANs and trust chains.
- Overlap trust anchors during CA transitions.
- Check expiration dates, mTLS handshakes, certificate caching, and reload behavior.
- Alert well ahead of expiry.
- Never print private keys in logs or API responses.

An Ingress controller may auto-reload TLS Secrets dynamically, whereas a Java app loading a keystore at startup may require a restart. **Verify each component's actual behavior** instead of treating all TLS Secrets identically.

### 18.4. Rollback When Old Credentials Are Already Revoked

Once an old token is revoked, **do not roll back by restoring the dead credential**. Roll back using a valid alternative credential or maintain overlap compatibility during rollout windows. Restoring old Secret manifests from Git/backups can also reintroduce compromised tokens.

## 19. Observing Config and Secrets Without Leaking Them

### 19.1. Signals to Monitor

| Area | Metrics / Events to Watch |
|---|---|
| Deployment | Desired/updated/available replicas, rollout duration, restarts |
| Pod | `Pending`, `CreateContainerConfigError`, `CrashLoopBackOff`, `FailedMount` |
| Config references | Missing ConfigMap/Secret, missing key, invalid env key |
| Secret sync | Controller errors, provider auth failures, last sync timestamp |
| Expiry | Token/secret/certificate expiration or credential age |
| Runtime | Auth failures, TLS handshakes, DB connect errors, config parse errors |
| Security | Kubernetes Secret `get`/`list` attempts, unexpected edits, RAM/KMS audits |
| Network | Secret Manager/KMS endpoint latency/timeouts during Pod fetch |
| SLO | p95/p99 latency, HTTP 5xx, readiness failures |
| Cost | KMS API calls, external secret requests, Pod/node restart overhead |

### 19.2. Never Log Sensitive Values

Avoid:
- Dumping all environment variables on startup.
- Including passwords in exceptions or stack traces.
- Pasting `kubectl get secret -o yaml` into tickets or chat.
- Printing Secret Manager request/response payloads.
- Putting secret values into Pod annotations/labels, Helm notes, or reversible checksums.

Do:
- Log **resource names, namespaces, key names, non-reversible versions/hashes, request IDs**, statuses, and durations.
- Mask tokens/passwords in CI logs.
- Protect audit logs with strict retention and access controls.
- Keep non-sensitive logging configs separated from secret values.

### 19.3. Purposeful Alerts

Examples:
- Deployment lacks expected available replicas for > X minutes post-rollout.
- Secret sync repeatedly fails or tokens near expiration.
- Container `CreateContainerConfigError` due to missing `secretRef`.
- `FailedMount` from CSI Secrets Store failing to fetch data.
- DB authentication failures spiking immediately after rotation.
- Kubernetes Secret modified by an unexpected principal.
- KMS key disabled or secret manager unreachable during startup paths.

Avoid naive alarms like "Secret age > 30 days" without knowing actual TTLs/policies; track real expiration timestamps and organizational policies.

## 20. Troubleshooting When Pods Fail to Read Configuration

### 20.1. Symptom Matrix

| Symptom | Hypothesis | Investigation |
|---|---|---|
| **`CreateContainerConfigError`** | Missing Secret/ConfigMap or required key | Describe Pod/Events; check names and namespace |
| **`FailedMount`** | Bad volume ref, provider error, or failed Secret fetch | Inspect Events and Secret/CSI driver status |
| Env var lacks expected value | Typo in key/name, invalid `envFrom` key, Pod not rolled | Inspect PodSpec, ConfigMap/Secret metadata, restart plan |
| ConfigMap changed yet app uses old values | Env vars never auto-update | Roll Pods or implement file reload |
| Mounted file unchanged after update | `subPath` mount, kubelet sync lag, or app file watcher | Check `volumeMount`, wait for sync, check reload logic |
| Container gets permission denied reading file | UID/GID mismatch, `defaultMode`/`fsGroup` | Inspect container `securityContext` and file modes |
| Spring Boot ignores `application.yaml` | Wrong mount path or `config.import`/location | Verify mount path, Spring profiles, startup diagnostics |
| Spring Boot loads file yet uses wrong value | Property precedence or env override | Check config precedence without logging passwords |
| Database 1045 / auth failure | Stale/wrong Secret value, DB user/host allowlist | Test credentials via secure admin channel |
| Token expires after a few hours | External credential not refreshing | Check Secret Manager/CSI/controller TTLs and logs |
| Pod runs yet reads wrong tenant's Secret | Misconfigured namespace/ServiceAccount/Pod ref | Audit RBAC, admission, and Secret references |
| `ImagePullBackOff` | Registry auth/network, `imagePullSecret` | Do not confuse with app DB Secrets |
| `FailedMount` on new Pods post-ACK upgrade | CSI driver/provider/node plugin incompatibility | Check add-on versions, node identity, logs, quotas |
| Rotation breaks all Pods' readiness | Old password revoked too soon or no surge capacity | Check overlap window, probes, and rollback plan |
| ConfigMap too large | Exceeds API object size limit | Move large payloads to OSS/NAS/appropriate store |

### 20.2. Safe Diagnostic Commands

~~~bash
# Inspect metadata and status only; never print plaintext Secrets
kubectl -n shop-lab get pods -o wide
kubectl -n shop-lab get configmaps
kubectl -n shop-lab get secrets
kubectl -n shop-lab get deployments
kubectl -n shop-lab get events --sort-by=.metadata.creationTimestamp

# Using an actual Pod name from above:
POD_NAME="REPLACE_WITH_ACTUAL_POD_NAME"
kubectl -n shop-lab describe pod "$POD_NAME"

# Check referenced ServiceAccounts
kubectl -n shop-lab get serviceaccounts
~~~

In sensitive environments, even **`describe pod`** can reveal internal key names, endpoints, or annotations; follow organizational handling rules. Never run **`printenv`** or `cat` Secret mounts into support tickets.

### 20.3. Isolation Flowchart

~~~mermaid
flowchart TD
    A["Pod fails after config/secret change"] --> B{"Pod Pending/ConfigError/FailedMount?"}
    B -->|Yes| C["Check references, namespace, keys, CSI/Secret sync"]
    B -->|No| D{"Container starts yet app errors?"}
    D -->|Yes| E["Check config precedence, mount path, DB auth/TLS"]
    D -->|No| F{"App runs yet still uses old values?"}
    F -->|Yes| G["Env vs. volume, subPath, reload/rollout"]
    F -->|No| H["Measure SLOs, dependency health, and audit"]
    C --> I["Fix root cause at right layer, controlled rollout"]
    E --> I
    G --> I
~~~

### 20.4. When a Quick Secret Fix Temporarily Clears Errors

Do not stop just because probes turn green. Verify:
- Where was the Secret sourced from?
- Will another controller overwrite it back to the old value?
- Is the rotation pipeline jammed?
- How many replicas/clusters share this credential?
- Can new Pods on new node pools mount/read it?
- Did any plaintext leak into commits, CI logs, or app logs?
- Must any exposed credentials be revoked or RAM policies tightened?

## 21. Lab A: ConfigMap and Env/File Injection

**Environment:** Approved ACK sandbox or Kubernetes test cluster. Never run in production namespaces. Without a live cluster, trace the manifests and simulate changes conceptually.

### 21.1. Requirements

A demo app receives:
- **`LOG_LEVEL`** and **`REQUEST_TIMEOUT_SECONDS`** from a ConfigMap via env vars.
- **`application.yaml`** from another ConfigMap via volume mount.
- Zero plaintext Secrets in Git.

### 21.2. Steps

1. Create the **`shop-lab`** namespace if authorized.
2. Apply ConfigMaps `shop-api-settings` and `shop-spring-config` from earlier examples.
3. Deploy the demo Deployment referencing env/file configs using a real, authorized test image.
4. Verify Pods start and reflect the expected log level/timeout via non-sensitive telemetry.
5. Change `LOG_LEVEL` from `INFO` to `DEBUG`.
6. Prove that existing Pods **do not automatically pick up the new env var**.
7. Run a rollout restart and verify new Pods receive the updated value.
8. Edit `application.yaml` in the ConfigMap volume and observe the gap between **file updated on disk** vs. **application reloaded**.
9. Create a test Pod using `subPath` and confirm the file does not auto-update.
10. Restore log level before concluding.

### 21.3. Evaluation Questions

- Why isn't editing a ConfigMap enough to update env vars?
- How do directory mounts and `subPath` mounts differ?
- If a ConfigMap contains **`application.yaml`**, should you use `envFrom` or a file mount?
- Why can `DEBUG` logging risk leaking sensitive data in production?
- During rollouts, why are readiness probes and spare replica/node capacity essential?

## 22. Lab B: Safe Secret Provisioning and Rotation

**Environment:** Use only sandbox/test DB accounts and an authorized secret manager or pipeline. Never embed real passwords in lab write-ups.

### 22.1. Scenario

A Spring Boot API connects to a database using username/password. The platform team provisions:
- Secret **`shop-db-credentials`** in namespace **`shop-lab`**.
- Keys **`username`** and **`password`**.
- A rotation workflow and rollback criteria.
- RDS network access configured separately via VPC/Security Groups.

### 22.2. Steps

1. Confirm Secret existence by name/type/metadata **without dumping data**.
2. Reference `username`/`password` via `secretKeyRef` in the Deployment.
3. Verify Pods run, pass readiness, and execute a test DB query.
4. Issue a new credential via approved workflows; keep the old credential temporarily valid if supported.
5. Update the Secret via the vault/controller.
6. Roll out Pods per plan; monitor events and DB auth failure counts.
7. Verify **new connections** actively authenticate with the new credential.
8. Revoke the old credential once all workloads have rotated.
9. If rolling back, verify the target credential is still active rather than reverting to a revoked token.
10. Record connectivity/health evidence without recording password values.

### 22.3. Observation Table

| Step | Secret Version / Timestamp | Pod Revision | Readiness | DB Auth Failures | Conclusion |
|---|---|---|---|---|---|
| Before change | ... | ... | ... | ... | ... |
| After issuing new secret | ... | ... | ... | ... | ... |
| After rollout | ... | ... | ... | ... | ... |
| After revoking old | ... | ... | ... | ... | ... |

**Completion criteria:** Zero plaintext secrets in Git/logs, zero loss of all serving replicas, verified new connections post-rotation, and a documented recovery plan if checks fail.

## 23. Lab C: Intentional Fault Injection and Root Cause Analysis

Run only in your sandbox namespace with isolated resources. Never disable encryption, delete production Secrets, or expose real tokens in output.

| Test | Fault Condition | Expected Result |
|---|---|---|
| C1 | Pod references nonexistent Secret | `CreateContainerConfigError` or `FailedMount` depending on ref type |
| C2 | `secretKeyRef` points to wrong key | Container fails to start due to missing required key |
| C3 | ConfigMap has invalid env var key for `envFrom` | Warning Event / skipped key per Kubernetes version |
| C4 | Secret volume file mode too restrictive for non-root | App fails reading file with permission denied |
| C5 | Secret env updated without rollout | Old Pods continue running with old env |
| C6 | ConfigMap mounted via `subPath` | Mounted file does not receive updates |
| C7 | External secret sync/provider disrupted in sandbox | New Pods / reconcile report provider error |
| C8 | Old DB credential revoked in test environment | Auth failure, alerts/rollout per runbook |
| C9 | Invalid `imagePullSecret` | `ImagePullBackOff` (distinguish from app Secrets) |
| C10 | Secret created in wrong namespace | Pods in another namespace cannot access it |

Capture **Events, resource metadata, container restart status, and redacted logs**, explaining root cause by layer. Never consider a test "fixed" merely because granting `cluster-admin` made the error vanish.

## 24. Cost, Performance, and Availability Impact

ConfigMaps and Secrets are native Kubernetes API objects, yet storing, syncing, and integrating with cloud vaults incurs operational costs:

| Factor | Impact |
|---|---|
| Count of ConfigMaps/Secrets | Increases API watch/etcd load when huge or churned frequently |
| KMS / Secrets Manager | May incur per-key, per-secret, and API call fees per product pricing |
| CSI / controller refreshes | Adds mount/sync latency, API calls, retries, and rate-limit exposure |
| Rolling restarts | Consumes surge capacity, cold-start time, and DB connection churn |
| Ultra-short credential TTLs | Increases refresh frequency and dependence on provider uptime |
| Oversized Secrets | Wastes API storage and risks hitting object size limits |
| Fleet-wide simultaneous rollouts | Spikes image pulls, connection churn, and DB load |
| Backups / audits | Storage retention, encryption, logging, and compliance overhead |

### 24.1. Replica Headroom During Secret Updates

Suppose an API has two replicas and rollout config:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
~~~

Old Pods can keep serving while a new Pod boots **only if** the cluster has spare capacity, the scheduler permits placement, and readiness reflects real app health. Zero downtime fails when:
- The old DB password is revoked prematurely.
- All new Pods ship broken configuration.
- The cluster lacks capacity to schedule surge Pods.
- Readiness reports OK despite broken critical dependencies.
- `terminationGracePeriodSeconds` or connection draining is misconfigured.

### 24.2. Balancing Security and Performance

Never strip Secret checks, disable TLS, or remove KMS just because startup feels slow. Instead measure:
- Time-to-mount secrets.
- Time-to-ready.
- Provider/KMS call latency and error rates.
- Auth success post-rotation.
- Memory/CPU overhead of secret agents/controllers.
- Regional and per-workload costs.

## 25. Production Deployment Checklist

- [ ] Non-sensitive config and secrets are clearly classified.
- [ ] Zero DB passwords, AccessKeys, API tokens, or private keys inside ConfigMaps.
- [ ] Zero plaintext Secrets/`stringData` committed to Git, Helm values, or CI logs.
- [ ] Secrets provisioned via approved sources and pipelines.
- [ ] Namespaces, Secret names, key names, and Pod references match.
- [ ] Secrets kept small with owners, expiries, and rotation policies—never used as bulk file stores.
- [ ] Kubernetes RBAC restricts `get`/`list`/`watch` on Secrets and Pod creation/modification.
- [ ] ACK encryption at rest and KMS integration status verified.
- [ ] Auditing enabled for Secret reads/writes, RBAC/RAM changes, and Pod reference edits.
- [ ] If using KMS/CSI/external controllers, add-on, region, identity, and refresh behavior verified.
- [ ] Static cloud AccessKeys avoided wherever workload identity is supported.
- [ ] Application uses env or file volumes per an explicit config contract.
- [ ] Team understands env vars do not update automatically on ConfigMap/Secret edits.
- [ ] `subPath`, file modes, UID/GID, and reload mechanics verified.
- [ ] For `configtree`/volumes, verified app reads expected paths and precedence order.
- [ ] Rollout/rollback aligned with config versioning and secret rotation.
- [ ] Readiness/liveness probes and `maxSurge` capacity verified.
- [ ] Brand-new DB connections verified after credential rotation.
- [ ] Old credentials revoked properly; expiring tokens/certs monitored.
- [ ] Logs, Events, and dashboards never leak passwords or signed tokens.
- [ ] Tested missing keys/Secrets, provider outages, node replacements, and wrong-namespace guards.
- [ ] KMS key recovery, secret manager HA, and budget plans documented.
- [ ] Owners, runbooks, and periodic security/cost reviews established.

## 26. Official Documentation References

This lesson builds on stable Kubernetes concepts and Alibaba Cloud services in **CLOUD_PROVIDERS_ALIBABA**. Always consult current documentation for your **exact Kubernetes/ACK version and region**:

1. **Kubernetes – ConfigMaps:** data, env/volumes, immutable ConfigMaps, size limits, and propagation.
2. **Kubernetes – Secrets:** Secret types, `data`/`stringData`, RBAC protection, encryption at rest, size limits, and projected updates.
3. **Kubernetes – Distribute credentials securely using Secrets:** env and volume patterns, Secret update behavior.
4. **Kubernetes – Configure a Pod to use a ConfigMap:** `configMapKeyRef`, `envFrom`, file mounting, `subPath`.
5. **Kubernetes – Projected Volumes:** ConfigMap/Secret/Downward API/`serviceAccountToken`.
6. **Kubernetes – RBAC:** Role, RoleBinding, `resourceNames`, restricting `get`/`list`/`watch` on Secrets.
7. **Kubernetes – Deployments/RollingUpdate:** Pod template edits, rollouts, history/undo, readiness.
8. **Alibaba Cloud ACK – Cluster security / Secret encryption:** KMS encryption support, control plane controls, cluster-type differences.
9. **Alibaba Cloud KMS / Secrets Manager:** RAM permissions, secret lifecycles, key management, API quotas, pricing.
10. **ACK – Secret management integrations/CSI drivers:** supported add-on/provider names, identities, refresh, and sync behavior.
11. **ACK – RRSA and workload identity:** Pod cloud permissions without static AccessKey Secrets.
12. **Alibaba Cloud ApsaraDB RDS/OSS:** permissions, networking, rotation, dependency SLOs.
13. **Spring Boot – Externalized Configuration and Config Data:** env precedence, `configtree`, profiles, reload behavior.
14. **Helm/Kustomize/GitOps tools:** generated resource names, checksums, encrypted manifests, sync policies.

Starting links:

- Kubernetes ConfigMaps: https://kubernetes.io/docs/concepts/configuration/configmap/
- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes Projected Volumes: https://kubernetes.io/docs/concepts/storage/projected-volumes/
- Kubernetes Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Alibaba Cloud ACK: https://www.alibabacloud.com/help/en/ack/
- Alibaba Cloud KMS: https://www.alibabacloud.com/help/en/kms/
- Spring Boot Externalized Configuration: https://docs.spring.io/spring-boot/reference/features/external-config.html

Verify specific ACK/KMS features, pricing, quotas, and APIs against your live environment. Secret, registry, endpoint, and identity examples here illustrate **safe design patterns**, not real credentials or live resources.

**Conclusion:** Good Kubernetes configuration management is more than dropping passwords in a Secret and setting `LOG_LEVEL` in a ConfigMap. Classify data carefully, choose deliberately between env vars and files, understand when apps read config, enforce RBAC and ACK encryption, integrate external secret managers where warranted, **rotate credentials with overlap compatibility**, and verify rollouts on fresh Pods. Combined with RAM, KMS, VPC, ApsaraDB RDS, OSS, and Alibaba Cloud observability, workloads become reproducible, resilient, and safe to operate across environments.

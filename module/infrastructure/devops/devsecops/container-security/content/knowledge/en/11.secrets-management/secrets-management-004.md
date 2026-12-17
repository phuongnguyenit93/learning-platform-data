# Delivering Runtime Secrets via Files and Volumes

> **Context:** This lesson belongs to the **Secrets Management** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security discipline across image design/builds, vulnerability scanning, SBOMs, and registry protection through Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson dives into **how to deliver secrets after a container starts using volume-mounted files**, rather than baking secrets into images or passing them directly through Dockerfiles.

**Key takeaway:** Mounting a secret as a file **does not automatically make it secure**. It separates *sensitive contents* from images and many environment variables, yet creation, storage, transport, permissions, replacement, revocation, and file reads must be engineered around an appropriate trust boundary. A process authorized to read a secret for its work can still read or exfiltrate it if compromised.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **build-time secrets**, **runtime secrets**, **environment variables holding only secret paths**, and **mounted secret files**.
2. Describe a secret's lifecycle from secret manager/Kubernetes API or runtime store to node, volume, application process, and revocation.
3. Write and read Kubernetes manifests mounting a `Secret` via `volumes`/`volumeMounts`, using `items`, `defaultMode`, and `readOnly` appropriately.
4. Explain interactions among UID/GID, `runAsNonRoot`, `fsGroup`, file modes, mount ownership, SELinux/AppArmor, and non-root applications.
5. Analyze **eventual-consistency updates**, `subPath`, immutable Secrets, file descriptors, symlinks, and reload/restart needs during rotation.
6. Compare **Kubernetes Secret volumes**, **CSI Secrets Store**, **Docker Compose secrets**, **Docker Swarm secrets**, **Podman secrets**, and standard bind mounts.
7. Design non-exposing verification procedures, diagnose file permission/cert rotation failures, and respond when a secret is disclosed.

## 2. Real-World Scenario: Database Password Rotated Yet App Uses Old Value

A DevSecOps team operates `orders-api` on Kubernetes. The API needs a read-only database password and an mTLS client certificate to talk to the `payments` service. Previously, a developer wrote:

~~~dockerfile
# ANTI-PATTERN: NEVER bake real secrets into an image.
ENV DATABASE_PASSWORD="replace-with-secret"
COPY client-private.key /app/client-private.key
~~~

The team switches to mounting files at:

~~~text
/run/secrets/orders/db-password
/run/secrets/orders/client.crt
/run/secrets/orders/client.key
~~~

After rotating the secret, the file in the Pod updates, yet the application still fails authentication: the process read the password once at startup and kept the old value in memory. Another Pod using `subPath` receives no updated content via automatic volume updates at all. A third Pod runs under an unprivileged UID while the file has mode `0400` owned by root, making it unreadable.

**Four questions to answer:**

1. Which systems does the secret traverse before reaching the file?
2. Which processes actually have permission to read the file and could leak it?
3. When a secret changes, how do the file, file descriptors, connections, and application update?
4. What evidence proves the rollout uses the new value **without printing the secret to logs**?

## 3. Comparing Secret Delivery Approaches

| Approach | Example | Advantages | Risks / Limitations |
|---|---|---|---|
| Bake into image | `COPY credential.json`, Dockerfile `ENV TOKEN=...` | No meaningful security benefit | Secret sits in config/layers/cache/registry; rotation requires rebuilding |
| Build-time secret mount | BuildKit `RUN --mount=type=secret` | Scoped strictly to authenticated build steps | Not a mechanism to deliver runtime secrets to running apps |
| Runtime environment | `DB_PASSWORD` injected at runtime | Easy legacy app integration | Can leak via process environment, debug, inspect, crashes/logs |
| Runtime **file/volume** | `/run/secrets/orders/db-password` | Keeps secret out of images; separates path from value; supports file permissions | Authorized processes can still read it; ownership, mount, and rotation issues |
| Dynamic identity | Workload identity issuing short-lived tokens | Can eliminate long-lived passwords | Requires IAM, trust setup, token rotation, and client support |
| App calls secret manager directly | API fetch on demand | Central governance, auditing, and TTLs | App needs identity/network/client logic, caching, and fallback policy |

A common pattern is a **runtime secret file** where the app receives the **path** via a **non-secret** environment variable:

~~~text
DB_PASSWORD_FILE=/run/secrets/orders/db-password
~~~

`DB_PASSWORD_FILE` is merely a **file address**; it may reveal where the secret lives, not the password content itself. Classify even the path if it exposes sensitive internal structure.

### 3.1. Secret File Mounts Are Not Persistent Volumes

- **Secret volume:** managed by the runtime/kubelet for sensitive data; typically follows a distinct lifecycle and is not meant for business data storage.
- **Bind mount:** maps a host file or directory into a container; host security depends on filesystem permissions and ownership, not a secret store.
- **PersistentVolume:** designed for durable application data; should not casually store raw long-lived secrets.
- **`emptyDir.medium: Memory`:** temporary memory-backed volume for general scratch data; **does not become a Secret object or secret manager** and may be writable by the application.
- **CSI inline volume:** CSI plugins can mount content from external secret providers, with permissions and update semantics determined by the driver/configuration.

## 4. Threat Model: Which Boundaries Does a Secret Cross?

~~~mermaid
flowchart LR
    S["Source: secret manager / K8s Secret"] --> A["API or CSI provider"]
    A --> K["Kubelet / runtime on node"]
    K --> V["Mounted secret volume"]
    V --> P["App process with matching UID/GID"]
    P --> N["Downstream DB / API"]
    R["RBAC + IAM + audit"] -. "Access control" .-> A
    H["Node security + volume permissions"] -. "Access restriction" .-> K
    M["Rotation + reload + revoke"] -. "Lifecycle" .-> V
    M -. "Reconnect" .-> P
~~~

Evaluate both **external and internal threats**:

| Actor / Scenario | What Can Happen | Controls |
|---|---|---|
| User with broad `get/list/watch Secrets` | Reads many secrets via Kubernetes API | Least-privilege RBAC, namespace boundaries, auditing |
| Node operator or high-privilege process | Can inspect secrets delivered to the node | Host hardening, node isolation, restrict privileged Pods |
| Compromised application process | Reads secret files the application is permitted to read | Limit permissions/egress, rotation, minimize blast radius |
| Sidecar in same Pod with volume mount | Reads the same contents per granted permissions | Mount only into containers that need it; avoid sharing entire directories |
| Developer commits real Secret YAML | Data enters Git history and CI | Externalize secrets, Git policies, scanners, rotation |
| CI prints token into manifests/logs | Leaks via artifacts, reviews, or monitors | Never print secrets, separate build/runtime, audit log access |
| Kubelet or CSI driver update failure | Secret changes while app keeps stale value | Health/rotation tests, monitoring, restart plan |
| Overly broad file mode or wrong owner | Unintended containers read it, or app cannot read it | UID/GID, mode, mount scope, least privilege |
| Uncontrolled backups/snapshots | Secret contents retained beyond TTL | Encryption at rest, retention limits, access reviews |

**What must never be promised:** Mounting under `/run/secrets` does not prevent a compromised process from reading its contents. Rootless engines, read-only rootfs, seccomp, and NetworkPolicies help, **yet cannot remove the read access the application legitimately needs**.

## 5. Kubernetes Secrets: Data Source and Node Lifecycle

### 5.1. What Does a Secret Object Store?

Kubernetes provides the `Secret` API object holding key/value bytes, metadata, and type. For example, `Opaque` holds arbitrary data; `kubernetes.io/tls` typically uses `tls.crt` and `tls.key` for TLS.

Notes:

- Values under `data` are base64-encoded in manifests and API JSON—**base64 is encoding, not encryption**.
- `stringData` accepts plaintext on API submission, yet **is unsuitable for committing real secrets to Git**. Server-side apply carries specific Kubernetes compatibility considerations.
- Kubernetes Secrets have size limits; avoid storing oversized files or excessive certificate bundles.
- Configure **encryption at rest** for Secrets in etcd per cluster policy, along with key management, RBAC, auditing, and backup protection.
- Anyone permitted to create Pods in a namespace may have paths to make a Pod read Secrets in that namespace; **workload creation permissions** are part of the threat model.

### 5.2. Secret Volumes vs. Environment Injection

When a Pod mounts a Secret as a volume, kubelet fetches the data from the Kubernetes API and materializes files for the requested keys. On **Linux nodes**, Kubernetes backs Secret volumes with **`tmpfs`** to avoid writing them to durable disk during node mounting. That does not mean every upstream or downstream system stays in RAM: etcd, backups, audits, app logs, and secret providers must still be assessed.

Secret environment values are normally resolved **at container startup** and **do not change inside a running process's environment**. Secret volumes follow a different update mechanism, covered in the rotation section. Never switch from a file mount to env solely because an app lacks reload logic without weighing the trade-offs.

### 5.3. Secrets Mount Only Into Explicitly Configured Containers

Within the same Pod, `volumeMounts` are defined per container. If only the `app` container specifies:

~~~yaml
volumeMounts:
  - name: orders-db-credentials
    mountPath: /run/secrets/orders
    readOnly: true
~~~

a sidecar does not automatically inherit that mount merely by sharing the Pod. Nonetheless, **a Pod is a trust boundary sharing certain namespaces/resources**: privileged sidecars, host mounts, or broad node access can break isolation assumptions. Never run untrusted sidecars inside the same trust domain as a Pod holding critical credentials.

## 6. Provisioning Secrets From a Secure Source Before Mounting

### 6.1. Where Should Secret Data Originate?

Prefer:

1. A secret manager or identity provider with proper APIs, auditing, and rotation.
2. A Kubernetes Secret created by an authorized controller in the right namespace.
3. An approved provisioning pipeline using authentication, least privilege, and no plaintext printing.

**Never place real passwords** in Dockerfile `ARG`/`ENV`, Git Secret YAML, ConfigMaps, Pod annotations, or unprotected Helm values.

### 6.2. CLI Creation From a File (Authorized Lab Only)

Given a **synthetic secret file** provisioned on a lab VM and excluded from commits:

~~~bash
# Illustrative only: input file must already exist and hold only fake values.
# This command CREATES a real Kubernetes object in the demo namespace.
kubectl -n demo create secret generic orders-db-credentials \
  --from-file=db-password=/path/to/lab/db-password.txt
~~~

Never run this against real clusters without authorization. `/path/to/lab/db-password.txt` is a placeholder, not an actual local path. Running `kubectl create secret ... --dry-run=client -o yaml` can still output **base64 of real secrets**; avoid pasting it into logs or tickets.

### 6.3. Inspecting Metadata Without Printing Values

~~~bash
kubectl -n demo get secret orders-db-credentials \
  -o custom-columns=NAME:.metadata.name,TYPE:.type,CREATED:.metadata.creationTimestamp
~~~

If key names must be inspected, use organization-approved tooling that avoids printing `.data` or decoding base64. `kubectl get secret -o yaml`, `kubectl describe`, and JSONPath expressions can leak metadata or content differently; **never copy raw output into unauthorized systems**.

### 6.4. Missing Secrets or Keys

Kubernetes requires a referenced Secret to exist unless `optional` is enabled. If a key listed in `items` is missing from the Secret, volume setup can fail and prevent the Pod from starting. Failing startup **is safer** than silently falling back to a static default password, though monitoring and runbooks are needed to avoid prolonged outages.

Use `optional: true` only when the application genuinely supports operating without the secret rather than degrading into an insecure mode.

## 7. Complete Manifest: Non-Root Application Reading a Secret File

Example `orders-api` Deployment receiving only the password path via environment while reading content from an existing Secret object:

~~~yaml
# DEMO: replace image digest with a real digest; verify permissions and volumes.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 20001
        fsGroup: 20001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
          env:
            - name: DB_PASSWORD_FILE
              value: /run/secrets/orders/db-password
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: db-credentials
              mountPath: /run/secrets/orders
              readOnly: true
      volumes:
        - name: db-credentials
          secret:
            secretName: orders-db-credentials
            optional: false
            defaultMode: 0440
            items:
              - key: db-password
                path: db-password
~~~

**Analysis:**

- `secretName` points to a Secret object in the Pod's namespace. No password is embedded in YAML.
- `items` projects only the `db-password` key as a file of the same name, withholding other keys the app does not need.
- `readOnly: true` enforces a read-only mount; Secret volumes are never meant for in-container edits.
- `DB_PASSWORD_FILE` holds a path, not the secret.
- UID 10001/GID 20001 and `fsGroup` are **illustrative choices** enabling reads with mode `0440` when kubelet, runtime, and volume ownership align. **Test on your actual distro/CSI/runtime** rather than assuming `fsGroup` grants access across every driver.
- `defaultMode: 0440` uses YAML octal notation supported in Kubernetes manifests; in **JSON**, supply the equivalent decimal value (e.g., `288` for `0440`).
- `automountServiceAccountToken: false` is appropriate if the app does not call the Kubernetes API; it does not block declared Secret volumes.
- `readOnlyRootFilesystem` protects the container rootfs where the app should not write; it does not replace access controls on mounted volumes.
- The image digest is a placeholder; substitute a valid digest and add probes, resource limits, TLS, NetworkPolicies, and other Deployment fields required in production.

**Why omit `subPath` in this example?** Because we also want **automatic updates to Secret volume contents during rotation**. Mounting individual files via `subPath` prevents automatic updates according to Kubernetes documentation.

## 8. Mount Path and Scope Principles

### 8.1. Project Only Required Keys

If a Secret object holds three keys yet a container needs only one, use `items` to minimize projected data. Better still, **split secrets with distinct owners, rotation cadences, or scopes** into separate objects. A Pod should not receive every team credential simply because they share a namespace.

### 8.2. Mount Into a Dedicated Directory to Avoid Masking App Files

Mounting the Secret at `/run/secrets/orders` is clear and isolated. Mounting over an existing application directory hides pre-existing files inside that directory due to mount semantics. Never mount a whole Secret onto `/etc` or `/app` and break the app by shadowing filesystem paths.

### 8.3. Key Names, Paths, and Access

In a Secret volume, `items.path` is a **relative** path inside the mount per Kubernetes validation. Never use absolute paths or `../` traversal to target external paths; the API rejects them. Keep filenames stable for application reads, and **never encode secret values into filenames**.

### 8.4. Mount a Directory Instead of a Single File via `subPath`

When multiple keys must update atomically together, mount the secret directory and read paths beneath it. A Pod can define multiple Secret volumes if distinct permissions or scopes are needed. Binding a single file via `subPath` may look convenient, yet Kubernetes explicitly documents that **containers consuming a Secret via a `subPath` volume mount do not receive automatic Secret updates**.

When a fixed file path is strictly unavoidable, prefer updating the app config to point into the mounted directory, or rely on an explicit deployment/restart workflow rather than assuming `subPath` rotates automatically.

## 9. File Read Permissions: UID, GID, Mode, and System Policies

### 9.1. Why Do Non-Root Containers Often Hit `Permission denied`?

On Linux, file access depends on the **effective UID/GID of the process**, file owner/group and mode, ACLs, execute/search permissions on parent directories, mount options, and LSM policies (AppArmor/SELinux). If a container runs as non-root UID 10001 while a secret file is `root:root` mode `0400`, reads fail even though the Pod mounted the volume cleanly.

Never "quick-fix" with `chmod 777` or `runAsUser: 0`. Design the access path properly:

1. Process effective UID/GID.
2. File UID/GID and mode (including projected targets, symlinks, and directories).
3. `fsGroup` or driver-supported ownership mechanisms where appropriate.
4. Mount scope and permissions of sibling containers in the Pod.
5. SELinux/AppArmor/Pod Security settings where enforced.

### 9.2. File Modes and Group Access

| Mode | Meaning on Linux | Notes for Secrets |
|---|---|---|
| `0400` | Owner read-only | Ideal when owner matches app UID; often fails non-root if root-owned |
| `0440` | Owner and group read | Appropriate when group ownership is properly configured and verified |
| `0444` | World-readable within filesystem | Common Kubernetes Secret volume default; do not rely on as strong least privilege |
| `0600` | Owner read/write | Typical for host-managed files; secret volume mounts may still be read-only |
| `0644` | Owner read/write, others read | Broad compatibility, yet wider read access than needed |
| `0777` | Everyone read/write/execute | **Unacceptable for secrets**, even if sometimes used to mask permission errors |

**Never assume `0440` protects against every other container.** Another container in the same Pod with the same mount and GID can read it; privileged containers or actors controlling the node have additional avenues. File permissions are **one** layer, not a substitute for identity, network, and access policies.

### 9.3. Verify `fsGroup` Empirically, Never Guess

Kubernetes supports Pod `securityContext.fsGroup` to align group ownership on certain volumes. For CSI, `fsGroup` handling depends on `fsGroupPolicy` and driver behavior; when the driver supports mount-group alignment, kubelet can delegate application to the CSI driver.

With the example `runAsUser: 10001`, `runAsGroup: 20001`, `fsGroup: 20001`, and `defaultMode: 0440`, test on your actual node and driver. Inspect metadata **without printing contents**:

~~~bash
# Run only if the lab image has a shell/coreutils and exec is permitted.
id
stat -c 'owner=%u group=%g mode=%a path=%n' \
  /run/secrets/orders/db-password
test -r /run/secrets/orders/db-password
~~~

`test -r` exits 0 when the process can read under runtime semantics **without printing contents**. Distroless/scratch images may lack a shell or `stat`; in that case use a startup check logging only status codes or an approved debug image—never install extra tools into production images.

### 9.4. Why `chmod`/`chown` Inside the Container Is Usually Wrong

Kubernetes Secret volumes are system-managed mounts and **not normal application-writable volumes**; running `chmod`/`chown` inside a Pod may fail, be overwritten on update, or weaken trust boundaries if done via a privileged init container. Fix permissions at the **volume/Pod/CSI provider configuration**; never enable `privileged` to bypass `EACCES`.

### 9.5. Protect Parent Directories of Mount Paths

Even with a tight file mode, if an app reads through a directory writable by an untrusted user, file or symlink substitution risks can arise in some architectures. Use dedicated mount directories and deny untrusted jobs write access to parent paths; check for overlapping mounts. Kubernetes Secret volumes use internal symlink swaps during updates, so never tamper with kubelet symlinks from inside a container.

## 10. Rotation: Updating a Secret Does Not Mean the App Uses the New Version

### 10.1. Kubernetes Updates Secret Volumes via Eventual Consistency

For a **mutable Kubernetes Secret** mounted as a standard volume, kubelet watches for changes and updates mounted files via **eventual consistency**, not instantaneously across all Pods and nodes simultaneously.

Propagation latency depends on kubelet's sync period and change-detection mechanism (watch/cache TTL/polling). Never publish an SLO promising "every Pod reads the new secret immediately after API update" without measuring and controlling propagation.

~~~mermaid
flowchart LR
    A["Secret provider / Kubernetes API updates to version B"] --> B["Kubelet receives change"]
    B --> C["Volume projection on node"]
    C --> D{"Does app reopen/reload?"}
    D -->|"Yes"| E["New connections use version B"]
    D -->|"No"| F["Process keeps version A in RAM/fd"]
    F --> G["Controlled restart / reload"]
    G --> E
~~~

**Three independent states to track:**

1. The secret source / Kubernetes API holds **version B**.
2. The mounted file inside a **specific Pod** now projects **version B**.
3. The process/app actually **uses B** when authenticating new connections.

A dashboard showing "Kubernetes Secret updated" confirms only layer (1), **not** layer (3).

### 10.2. Symlinks and File Descriptors

Kubernetes typically implements projected volume updates using versioned data subdirectories and atomic symlink swaps (such as `..data`) to replace files in batches. This is an **internal implementation detail subject to change**, not a filesystem API applications should hardcode dependencies against.

An application holding an **already-open file descriptor** can continue reading old bytes until it closes and reopens the path. File watchers listening only for `IN_MODIFY` on the old inode can miss symlink replacement; many frameworks should watch the parent directory or use tested periodic reopening/polling.

**Application guidance:** Re-read the secret on a controlled schedule or designed reload event; confirm version changes via non-sensitive metadata; establish new connections and retain a grace period while the backend accepts both old and new tokens; never log secret values.

### 10.3. `subPath` Prevents Automatic Updates

Kubernetes explicitly documents that containers mounting a Secret using `subPath` **do not receive automated Secret updates** like standard Secret directory mounts. Binding a single file retains the old content/inode.

| Consumption Method | Expectation When Secret Changes | App / Operational Action |
|---|---|---|
| Directory Secret volume mount | Kubelet updates via eventual consistency | App reopens/reloads, or restart if needed |
| Single-file Secret mount via `subPath` | No automatic updates on that mount | Avoid `subPath` or roll out new Pods |
| Secret via environment variable | Running process environment does not change | Recreate/restart containers/Pods per policy |
| `immutable: true` Secret | Object data cannot be modified in place | Create new Secret, update references/rollout, manage lifecycle |
| Secrets Store CSI Driver | Depends on rotation feature/driver/provider | Enable and test supported mechanism; app still needs reload |

### 10.4. When to Use Immutable Secrets

Kubernetes supports `immutable: true` on Secrets. It prevents accidental edits to published objects and reduces API watch overhead at scale. However, **data on the same object cannot be updated** once immutable; changing values requires creating a new object and updating workloads cleanly.

Example purpose-based version naming without embedding values:

~~~text
orders-db-password-v4
orders-db-password-v5
~~~

When moving to v5, update the Pod spec to reference the new object and run a controlled rollout; keep v4 active during an overlap window if the backend allows, then revoke and retire v4. Avoid churning names unnecessarily if doing so triggers Pod restarts beyond your SLO—tailor policies per secret type.

### 10.5. Rotation Fails If the Backend Only Accepts the Old Value

For database passwords, client and server must coordinate:

1. Prepare the new credential with least privilege.
2. Configure the backend to accept the new credential (or use temporary parallel accounts).
3. Update the secret source and volumes/Pods.
4. Verify **new connections** succeed with the new value across all workloads.
5. Revoke the old credential after the approved grace period.

If the backend accepts only one password at a time, design a low-downtime rollout; updating Pod files alone will trigger widespread authentication errors. Some secrets cannot overlap natively and require tailored cutover/rollback procedures.

## 11. Applications Reading Files Need an Explicit Contract

### 11.1. Define Paths and Reading Rules

A clean contract looks like:

~~~text
DB_PASSWORD_FILE=/run/secrets/orders/db-password
TLS_CERT_FILE=/run/secrets/orders/tls.crt
TLS_KEY_FILE=/run/secrets/orders/tls.key
~~~

These hold **file paths only**. The app must verify file existence, read permissions, format, certificate validity, and reload behavior.

**A missing path means the secret was not provisioned**—never silently fall back to a default `"changeme"` password or allow unauthenticated access.

### 11.2. Python Example Reading a File Without Printing Secrets

~~~python
import os
from pathlib import Path

path = Path(
    os.environ.get(
        "DB_PASSWORD_FILE",
        "/run/secrets/orders/db-password",
    )
)

def load_password() -> bytes:
    # File must be provisioned with proper permissions by the runtime/volume.
    try:
        data = path.read_bytes()
    except (FileNotFoundError, PermissionError, OSError) as exc:
        # Log only policy-approved error types and paths.
        raise RuntimeError("Cannot load DB credential file") from exc

    if not data:
        raise RuntimeError("DB credential file is empty")
    return data

# Caller passes data securely to the DB client without logging contents.
~~~

**Note:** Passwords and private keys are not always UTF-8 strings. Never blindly `strip()`/`rstrip()` secret bytes because trailing newlines can be part of a valid secret. Normalize format only per an explicit contract with the secret issuer (e.g., text tokens defined with a trailing newline). Returned `bytes` remain in RAM; closing the file does not erase the secret from application memory.

### 11.3. Startup and Readiness

An application should fail startup or report unready if the file is missing, unreadable, malformed, or rejected by backend authentication. Health and readiness probes should reflect connectivity and business readiness as needed, yet **must never expose secrets** in error messages, traces, or HTTP endpoints.

If startup loops continuously due to permissions or a missing Secret, restarting will not fix the root cause; configure alerts with owners and runbooks.

### 11.4. Two Reload Strategies

| Strategy | Best When | Trade-Offs |
|---|---|---|
| **In-process reload/reopen** | Client/SDK supports credential swap and safe reconnection | Must handle race conditions, old/new connections, reliable watchers |
| **Rolling Pod restart** | App reads secret once or TLS context cannot reload dynamically | Requires rolling capacity, PDBs, readiness probes, graceful shutdown, credential overlap |

Neither strategy fits everywhere. **Test rotation** before committing to SLOs or assuming secret mounts solved key replacement.

## 12. TLS Certificates and Private Keys: Two Files Must Match

### 12.1. Kubernetes TLS Secret Example

A Kubernetes Secret of type `kubernetes.io/tls` typically contains `tls.crt` and `tls.key`. Both can project into the same volume:

~~~yaml
volumes:
  - name: client-tls
    secret:
      secretName: orders-client-tls
      defaultMode: 0440
      items:
        - key: tls.crt
          path: tls.crt
        - key: tls.key
          path: tls.key
containers:
  - name: app
    image: registry.example.invalid/team/orders@sha256:REPLACE_WITH_REAL_DIGEST
    volumeMounts:
      - name: client-tls
        mountPath: /run/secrets/tls
        readOnly: true
~~~

This YAML is a **Pod structural fragment** for study, not a full applyable manifest. When deploying, place `volumes` and `containers` properly under `spec`, select appropriate UID/GID/modes, and verify certificate provenance.

### 12.2. Cert/Key Rotation Must Avoid Mismatched Pairs

If a certificate and private key update independently or the app reads them at separate instants, it may pair a **new cert with an old key** or vice versa. While Kubernetes Secret volumes update their file set together, application logic reading multiple files must still capture a **consistent snapshot** (or retry/reload safely) and verify that they match.

Checks to perform:

1. Does the certificate match the expected subject/SAN, issuer, chain, and validity window?
2. Does the private key match the certificate's public key?
3. Does the app reload the TLS context when files change, or read only at startup?
4. Are existing connections and new handshakes handled properly?
5. Are certificate expiry monitoring, error rates, and rollback covered?

Never print private key contents to logs or CI for debugging. Use the **public certificate's** fingerprint or version metadata from the secret manager; be cautious with direct hashes of low-entropy secrets as they can enable offline guessing.

## 13. Secrets Store CSI Driver and External Providers

### 13.1. Purpose of CSI Secret Volumes

The **Secrets Store CSI Driver** connects Kubernetes to external secret stores through provider plugins to mount secrets, keys, and certificates into Pods. Depending on integration, identity can come from cloud workload identity/ServiceAccounts or provider-specific auth, with permissions tightly scoped.

Example volume snippet (requires CSI driver and `SecretProviderClass` already installed/defined):

~~~yaml
volumes:
  - name: external-credentials
    csi:
      driver: secrets-store.csi.k8s.io
      readOnly: true
      volumeAttributes:
        secretProviderClass: orders-prod-credentials
~~~

A container mounts this volume into a dedicated path such as `/run/secrets/orders`. **This is a Pod fragment**, not standalone applyable YAML; it omits provider/identity definitions and specific secret items.

### 13.2. Do Not Equate CSI With Creating a Kubernetes Secret

Two distinct modes exist:

1. **Direct CSI volume mount:** the app reads from mounted files; data does not automatically have to become a Kubernetes Secret API object.
2. **Sync as a Kubernetes Secret:** depending on driver/provider features and config, a Secret object can be created for workloads consuming native Secrets.

If syncing to a native Secret is enabled, evaluate **RBAC, encryption at rest in etcd, naming/ownership, lifecycle, and namespace permissions**. Do not enable sync purely for convenience if your security goal is keeping copies out of the Kubernetes API.

### 13.3. CSI Auto-Rotation Is Not Always Enabled Everywhere

Per Secrets Store CSI Driver documentation, auto-rotation depends on version, configuration, and provider, and **is not enabled by default everywhere**. Newer supported setups rely on CSI `RequiresRepublish` and `--enable-secret-rotation`; exact behavior, polling intervals, and latency depend on driver version and kubelet.

**Important:** The driver can update mounted files or synced Secrets, **yet cannot force an application to reload**. If the app consumes env vars from a synced Secret, Pods normally require restarts; if it reads files, it must watch/reopen or perform rolling restarts per contract.

### 13.4. External Secrets Operator Differs From CSI Mounts

Another pattern uses a controller syncing secrets from external providers into **Kubernetes Secret objects**. Once a Pod mounts that Secret, volume and update semantics follow **native Kubernetes Secret volumes** (Sections 5 and 10) rather than direct CSI mounts.

Choose based on requirements:

| Criterion | Native Kubernetes Secret | Direct CSI Mount | Controller Sync From External Store |
|---|---|---|---|
| Primary source of truth | Kubernetes API object | External provider via CSI | External provider -> Kubernetes Secret |
| Secret stored in K8s API/etcd? | Yes | Not required unless sync enabled | Normally yes |
| Credentials to call provider | None in native mount flow | Provider identity/trust required | Controller/provider identity required |
| File rotation | Kubelet eventual consistency, subject to `subPath` | Driver/provider rotation enabled and tested | Controller updates Secret -> kubelet updates volume |
| App reload | Still required | Still required | Still required |
| Permissions & ops | Kubernetes RBAC/etcd | CSI/node/provider RBAC/IAM | Controller RBAC, API object permissions |

Never ascribe a feature to "all CSI drivers" or "all External Secrets controllers"; always verify the exact version, feature gates, IAM, and audit model of your chosen tool.

## 14. Docker Compose Secrets: Files Bind-Mounted Into Services

### 14.1. Linux Compose Example

~~~yaml
# compose.yaml - educational example, contains no secret contents.
services:
  orders-api:
    image: registry.example.invalid/team/orders-api:lab
    user: "10001:10001"
    read_only: true
    environment:
      DB_PASSWORD_FILE: /run/secrets/orders_db_password
    secrets:
      - orders_db_password

secrets:
  orders_db_password:
    file: ./secrets/orders_db_password.txt
~~~

Compose provides the declared secret to the service at `/run/secrets/orders_db_password`. Because `./secrets/orders_db_password.txt` **resides on the host** in this example, enforce proper ownership/permissions, exclude from Git, and protect host backups. Never assume a file becomes encrypted at rest on the host merely by being listed under Compose `secrets`.

Per current Compose documentation, file-backed secrets for Linux containers use a **bind mount of a file**; security, UID/GID, and mode semantics in Compose **differ** from Docker Swarm secrets and Kubernetes tmpfs Secret volumes.

### 14.2. Effective File Permissions

A host file with mode `0600` owned by root may be unreadable inside a container running as user 10001. Check:

- Host file owner/mode/ACLs and parent directories.
- User namespace / rootless UID mappings if enabled.
- How your Compose version/backend mounts files and supports `uid`/`gid`/`mode`; for file-backed secrets, these attributes may **not be enforced as expected** in some versions.
- SELinux labels and host policies where applicable.

Never unconditionally `chmod 0644` or `0777` to silence errors. Use proper secret provisioning, aligned service user/group ownership, or a runtime secret manager with stronger permission support.

### 14.3. `_FILE` Is an Application/Image Convention

Some applications and Docker Official Images support variables like `MYSQL_ROOT_PASSWORD_FILE` to read values from files. **Not every application** understands `_FILE` suffixes automatically; `DB_PASSWORD_FILE` works only if `orders-api` is coded to read that file.

### 14.4. Compose Rotation and Restarts Must Be Verified

Compose should not be treated as identical to Kubernetes kubelet or Swarm. Because file-backed secrets use bind mounts in this pattern, modifying the host file can behave differently depending on in-place overwrite, truncation, or atomic rename versus container mounts; the app may also retain old file descriptors or caches. **Test on your exact Compose/runtime version** and define a service recreate/restart procedure where needed.

## 15. Docker Swarm Secrets: Different Semantics From Compose

In **Docker Swarm mode**, secrets are managed Swarm objects granted to **service tasks** as mounted files. Per Docker documentation, Swarm managers distribute secret data to authorized tasks, and on Linux Swarm uses an in-memory mount for secrets—unlike host-file bind mounts in Compose.

### 15.1. Syntax Example (Swarm Lab Only)

~~~bash
# Synthetic file created in lab, readable only by lab admin.
docker secret create orders_db_v1 /path/to/lab/orders_db_v1.txt

# Illustrative Swarm service operation; do not run against production.
docker service create \
  --name orders-api-lab \
  --secret source=orders_db_v1,target=db_password \
  registry.example.invalid/team/orders-api:lab
~~~

Service tasks read the secret file at `/run/secrets/db_password` on Linux. **This command mutates Swarm state**; run only in a prepared lab cluster with authorization (`example.invalid` is not pullable).

### 15.2. Rotation via New Versioned Objects

Do not treat a Swarm secret mounted into running tasks as a normal file to edit in place. The standard workflow is:

1. Create `orders_db_v2`.
2. Update the service reference to the new secret with an appropriate overlap period.
3. Verify new tasks, readiness, and that the backend accepts the new credential.
4. Revoke v1 privileges, remove the old reference, and delete the old secret when no longer needed.

Exact `docker service update --secret-add/--secret-rm` behavior and rollouts must be tested on your Docker Engine/Swarm version. **Do not confuse** this workflow with editing a Compose file or updating a mutable Kubernetes Secret.

### 15.3. Per-Service Secret Scope

Grant secrets only to services that need to read them; never give every worker a database admin secret when each worker only needs a read-only token. Govern Swarm manager access, Raft backups, networking, registry access, and service privileges. Any task granted a secret can still read or disclose it if compromised.

## 16. Podman Secrets and Runtime Bind Mounts

### 16.1. Podman Secret Store

Podman provides `podman secret` to manage runtime secrets depending on the configured storage driver/backend. Per current Podman documentation, `podman run --secret` supports `mount` and `env` types; `mount` is the default, placing files on Linux under `/run/secrets/<name>`. Options `uid`, `gid`, and `mode` exist for secret mounts, and secret update semantics **vary across versions**.

Lab-only example:

~~~bash
# File contains a SYNTHETIC token already provisioned; never print its value.
podman secret create orders_db_password /path/to/lab/db-password.txt

# File permissions readable only by UID 10001 owner, per runtime support.
podman run --rm --pull=never \
  --user 10001:10001 \
  --secret orders_db_password,type=mount,target=orders_db_password,uid=10001,gid=10001,mode=0400 \
  orders:lab /app/check-secret-file
~~~

This command will not run verbatim without the `orders:lab` image and `/app/check-secret-file` executable; on rootless Podman, verify UID/GID mappings and actual file permissions. Podman's default secret mount mode can be broader than expected per docs (e.g., `0444`), so **set an explicit restrictive mode and verify it** rather than relying on defaults.

### 16.2. Rootless Podman Does Not Eliminate Secrets Governance

Rootless engines reduce host privileges of runtime operations in many cases, yet **do not prevent** callers running Podman under the same host user from accessing managed secrets. Separate service users and trust domains, and protect user storage, Unix sockets, and container access.

### 16.3. Manual Secret File Bind Mounts

If a runtime lacks a suitable secret store, a system may securely provision a host file and **bind-mount it read-only**:

~~~bash
# Illustrative only; host file path must have proper permissions.
docker run --rm --pull=never \
  --mount type=bind,src=/path/to/secure/db-password,dst=/run/secrets/db-password,readonly \
  orders:lab /app/check-secret-file
~~~

**Unlike managed secrets:** the source file lives on host disk, can enter backups or snapshots, and is accessible to host-privileged processes. Docker/Podman bind mounts do not provide rotation, encryption at rest, auditing, or automatic app reload.

When the host enforces SELinux, handle mount labels and access controls via distro/runtime-supported options; never disable SELinux or apply overly broad shared labels to secrets just to fix read errors.

### 16.4. Never Use `hostPath` as a Shortcut for Secrets in Kubernetes

Pods using `hostPath` to mount host credential files create node coupling, expand cross-tenant risk, and complicate rollouts and rotation. In Kubernetes, use native Secret volumes or integrated CSI/secret providers—never mount node `/etc` directories into containers.

## 17. Securing Sources, Transport, Nodes, and Data After Reading

### 17.1. Four Boundaries to Protect

| Boundary | Required Controls | Warning |
|---|---|---|
| **Secret source** | Secret manager/K8s RBAC, IAM, at-rest encryption, auditing, TTLs | Base64 is not encryption; protect backups and snapshots too |
| **Distribution** | API/CSI transport identity, TLS/mTLS, kubelet/provider authorization | Never share a single admin token across all Pods |
| **Node/mount** | Node isolation, Pod Security, file mode/owner, container-level `volumeMounts` | Root/privileged actors can bypass file modes |
| **Application** | Non-root, least privilege, egress controls, no debug leaks, rotation/revocation | Apps authorized to read secrets can still leak them if compromised |

Do not encrypt a secret only at rest and assume it cannot leak at runtime. To be usable, a secret **must become readable** to the consuming process or library; that access path is a critical attack surface.

### 17.2. RBAC for Kubernetes Secrets

`get` on a Secret reads its value; `list` and `watch` are equally sensitive because they return contents across multiple objects. Never grant broad namespace-wide Secret read access to a ServiceAccount that only calls business APIs.

~~~bash
# Checks permissions of the current account only;
# never returns Secret values.
kubectl auth can-i get secrets -n demo
kubectl auth can-i list secrets -n demo
kubectl auth can-i create pods -n demo
~~~

**Often-overlooked point:** An actor authorized to create or update Pods in a namespace can schedule a workload mounting a Secret they are forbidden to `get` directly, depending on admission/RBAC/policies. Govern **workload modification permissions** alongside Secret API permissions.

### 17.3. Pod Security and Node Privileges

Minimize runtime privileges:

- `runAsNonRoot`, appropriate UID/GID, `allowPrivilegeEscalation: false`.
- Drop unneeded capabilities; set `seccompProfile: RuntimeDefault` where supported.
- Avoid `privileged`, sensitive `hostPath`, unnecessary `hostPID`/`hostNetwork`.
- Restrict egress to valid backends; protect service accounts and workload identities.
- Do not grant broad `exec`/debug rights to users who should not access credentials.

**Note:** A compromised node or privileged workload threatens protections far beyond normal container file permissions. High-value secrets may require dedicated node pools, sandboxed runtimes, or stronger tenant boundaries.

### 17.4. Read-Only Rootfs Does Not Protect Every Mount

`readOnlyRootFilesystem: true` makes the container rootfs read-only within the security context, **but does not make every volume read-only**. Secret volumes should explicitly specify `readOnly: true`, and apps must avoid writable overlays or copying secrets to disk. Writable `/tmp` or data volumes may still exist—never copy credentials from secret mounts into them.

### 17.5. Avoid Leaving Unintended Copies

Habits to eliminate:

- `print(secret)`, `logger.debug(config)`, or dumping full process environments.
- Copying secret files into `/tmp`, persistent volumes, app caches, or unprotected crash dumps.
- Returning secret contents in HTTP errors, `/debug`, `/metrics`, or healthcheck responses.
- Passing private keys in command-line arguments or tokenized URIs (observable).
- Attaching raw secrets to OpenTelemetry spans, exception reports, or alert payloads.
- Enabling unrestricted remote debugging, JMX, or heap dumps on processes holding secrets.

To verify rotation, use **non-secret version IDs from the secret manager** or run an authorized test authentication check; never emit secrets, low-entropy token hashes, or prefixes/substrings as metrics.

## 18. Choosing Between Files, Env, CSI, and Dynamic Identity

### 18.1. Decision Matrix

| Requirement | Secret File Volume | Runtime Env | Direct CSI Mount | Dynamic Workload Identity / API |
|---|---|---|---|---|
| Avoid image baking | Yes | Yes if runtime-injected | Yes | Yes |
| App supports env only | Needs adapter or app change | Fits | Needs adapter or sync+env | Needs SDK/config support |
| Update without recreating Pod | Conditionally; app must reload | Generally no | Conditionally; feature + app reload | Depends on SDK/token lifecycle |
| POSIX file mode permissions | Yes | No | Depends on driver/provider | Not a file mount |
| Minimize K8s API copies | No if using native Secret | No if using native Secret | Possible without Secret sync | Possible |
| TLS cert/key support | Strong if app reads files | Awkward for keys/binaries | Strong if supported | Depends on client/TLS library |
| Reader access control | RBAC + `volumeMounts` + UID/GID | RBAC + process env | IAM/provider + CSI + file mode | IAM/service identity |
| Test/rollback ease | Clear with versioning | Requires restart | Must test driver/rotation | Must test TTL/retry/refresh |

**Rule of thumb:** If an application can read files, secret volumes are widely used to keep secrets out of images and reduce env exposure paths. However, whenever infrastructure supports **dynamic workload identity** instead of long-lived passwords, evaluate that first because it can remove static credentials altogether.

### 18.2. Choosing by Credential Nature

- **Database passwords:** Files or dynamic identities; plan dual credentials and connection pool management for rotation.
- **Client TLS private keys:** File/CSI mounts are ideal; enforce strict modes, monitor expiration, and reload TLS contexts.
- **Registry pull credentials:** Belong to image pull/`imagePullSecret`/registry auth paths—**not** secrets the app reads from `/run/secrets`.
- **Cloud access:** Prefer workload identity where supported instead of mounting long-lived access keys.
- **One-time bootstrap keys:** Use TTL-limited bootstrap flows; remove permanent secrets from volumes after bootstrapping.
- **Signing private keys:** Prefer KMS/HSM/remote signing services rather than mounting signing keys into broadly exposed workloads.

### 18.3. Define SLAs for Delivery and Rotation

Do not ask merely "does the file exist?" Define SLOs:

1. Is the secret source available when Pods are scheduled?
2. After rotation at the source, how long until every Pod/driver receives the new contents?
3. How long until the app uses the new secret for **new connections**?
4. How long is the credential overlap before revoking the old one?
5. If the provider API temporarily fails, can the app use a cached value within an allowed window?
6. If a secret expires, what are the fail-closed behavior, alerts, and recovery steps?

**Never hardcode a "1-second update" goal** when infrastructure relies on eventual consistency or drivers with longer refresh intervals.

## 19. Observability and Auditing Without Exposing Secrets

### 19.1. Valuable Signals

| Signal | Source | What to Distinguish |
|---|---|---|
| Pod Pending/ContainerCreating on volume | Kubernetes events, Pod status | Missing secret/wrong key vs. CSI/provider unavailable |
| Permission denied at startup | Redacted app logs, Pod security context | UID/GID/mode/LSM vs. application bug |
| Secret version changed at source | Secret manager/provider metadata | Does not prove Pods/apps adopted the new version |
| Mounted version/rotation status | Driver status/metadata or auth test | Never print raw secrets to measure |
| Spike in app auth failures post-rotation | Client/DB/API metrics | Pre/post update timing, rejected old credential, reconnect bug |
| TLS cert nearing expiry | Public certificate metadata, expiry alerts | Cert expiration vs. private key mismatch |
| Unexpected Secret API reads | Kubernetes API audit, provider audit | Legitimate ServiceAccount vs. credential abuse |
| Exec/debug into secret-bearing Pods | Kubernetes API audit, access logs | Authorized operations vs. suspicious activity |
| Restart loops | Pod/container status and runtime logs | Missing/malformed secret, permissions, or app bug |

### 19.2. Read-Only Kubernetes Inspection Commands

~~~bash
# Inspect status metadata and events only.
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo describe pod orders-api-example

# Focus on redacted application logs; may still contain sensitive details.
kubectl -n demo logs orders-api-example -c app --tail=100
~~~

`orders-api-example` is a placeholder; retrieve the real Pod name from the first command. `describe` and logs can expose sensitive details placed into metadata or error messages; inspect only in authorized environments and never post raw output to public channels.

### 19.3. Never Use Raw Secrets as Metrics

When checking "which Pods still hold the old version," **never run** `kubectl get secret ... -o jsonpath='{.data.db-password}'`, decode it, and print it to a terminal. Instead:

- Track version IDs from the secret issuer or CSI status where available.
- Monitor "new connection authenticated successfully" in server audits.
- Have applications emit a Boolean state or last-reload timestamp, **never the credential**.
- Correlate rollout revisions / Pod creation times with secret rotation events.

If direct byte verification is ever required for a special audit, use a tightly restricted procedure and confidential reporting channel—never a lab or ordinary ticket.

## 20. Troubleshooting Matrix

| Symptom | Possible Cause | Low-Risk Check | Remediation |
|---|---|---|---|
| Pod fails to start, FailedMount | Missing Secret or required key | `kubectl describe pod`; verify name/key without printing values | Provision object/key and RBAC; remain fail-closed |
| App reports `ENOENT` | Wrong path/mount, optional secret, missing dir in image | Pod spec, app path config, mount list | Fix paths and key mappings |
| App reports `EACCES` | File owner/mode/`fsGroup`/userns/LSM | `id`, `stat`, `test -r` in lab | Fix Pod/driver permissions; never broaden chmod |
| Secret API changed yet Pod file stale | `subPath`, immutable object, propagation delay | Pod spec, Secret version/timestamp, kubelet status | Use directory mount, recreate Pods, or wait per mechanism |
| File updated yet app auth still fails | Stale cache/fd, pool not reconnecting | Reload events, app metrics, backend audit | App reopen or rolling restart with overlap |
| Cert/key mismatch | Unsynchronized rotation, two reads across versions | Public cert metadata, reload timeline | Atomic snapshot/retry for cert+key pair, test TLS |
| Expired TLS cert | Missing TTL alert or failed rotation | Cert expiry metadata, driver logs | Issue new cert, deploy, and verify |
| Compose file readable on host A, fails on B | Host file ownership, bind behavior, rootless mapping | Host `stat`, runtime version, service UID | Provision file/mode/owner per host and test |
| CSI volume mount fails | Provider/IAM/driver/`SecretProviderClass` | Pod events, redacted driver logs, identity permissions | Fix provider identity/driver config cleanly |
| New CSI secret does not reach app | Rotation disabled, `subPath`-like usage, no app reload | Feature status, mounted version, app timestamp | Enable version-supported rotation and test app reload |
| Podman secret mount unreadable | Wrong UID/GID/mode/mapping | `podman secret ls` (metadata), `stat` in lab | Fix `--secret uid/gid/mode` for runtime |
| Secret leaked to logs | App/debug/trace printed payload | Redacted log audit, log source | Stop logging path, rotate/revoke, run incident response |
| Secret inside container image | Dockerfile `ARG/ENV/COPY` or builder artifact | Image/layer scanner and build review | Revoke, rebuild, remove secret from build |
| Pod edit permission without `get Secrets` | Workload mounts Secret per namespace/policy | RBAC/admission review | Restrict Pod edits, enforce admission and namespaces |

### 20.1. Five-Layer Investigation Method

1. **Source:** Secret version at provider/API, owner, and change authority.
2. **Mount:** Pod spec/CSI config, volume health, mount path, and projected keys.
3. **Identity:** UID/GID/mode/LSM and which container receives the mount.
4. **Process:** Startup/reload logic, cache/FD, TLS context, or DB connection pool.
5. **Backend:** Accepted old/new credentials, auth failures, and overlap window.

Never jump straight from `EACCES` to `privileged: true` or `runAsUser: 0` without checking all five layers first.

## 21. Responding When Secrets Are Exposed or Over-Scoped

### 21.1. Hypothetical Scenario

An unplanned debug Pod was launched mounting the production database secret and logged the token value to centralized logs. An admin noticed after logs were shipped and copied into a support ticket.

**Required actions:**

1. **Identify credential type and scope:** Read-only or admin? When does it expire? Which systems can it reach?
2. **Revoke/rotate** per playbook, maintaining overlap only within approved availability tolerances.
3. **Contain:** Restrict the debug Pod/workload and log access, halt further spread; do not destroy needed forensic evidence prematurely.
4. **Trace copies:** Kubernetes/CSI source, node mounts, log collectors, alerts, APM, tickets, backups, CI artifacts, screenshots.
5. **Investigate misuse:** API/DB audits, anomalous identity activity, egress, workload events, and exposure start time.
6. **Fix root cause:** Restrict container mounts, split Secrets by scope, tighten admission/RBAC, forbid secret logging.
7. **Re-issue secret:** Provision new credential, verify app adoption, revoke old credential, purge copies per retention policy.
8. **Post-incident:** Add monitoring, rotation drills, ownership/accountability, and incident closure criteria.

**Never treat "deleted the file from the Pod" as sufficient**, since the credential may already sit in logs, memory dumps, backups, or an attacker's hands. Revocation/rotation, auditing, and spread containment are mandatory.

### 21.2. Safe Evidence Collection

Collect timelines, Pod UID/node, Secret name/namespace/key names, version metadata, IAM principals, log access events, provider audits, and request patterns. **Never** paste raw secrets, private keys, full kubeconfigs, or token screenshots into general reports. Document uncertainties and evidence sources explicitly rather than claiming "nobody read it" from missing logs.

## 22. Design Case Study: Rootless API With Database and mTLS

### 22.1. Business Requirements

`orders-api` runs 3 replicas on Linux Kubernetes using a non-root UID, calling a database and downstream mTLS service. Goals:

- Passwords and private keys **never appear in images, Dockerfiles, static `ENV` config, or Git**.
- Each Pod receives only its own app credentials, never DB admin rights.
- Files are read-only with permissions matching non-privileged UID/GID.
- DB passwords and mTLS certs can rotate within SLO downtime limits.
- Access auditing and reload/auth monitoring exist.
- Rollbacks never restore revoked credentials improperly.

### 22.2. Control Layer Design

| Layer | Solution | Evidence |
|---|---|---|
| Source | Approved secret manager or native Secret provisioning | IAM/RBAC, auditing, TTL/rotation owner |
| Kubernetes | Dedicated namespace, Secret/CSI volume, `items` selecting only needed keys | Pod spec, Secret reference, admission |
| Identity | Non-root workload user/group, minimal service account | `securityContext`, non-printing read permission test |
| Filesystem | Read-only directory mount, no `subPath` if live rotation required | Mount metadata, app path config |
| Application | `*_FILE` contract, fail-closed, proper reload/reconnect | Startup tests, auth success metrics |
| TLS | Cert/key pair updated consistently, expiry alerts | Client handshake tests, certificate metadata |
| Network | Reach only approved DB and downstream services | NetworkPolicy/egress logs and tests |
| Monitoring | Events, provider versions, reload timestamps, error rates | ACL-protected dashboards, zero raw secrets |
| Incident | Revoke/rotate, quarantine, and evidence retention | Runbook, tabletop/drill reports |

### 22.3. Pre-Release Acceptance Matrix

| Test | Expected Result |
|---|---|
| Start with Secret present | Pod Ready; app reads file cleanly and connects to DB |
| Secret missing | Pod/app never falls back to weak default password; clear alert |
| Secret present, wrong key | Pod fails mount/start or app fails clearly per policy |
| Non-root UID | App reads file via least-privilege permissions without `chmod 777` |
| Read-only rootfs | App runs normally; secret mount remains non-writable |
| Password rotation with overlap | New connections use new password; auth errors within threshold |
| Cert/key rotation | Cert and key match; mTLS handshakes continue; private key never exposed |
| Single Pod restart | New Pod mounts valid Secret version and becomes Ready |
| CSI/provider unavailable | Fails/retries per design without disabling auth |
| Actor without RBAC/Pod edit | Cannot arbitrarily read or mount out-of-scope secrets |
| Debug/logs | Neither password nor private key logged; debug tools do not auto-mount secrets |
| Old credential revocation | Backend rejects old credential once overlap expires |

**Never mark a test PASS merely because the Secret object was created.** Tests must prove **the application genuinely consumes the secret safely** without leaking secret bytes into reports.

## 23. Safe Lab Exercises

**Scope:** All examples use non-functional synthetic credentials on authorized lab VMs or namespaces. Never create/edit production Secrets, print real Secret values, disable TLS, or grant `privileged` to bypass permission errors. Analytical exercises can be done on paper when no cluster/runtime is available.

### Lab A — From Secret Object to Specific File

Assume Secret `orders-db-credentials` contains keys:

~~~text
db-password
admin-password
service-token
~~~

The `orders-api` container needs only `db-password` and must read it at `/run/secrets/orders/db-password`.

**Tasks:**

1. Write the `volumes` block referencing `secretName: orders-db-credentials`, using `items` to select only `db-password` with `defaultMode: 0440`.
2. Write `volumeMounts` on the `app` container only, mounting the directory read-only.
3. Set `DB_PASSWORD_FILE` to the file path; never place the password in `env.value`.
4. Describe what happens if the key is missing or the Secret is not yet provisioned.
5. Explain why mounting the whole Secret into a debug sidecar is inappropriate.

**Reference Solution:**

~~~yaml
# Pod spec fragments only.
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db-credentials
      optional: false
      defaultMode: 0440
      items:
        - key: db-password
          path: db-password

# Add only to the container that needs to read it:
volumeMounts:
  - name: db-credentials
    mountPath: /run/secrets/orders
    readOnly: true

env:
  - name: DB_PASSWORD_FILE
    value: /run/secrets/orders/db-password
~~~

`volumes` belongs at the Pod level, while `volumeMounts` and `env` belong to the container. When a required Secret or key is missing, the Pod fails volume setup rather than silently falling back to a hardcoded password.

### Lab B — Non-Root Permissions and Mode 0440

Given the hypothetical state:

~~~text
Application UID: 10001
Application GID: 20001
Secret file owner: 0
Secret file group: 0
Secret file mode: 0400
Secret path: /run/secrets/orders/db-password
Application error: EACCES
~~~

**Questions:**

1. Why can't the app read the file?
2. Are `chmod 777` or running as root acceptable fixes?
3. What options exist to grant least-privilege read access?
4. Why must `fsGroup`/drivers be tested rather than editing YAML and assuming success?

**Hints:** UID/GID do not match the root owner, and mode `0400` allows only owner reads. Keep the app non-root; configure ownership/group/mode via runtime/native volumes/CSI. On Kubernetes, test `fsGroup`, `runAsGroup`, and `defaultMode: 0440` conditionally; on Podman, use `uid/gid/mode` on `--secret`. Verify with `id`, `stat`, and `test -r` without printing contents, accounting for parent directories and LSMs.

### Lab C — `subPath` and Rotation Lifecycle

Two Pods use the same mutable Secret:

~~~yaml
# Pod A: normal directory mount.
volumeMounts:
  - name: creds
    mountPath: /run/secrets/orders
    readOnly: true
~~~

~~~yaml
# Pod B: single-file mount via subPath.
volumeMounts:
  - name: creds
    mountPath: /app/config/db-password
    subPath: db-password
    readOnly: true
~~~

Suppose the Kubernetes API updates `db-password`. Do not run against real clusters in this lab.

**Questions:**

1. Which Pod can receive updates via the native volume mechanism?
2. Can a single fixed propagation time be promised across all nodes?
3. Once Pod A sees the new file, is the app guaranteed to use the new password?
4. How must Pod B change its mount architecture or lifecycle?

**Answers:** Pod A receives eventual-consistency updates depending on kubelet watch/cache/sync latency; the app must reopen/reload/reconnect. Pod B using `subPath` does not receive automatic Secret updates; switch to a directory mount or rolling recreation per policy.

### Lab D — New File on Disk Yet DB Connections Keep Old Credential

Timeline:

~~~text
10:00 Backend accepts credential V1.
10:05 Secret source updates to V2; backend temporarily accepts V1/V2.
10:06 Pod A receives file V2.
10:08 App A keeps using connection pool opened with V1.
10:10 Operator sees Kubernetes Secret is V2 and assumes done.
10:12 Backend wants to revoke V1.
~~~

**Task:** Write a verification procedure proving all **new connections** use V2 before revoking V1.

**Reference Answer:** Check app reload events/metrics, actively open new connections via an approved health/functional check, inspect backend auth audits, account for connection pool max lifetime, readiness, and replica counts; if the app lacks reload logic, perform a rolling restart respecting PodDisruptionBudget/`maxUnavailable`. Never revoke V1 at 10:12 merely because the API Secret shows V2.

### Lab E — Certificates and Private Keys Must Be Read Consistently

A Pod mounts `tls.crt` and `tls.key` in the same directory; the app reads the cert first and the key 2 seconds later. Rotation happens in between.

**Questions:**

1. What is the risk of reading the two files from different snapshots?
2. How do you verify the cert and private key match without printing the key?
3. What data helps investigate a TLS handshake failure?
4. Should certificate verification be disabled temporarily to keep traffic flowing?

**Hints:** Pairing a new cert with an old key causes a mismatch. Implement consistent snapshot loading/retries, verify cert/key match via approved tooling/SDKs without printing the private key, inspect cert metadata/expiry/handshake logs, and never disable TLS verification.

### Lab F — Comparing Native Secrets and Secrets Store CSI

A team runs an external secret provider and wants to avoid storing extra copies in the Kubernetes API when unnecessary.

**Tasks:**

1. Choose direct CSI mounts or syncing to native Kubernetes Secrets?
2. Specify minimum required IAM/ServiceAccount/provider identity.
3. Is rotation enabled automatically? Which drivers/providers support it?
4. If the app reads the file only at startup, what mechanism is still needed?
5. When the provider is unavailable, what failure mode and alerts apply?

**Hints:** Direct CSI mounts avoid creating native Secret API objects when sync is disabled. Auto-rotation depends on supported driver/provider versions and flags and must be tested; apps still require reopen or rolling restarts. Provider IAM and node/CSI components form an additional trust boundary.

### Lab G — Docker Compose and Swarm Do Not Share the Same Guarantees

Given two setups:

~~~text
Compose: secret from ./secrets/db_password.txt on host, mounted at /run/secrets/db_password.
Swarm: secret created as a Swarm object, granted to service task at /run/secrets/db_password.
~~~

**Questions:**

1. How must the Compose source file and disk backups be protected?
2. Why can't you claim Compose secrets always use encrypted tmpfs delivery like Swarm?
3. How does Swarm rotation usually update versioned secret references?
4. In both cases, does the app automatically reload after the file updates?
5. If a non-root service cannot read the file, what should you inspect?

**Hints:** Compose file sources are bind-mounted and governed by host policies; Swarm manages service-level objects with different semantics. Apps still require reload or controlled recreation. Inspect UID/GID, mode, rootless mappings, and runtime version—never `chmod 777`.

### Lab H — Rootless Podman and File Ownership

A Podman container runs as UID 10001; the default secret mount is owned by UID 0 with mode `0444`. Policy requires only the app owner to read the file.

**Tasks:**

1. Propose `--secret name,type=mount,uid=10001,gid=10001,mode=0400` per supported version.
2. Distinguish UID 10001 inside the user namespace from host UIDs in rootless mode.
3. Verify using `stat`/`test -r` in the lab without printing the value.
4. Describe who can invoke Podman under the same host user and why the runtime socket must be protected.
5. Design rotation **without assuming** updating an existing Podman secret instantly updates files in every running container/version.

**Hints:** Verify effective mode and ownership; isolate service users/trust boundaries and use lifecycle tests or recreation as needed. Rootless reduces host daemon privileges, not exposure to processes already permitted to read the secret.

### Lab I — Tabletop Incident: Secret Exposed via Debug Sidecar

An unplanned debug sidecar was added to a production Pod, mounted `/run/secrets/orders`, and logged the certificate private key to centralized logging. Meanwhile, a "pod restarted successfully" status was treated as closure evidence.

**Task:** Build a timeline and assign roles:

- Security classifies the secret and identifies who can read logs.
- Platform identifies affected containers/Pods/nodes with the volume mount and RBAC/Pod edit rights.
- Application owner plans rotation/dual credentials and reload.
- SRE verifies runtime readiness, backend auth, and rollback.
- Incident owner preserves evidence/audits, handles log copies, and concludes impact scope.

**Questions:** Why does restarting the Pod not revoke the exposed private key? When should you rotate and delete the old version? What evidence closes the incident?

**Answer:** Log readers could have copied the key; restarting does not invalidate it. Revoke/rotate per playbook, assess impact and notify affected parties, confirm the new certificate is active, tighten secret mount permissions, and ensure logs hold no residual secrets.

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Mounting as a file makes a secret completely safe." | Apps/processes permitted to read it can still leak it. |
| "Base64 in Kubernetes Secrets is encryption." | Base64 is encoding; RBAC, encryption at rest, and backup controls are needed. |
| "A secret file inside a container is an image layer." | Runtime mounts differ from image bytes, though apps could copy them into layers or other volumes. |
| "Linux Secret volumes sit on disk like PVCs." | Native K8s Secret volumes on Linux use tmpfs on nodes; etcd, backups, and providers still need protection. |
| "All containers in a Pod automatically see every Secret." | Only containers declaring `volumeMounts` receive the volume, though Pod trust boundaries still matter. |
| "`readOnlyRootFilesystem` protects every mount." | Volumes have independent permissions; read-only mounts and scopes must be verified. |
| "The default `defaultMode` lets only the app owner read." | Kubernetes defaults can be `0644`; tighten modes and verify UID/GID. |
| "Setting `fsGroup` guarantees all CSI volumes are readable." | Depends on driver, `fsGroupPolicy`, kubelet, and platform; test empirically. |
| "If unreadable, switch to root or `chmod 777`." | Fix ownership/mode/identity cleanly while keeping least privilege. |
| "Updating the Secret API object makes the app use the new secret." | Kubelet propagation, app caches, FDs, and connection pools can keep the old one. |
| "Mounting a file with `subPath` still auto-rotates." | Kubernetes Secret `subPath` mounts do not receive automatic updates. |
| "Watching the old inode always detects symlink swaps." | Watchers can miss them; watch the directory, reopen/reload, or restart. |
| "Secrets via env auto-update when the key changes." | Running process env normally stays static; restart is required. |
| "Immutable Secrets can be patched in place if needed." | Must create a new object and update workloads. |
| "Enabling CSI gives automatic rotation out of the box." | Features, drivers, and provider versions require configuration; apps must still reload. |
| "Direct CSI mounts and External Secrets controllers are identical." | One mounts directly; the other typically creates native Secret API objects. |
| "Compose secrets use the same storage as Swarm secrets." | Compose file sources commonly bind-mount; Swarm service-managed secrets have different semantics. |
| "Every app understands `_FILE` suffixes automatically." | It is only a convention; apps must implement support. |
| "Rootless Podman hides secrets from every process." | Same host user, runtime API, and authorized apps can still read them. |
| "Read-only bind mounts encrypt the host file." | Host source files, backups, and snapshots still need protection. |
| "`emptyDir.medium: Memory` is a secret manager." | It is scratch memory storage without IAM, rotation, or auditing. |
| "Restarting the Pod invalidates the old key." | Old credentials must be revoked at the issuer/backend. |
| "Scanning logs and finding no token means no leak happened." | Copies can reside in backups, metrics, traces, crash dumps, or with external actors. |
| "Kubernetes Pod edit rights are harmless without `get Secret`." | Workload creation/edit rights can mount Secrets depending on policy; govern both. |

## 25. Acceptance Checklist for Runtime File/Volume Secrets

- [ ] Secret is classified by owner, data type, permissions, TTL, and target systems.
- [ ] Secret is absent from image layers, Dockerfile `ARG/ENV`, Git, ConfigMaps, and OCI metadata.
- [ ] Secret manager / K8s API source enforces least-privilege IAM/RBAC, auditing, backup protection, and encryption at rest per policy.
- [ ] In Kubernetes, Secrets live in the right namespace and Pods reference only needed keys.
- [ ] `volumeMounts` exist only on containers that require them; excluded from unrelated debug/sidecar containers.
- [ ] Mounted to a dedicated directory, never shadowing `/app`, `/etc`, or unrelated data.
- [ ] Read-only mount, file mode/UID/GID, and parent directory permissions measured on actual nodes/runtimes.
- [ ] Application runs non-root where appropriate without `privileged`, `hostPath`, or overly broad `chmod`.
- [ ] `fsGroup` and CSI `fsGroupPolicy` verified for the active driver rather than inferred from YAML.
- [ ] Any runtime `ENV` holds only file paths; application genuinely supports the `*_FILE` contract.
- [ ] Application fails closed if the secret is missing, malformed, empty, or unreadable.
- [ ] Secret volume updates tested for eventual consistency with realistic SLOs defined.
- [ ] `subPath` avoided when automatic Secret volume updates are expected, or Pod recreation plan documented.
- [ ] File watcher/reopen and connection pool / TLS context reload tested with synthetic tokens/certs.
- [ ] When using immutable Secrets, versioned objects, rollouts, and retirement plans exist.
- [ ] When using CSI, driver/provider/auth/rotation flags and `SecretProviderClass` verified for the installed version.
- [ ] When syncing external secrets into native Secrets, Kubernetes API/etcd copies are evaluated.
- [ ] Docker Compose source files protected on host without assuming Swarm semantics.
- [ ] Docker Swarm service secrets have versioned rotation and service updates tested.
- [ ] Podman secrets have mode/UID/GID and rootless user-namespace mappings verified.
- [ ] TLS certificates and keys rotate as a matched logical pair, with expiry alerts and reload tests.
- [ ] Secrets are never copied to persistent volumes, caches, crash dumps, logs, traces, metrics, or tickets.
- [ ] Both `get/list/watch Secrets` RBAC and Pod create/edit permissions evaluated.
- [ ] Node/Pod security, egress policies, and `exec`/debug restrictions protect secret-bearing workloads.
- [ ] Monitoring surfaces mount, permission, rotation, auth, and certificate expiry errors **without printing values**.
- [ ] Dual-credential/grace-period or controlled rollout plans preserve availability per requirements.
- [ ] Runbooks cover revoke/rotate, containment, auditing, rollback, and evidence preservation on leaks.
- [ ] Lab tests use synthetic secrets without touching real credentials or production hosts.

## 26. Summary

**Delivering runtime secrets via files and volumes** keeps credentials out of images and avoids many Dockerfile `ARG`/`ENV` pitfalls. Yet this mechanism succeeds only when paired with **IAM/RBAC-protected secret sources, narrowly scoped mounts, minimal UID/GID/modes, strict app file-reading contracts, reliable rotation/reload, and backend revocation on incidents**.

On **Kubernetes**, native Linux Secret volumes use tmpfs and update via eventual consistency, whereas `subPath` and environment variables carry distinct update constraints. With **Secrets Store CSI Driver**, external providers, identities, and rotation require version-specific verification. In **Docker Compose**, host-file secrets use bind mounts with very different properties from **Docker Swarm** service secrets. **Podman** supports runtime secret mounts whose permissions and rotation vary by runtime and version. Never transfer security or lifecycle promises from one platform onto another.

In **DEVSECOPS_CONTAINER_SECURITY**, the essential question does not stop at "does `/run/secrets/db-password` exist?"—it asks: **"Who can issue and read it, where does it reside before and after mounting, which version is the application actively using, and how do we prove and revoke access if rotated or exposed?"**

## Official References

1. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, base64, tmpfs mounts, access controls, eventual updates, `subPath`, and immutable Secrets.
2. [Kubernetes — Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/): `items`, `defaultMode`, volume mounts, and file permissions.
3. [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): RBAC, encryption at rest, and risks from Pod creation permissions.
4. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `fsGroup`, and privilege restrictions.
5. [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): multi-source projected volumes, service account tokens, and mount semantics.
6. [Secrets Store CSI Driver — Introduction](https://secrets-store-csi-driver.sigs.k8s.io/introduction): direct external secret mounting, providers, and feature scope.
7. [Secrets Store CSI Driver — Usage](https://secrets-store-csi-driver.sigs.k8s.io/getting-started/usage.html): `SecretProviderClass`, CSI volumes, and sync options.
8. [Secrets Store CSI Driver — Auto Rotation](https://secrets-store-csi-driver.sigs.k8s.io/topics/secret-auto-rotation): prerequisites, versions, and rotation limitations.
9. [Docker Compose — Manage secrets securely](https://docs.docker.com/compose/how-tos/use-secrets/): secret file mounts, per-service grants, runtime vs. build-time differences.
10. [Docker — Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): Swarm secrets, service tasks, management, and rotation.
11. [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host file mounts and filesystem permissions.
12. [Podman — podman-run](https://docs.podman.io/en/latest/markdown/podman-run.1.html): `--secret`, mount/env, uid/gid/mode, and runtime semantics.
13. [Podman — podman-secret-create](https://docs.podman.io/en/latest/markdown/podman-secret-create.1.html): secret creation and storage drivers.
14. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): sensitive data governance in container security.

> **Implementation note:** Flags, file permissions, volume drivers, `fsGroup`, Secret updates, CSI auto-rotation, and rootless behavior vary across OSes, Kubernetes/kubelet, CSI providers, Docker/Compose/Swarm, and Podman versions. Every Secret change on real systems must be approved and backed by rollback, revocation, and monitoring plans. Lesson examples use only placeholders or synthetic secrets; never print or commit production credentials.

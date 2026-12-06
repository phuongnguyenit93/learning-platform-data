# Distinguishing Base64 Encoding from Data Encryption

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners explore Kubernetes orchestration mechanics from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, while practicing deploying, updating, monitoring, and troubleshooting cluster workloads based on **desired state** and **safe operations**.

Within the **Secret** chapter, this lesson addresses a very common security misconception: **the fact that a value is represented in base64 inside a Kubernetes Secret YAML does not mean that the value is cryptographically encrypted**.

After this lesson, you will be able to:

1. Distinguish between **encoding (data representation)**, **encryption (cryptographic protection)**, and **hashing**.
2. Explain how Kubernetes handles `Secret.data`, `Secret.stringData`, and Secret types such as `Opaque` or `kubernetes.io/tls`.
3. Trace Secret data along the path from deployment tools to the **API server, etcd, kubelet, and containers**, identifying which protection layer is needed at each step.
4. Correctly interpret TLS in transit, **encryption at rest** for API resources, and KMS-backed solutions.
5. Identify secret exposure paths via RBAC, Git, shell history, logs, process environments, containers, and backups.
6. Practice with **completely non-sensitive dummy values**, compare Secrets consumed via environment variables versus volumes, and verify Secret updates.

> **Safety rule:** Do not use real passwords, tokens, or certificates in examples, do not commit real Secrets to Git, and do not paste `kubectl get secret -o yaml` output from production into tickets, chat, or CI logs. This lab uses only dummy strings such as `demo-only-not-real`.

## 1. Encoding Is Not Encryption

### 1.1. Base64 Is for **Representing Bytes**, Not Keeping Secrets

**Base64 encoding** converts a sequence of bytes into a text-friendly character set suitable for JSON, YAML, or text-based protocols. It has the following properties:

- Both sides can **encode** and **decode** without needing a secret key.
- Anyone who can read the base64 string can decode it to recover the original bytes.
- It is a reversible transformation following a standard representation; it guarantees neither confidentiality, integrity, nor authentication.
- Some base64 strings have trailing `=` characters for padding, but this symbol carries **no** security meaning.

Example in Bash using a public lab value:

```bash
# Public dummy string; this example contains no real credentials.
printf '%s' 'demo-only' | base64
# ZGVtby1vbmx5

printf '%s' 'ZGVtby1vbmx5' | base64 --decode
# demo-only
```

Depending on the operating system, the decode flag may be `base64 -d`, `base64 --decode`, or `base64 -D`. The core point: **no password or decryption key is required**.

If an attacker reads `data.password: ZGVtby1vbmx5`, the attacker does not have to break cryptography—they simply decode it. Therefore, calling base64 "encrypting passwords in a Secret" without clarification creates a **false sense of security**.

### 1.2. Encryption Requires a **Key** and a Protection Algorithm

**Encryption** transforms plaintext into ciphertext using an appropriate algorithm and key. A party without access to the decryption key cannot simply run a base64 decode command to recover the plaintext.

Examples of distinct protection mechanisms:

- **TLS** encrypts traffic in transit between clients and the Kubernetes API server when authentication/connections are configured properly.
- **Encryption at rest** on the API server, when enabled for Secrets, encrypts values stored in etcd.
- **KMS** integrates key management and data encryption with a key management system, depending on cluster architecture and version.

Encryption does not solve every risk on its own: an application still needs to use the data in **readable form** at some point; identities with API permission to read a Secret can also retrieve its contents via the API. Key protection, access controls, backups, and runtime environments still need hardening.

### 1.3. Hashing Also Differs from the Two Mechanisms Above

**Hashing** produces a digest, commonly used for data verification or storing a **password verifier** when paired with a proper password-hashing algorithm, salt, and brute-force-resistant settings.

| Mechanism | Directly Reversible? | Requires Secret Key to Recover Plaintext? | What Is It Used For? |
| --- | --- | --- | --- |
| **Base64 encoding** | **Yes**, direct decode | **No** | Representing bytes as text |
| **Encryption** | Yes, if given the proper key/method | **Yes**, by security design | Keeping data confidential at rest/in transit |
| **Password hashing** | No "decryption" operation to recover original password | Not in the sense of a decryption key | Verifying passwords without storing plaintext |

Do not use base64 to store user passwords as if it were a hash. Nor should you treat a general-purpose hash (like raw SHA-256 directly on a password) as a complete password storage solution; applications require an appropriate password hashing mechanism such as Argon2id, bcrypt, or scrypt per organizational standards.

**Summary:** base64 answers "**how are bytes represented?**"; encryption answers "**who can read the data?**"; password hashing answers "**how do we verify a secret without storing it?**".

## 2. What Does a Kubernetes Secret Contain?

`Secret` is an API object, typically belonging to **one namespace**, used to store small amounts of data such as application passwords, tokens, TLS certificates, Docker registry credentials, or other sensitive data.

A Secret can be referenced by a Pod to populate environment variables, mount as files, or serve built-in features (such as image pulls). Kubernetes Secrets have a size limit of **1 MiB per Secret object**; do not use them as a large file store or database.

### 2.1. `data`: Values in Base64 Representation

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-secret
  namespace: secret-lab
type: Opaque
data:
  example: ZGVtby1vbmx5
```

Here `example` is the key name; `ZGVtby1vbmx5` is the base64 representation of `demo-only`. **No encryption layer is created simply because the value is placed in `data`.**

This YAML contains an encoded representation string that anyone with read access can decode. A Git file containing base64 `Secret.data` is no better protected just because it is harder for humans to read at a glance.

### 2.2. `stringData`: Convenient Plaintext Input

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-secret
  namespace: secret-lab
type: Opaque
stringData:
  example: demo-only
```

`stringData` allows submitting values as ordinary strings; **the API server converts that content into the corresponding Secret data when writing the object**. When reading the object back from the API, the returned value normally appears under `data` in base64 rather than remaining an independently readable `stringData` copy.

Key differences:

| Field | When Writing the Manifest | When Reading the Secret Back | Risks to Remember |
| --- | --- | --- | --- |
| `data` | Must provide base64-encoded values | API returns data as base64 strings | Decodable; Git/CI logs can still expose data |
| `stringData` | Write strings directly | API stores/displays under `data` | Plaintext appears directly in manifests and apply tooling |

These two fields do not represent two security levels. `stringData` is convenient for creating Secrets and demos, but it does not work well with some **server-side apply** workflows; in production, choose a tested Secret governance flow rather than assuming you can commit `stringData` values to Git.

### 2.3. When the Same Key Appears in Both `data` and `stringData`

At the API level, if you supply the same key in both fields, the content from `stringData` **takes precedence** when processing the Secret. This can cause the final configuration to differ from the base64 value that reviewers looked at.

Avoid mixing both definitions for the same key. Use a single clear creation/rotation flow and inspect the final object with safe tools, without **exposing real Secret values just to "verify"**.

### 2.4. Secret Types Do Not Turn Base64 into Encryption

Common `type` values:

| Secret Type | Typical Purpose | Notes |
| --- | --- | --- |
| `Opaque` | Arbitrary key/value pairs | Imposes no application security schema |
| `kubernetes.io/tls` | TLS certificate and private key | Typically uses `tls.crt` and `tls.key`; protecting the private key is mandatory |
| `kubernetes.io/dockerconfigjson` | Container registry credentials | Contents still need protection from logs/Git/misconfigured RBAC |
| `kubernetes.io/basic-auth` | Plaintext username/password | Does not automatically implement HTTP authentication for the application |
| `kubernetes.io/ssh-auth` | SSH key | Potential private key exposure must be controlled |
| `bootstrap.kubernetes.io/token` | A token type for node bootstrapping via appropriate mechanics | Not intended for holding general application secrets |

These types help the API and workloads understand **structure and intent**, without changing the rule that data must be protected through access controls, TLS, encryption at rest, and sound operations.

For ServiceAccounts, modern Kubernetes generally prefers **short-lived/bound** tokens via TokenRequest and projected service account tokens rather than automatically creating long-lived token Secrets for every ServiceAccount. Do not misattribute all token risks to the Secret format.

## 3. Which Layers Does Secret Data Pass Through?

A Secret can travel from a developer to the cluster along the following path:

```mermaid
flowchart TD
    A["Credential source / secret management system"]
    B["CLI, GitOps, CI/CD, or external secret controller"]
    C["Kubernetes API server\nTLS + Authentication + Authorization"]
    D[("etcd\nEncryption at rest if configured")]
    E["Kubelet on the node running the Pod"]
    F["Pod: secret volume / env / image pull"]
    G["Application handles required plaintext values"]
    A --> B
    B -->|"API request over TLS"| C
    C -->|"Writes API resource"| D
    D -->|"Reads via API server"| C
    C -->|"Values delivered to node per valid permissions"| E
    E --> F --> G
```

Protection layers do not substitute for one another:

1. **Source/CI/CD:** secrets must not be committed, printed to logs, or baked into images.
2. **Connection to the API server:** use TLS and verify endpoint identity; protect client kubeconfigs/credentials.
3. **Kubernetes API:** authentication, RBAC, and admission determine who can create, modify, read, or expose Secrets via workloads.
4. **etcd:** if encryption at rest is configured for the relevant resource type, bytes written to the storage layer are protected according to the chosen provider.
5. **Node/kubelet:** host access, data transferred to the node, and how kubelet presents Secrets to containers must be restricted.
6. **Application:** must protect the secret **after it has been decoded for use**, avoiding logs, debug endpoints, crash dumps, or sending it over unencrypted connections.

**A missing layer is not automatically compensated by another.** For example, TLS protects traffic in transit but does not encrypt Secret copies already sitting in Git; encryption at rest protects data stored in etcd but does not stop an account with `get secrets` from reading it through the API.

## 4. Encryption at Rest for Secrets in etcd

### 4.1. Why Protect Data at Rest?

The API server stores cluster state in **etcd**. A Secret is an API resource, and its contents can reside in the control plane's storage system. Relying solely on base64 `data` allows anyone with a copy of the etcd data to decode that representation.

Kubernetes supports **encryption at rest** via configuration on the **API server**, applied to the resource types specified in that configuration. Depending on the environment (kubeadm, self-managed Kubernetes, managed Kubernetes), this mechanism **may or may not be enabled**; never assume every cluster encrypts Secrets in etcd just because an object of kind `Secret` was created.

When configured properly:

- The API server encrypts applicable data **before writing** it to etcd.
- When an authorized client reads a Secret via the API, the API server returns the value in the API format (usually base64 `data`), meaning an authorized client still receives the **original content bytes after decoding**.
- The provider configuration, keys, provider order, and key rotation workflow determine the protection level at rest.
- Backups/snapshots, logs, data stored outside the API server, and secrets that existed before encryption was enabled must be assessed separately.

**Do not modify control plane encryption configuration as part of this lab.** Misconfigurations can prevent the API server from decrypting stored data or cause severe outages. Cluster administrators need runbooks, backup/restore testing, key management, and version-appropriate migration/rotation procedures.

### 4.2. KMS and Key Management Patterns

Kubernetes can use supported **encryption providers** in the API server configuration; integrating with a **Key Management Service (KMS)** separates key management from application components and supports key governance policies.

Distinctions to keep straight:

| Mechanism | What Does It Defend Against? | What Does It Not Defend Against Alone? |
| --- | --- | --- |
| Base64 `data` | Byte representation in YAML/JSON | Unauthorized reading of values |
| TLS API client ↔ API server | Eavesdropping/tampering in transit when properly authenticated | Secrets leaked in Git, overly broad API rights, plaintext in Pods |
| Encryption at rest API server ↔ etcd storage | Reading raw etcd data if attacker lacks the proper key | Valid clients allowed to `get`, compromised Pods, other plaintext copies |
| KMS key management | Supports key protection/rotation/governance by design | Automatically authorizing per-Secret access for all users or stopping apps from logging credentials |
| RBAC | Restricts who can call APIs or manipulate workloads | Encrypting bytes in etcd, controlling TCP traffic between Pods |
| Secret volume/env | Delivers values to Pods as requested | Turning plaintext into data that cannot be leaked inside the container |

In managed environments, check your provider's documentation and actual guarantees for encryption at rest and key access controls. Saying "KMS is enabled" does not prove every backup, replica, and third-party system is encrypted under the same policy.

### 4.3. Key Rotation Is Not Credential Rotation

Two activities are frequently confused:

- **Rotating the etcd/KMS encryption key:** replaces the key used to protect stored data. Application credentials (such as a database password) may still retain the **same value**.
- **Rotating an application secret:** replaces the password/token/private key that an application uses to connect to another system. Requires coordination with the target system, workloads, and transition windows.

If a database password has leaked, rotating only the encryption-at-rest key **does not revoke** the leaked password. Conversely, changing the application password does not automatically ensure old etcd backups are protected under the new key configuration.

## 5. Base64 in Git, Manifests, and CI/CD Is Still Secret Exposure

A manifest like:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: prod-db-credential
type: Opaque
data:
  password: YW55b25lLWNhbi1kZWNvZGU=
```

contains only a **non-sensitive illustrative string**, yet it demonstrates that anyone reading the repository can decode the data. Committing base64 `Secret.data` to Git introduces risks:

- Values can persist long-term in **Git history**, even after deleting a commit or file at `HEAD`.
- CI/CD systems may record manifests, patches, diffs, command-line arguments, or stderr in logs.
- Artifacts, caches, backups, and workspace copies may retain the data.
- Personnel with repo read access who should not know production credentials can decode the contents.
- Simple secret scanners may miss an encoded representation; never use base64 to "bypass" a scanner.

### 5.1. Safer Ways to Manage Secrets

Depending on your organization, you can use:

- **An external secret management system** and an integrated controller to provision/rotate Secrets or deliver data when needed at runtime.
- **GitOps secret encryption** backed by key management (such as Sealed Secrets or SOPS depending on the chosen architecture): store **true ciphertext** in Git and manage decryption keys/capabilities at the proper trust boundary.
- **Secrets Store CSI Driver** or equivalent solutions to provide values from a secret manager to Pods by policy, paying attention to whether syncing copies into Kubernetes Secrets is enabled.
- **CI/CD secret variables** and identity-based access, avoiding writing credentials to artifacts or printing them to output.

Every solution involves trade-offs around auditing, rotation, blast radius, secret manager availability, versioning, and startup dependencies. **No solution allows an application to use a password without plaintext ever existing in memory or runtime.**

### 5.2. Ways Secret Creation Can Leak via CLI

Syntax illustration command:

```bash
# Use dummy strings only. Never pass real passwords after --from-literal on shared machines.
kubectl create secret generic demo-credential \
  -n secret-lab \
  --from-literal=username=demo-user \
  --from-literal=password=demo-only-not-real
```

`--from-literal` is handy for labs, but with real credentials it risks ending up in **shell history**, process arguments, terminal recordings, or pipeline logs.

Creating from `--from-file` avoids placing plaintext directly in command-line arguments, **but the input file itself remains sensitive** and must have controlled file permissions, encrypted storage, and proper cleanup per policy. Using an appropriate secret provisioning system is generally better than keeping temporary plaintext files on personal machines.

Never enable shell debug mode `set -x` around real Secret creation/rotation commands; never run `kubectl get secret ... -o json` and push the raw output to shared observability tools.

## 6. RBAC and Namespaces: Who Can Read a Secret?

Secrets are usually **namespaced** resources: `secret/demo-credential` in `secret-lab` is distinct from a Secret with the same name in another namespace. However, a namespace **does not automatically create a complete security boundary**; API read access depends on authentication, RBAC, admission, and other administrative rights.

### 6.1. Sensitive Permissions to Evaluate

To read a Secret by name, an identity typically needs the `get` verb on the `secrets` resource in the corresponding namespace. `list` or `watch` permissions on Secrets can expose the data of **multiple** Secrets, not just metadata.

```bash
# Permission-check commands; they do not print Secret values.
kubectl auth can-i get secrets -n secret-lab
kubectl auth can-i list secrets -n secret-lab
kubectl auth can-i watch secrets -n secret-lab
kubectl auth can-i get secret/demo-credential -n secret-lab
```

If a team only needs to inspect Secret **names** for diagnostics, granting `list secrets` can be overly broad because the API response includes `data`. Design narrow permissions, dedicated service accounts, and observability tools that do not disclose values.

### 6.2. Pods Reading Secrets via Volumes Do Not Need API `get secret` Permission

This is a subtle point:

1. A user or deployment tool creates a Pod referencing a Secret.
2. Kubernetes/kubelet fetches the Secret via system mechanisms when the Pod needs it.
3. The container reads the data provided via files or env vars.

**An application does not need a Role granting `get secrets` through the Kubernetes API** merely to read a properly mounted Secret file. Thus, granting a Pod's ServiceAccount `list/get secrets` to "make Secret mounting work" is usually **unnecessary** and widens the attack surface.

Conversely, an identity permitted to **create/edit Pods or exec into Pods** can have multiple indirect paths to access Secret values used by Pods, depending on admission, Pod Security, workload permissions, and isolation. When auditing Secret access, **do not** look only at `get secrets`.

### 6.3. Example Role Restricted to Reading One Specific Secret

If a controller genuinely needs to call the API to read a specific Secret, you can scope it with `resourceNames`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-secret
  namespace: secret-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["demo-credential"]
    verbs: ["get"]
```

**This is only a Role definition and grants permissions to no one yet**; a RoleBinding pointing to an approved subject is required. Avoid granting namespace-wide `list/watch` if the controller only needs `get` on one known object name. Roles and RoleBindings do not encrypt data; they only restrict API access according to granted permissions.

## 7. How Are Secrets Injected into Pods?

The two most common methods are **environment variables** and **Secret volumes**.

### 7.1. Using Secrets as Environment Variables

```yaml
containers:
  - name: app
    image: busybox:1.36
    env:
      - name: DB_PASSWORD
        valueFrom:
          secretKeyRef:
            name: demo-credential
            key: password
```

When the container starts, the Secret value is loaded into the process **environment**. Risks include the application printing env vars during debugging, crash dumps, traces, or process-state inspection commands.

**Important:** When a Secret object is modified, the environment of **running containers is not updated automatically**. For an application using this method to pick up new values, the container/Pod must be restarted or rolled out in a controlled manner.

### 7.2. Mounting a Secret as Files

```yaml
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: credential-files
        mountPath: /etc/demo-credential
        readOnly: true
volumes:
  - name: credential-files
    secret:
      secretName: demo-credential
```

Kubelet exposes Secret keys as corresponding files inside the mount, such as `/etc/demo-credential/password`. On Linux, Kubernetes commonly backs Secret volumes with in-memory storage (such as `tmpfs`) and protects them via node/kubelet mechanisms; do not assume this covers all operating systems/runtimes or eliminates every exposure path.

**Conditional updates:** Normal Secret volumes can be updated by kubelet when a Secret changes, but synchronization is **eventual** (subject to delay) and **the application must re-read the file** to use the new value. Mounting via `subPath` **does not receive automatic updates** via the same mechanism.

### 7.3. Comparing the Two Consumption Methods

| Criterion | Env from Secret | Secret Volume |
| --- | --- | --- |
| How the app receives data | Value in environment variable at container startup | Reading files at mount path |
| Secret changes while Pod runs | Env value **does not auto-update** | Kubelet can update file content after a delay for normal mounts |
| Does the app auto-reload? | Usually requires restart/redeploy | App must re-read or have a reload mechanism |
| Exposure risks | Printing env, process dumps, logs, debugging | File read permissions, mount errors, logging file contents |
| Access scope | Per configured container injection | Per configured container volume mount |
| When to use | Apps reading config once at startup with a rollout plan on rotation | Apps supporting file/certificate reload or requiring specific file permissions |

There is no universal "volumes are always safer than env" rule across all threat models. What matters is least privilege inside the container, ensuring the app does not log values, and testing the rotation/reload mechanism.

### 7.4. Missing Key or Nonexistent Secret

If a Pod references a required Secret or key that does not exist yet, kubelet may report `CreateContainerConfigError` or a mount error, preventing the Pod from running normally. Check with:

```bash
kubectl get secret demo-credential -n secret-lab
kubectl describe pod POD_NAME -n secret-lab
kubectl get events -n secret-lab --sort-by=.metadata.creationTimestamp
```

There is no need to print the password value to verify **whether the Secret exists, whether names/keys are accurate, and whether the namespace matches**. `optional: true` fields on Secret references allow startup to proceed when a Secret/key is absent, but should only be used when the application genuinely tolerates missing configuration.

## 8. Rotation: Changing a Credential Is More Than Editing `Secret.data`

A credential rotation cycle requires coordinating the **issuing system, Kubernetes Secret, and consuming application**.

Database password example:

1. Evaluate whether the target system supports **two valid credentials simultaneously** during transition.
2. Create the new credential in the secret manager and restrict who can view it.
3. Update the Secret via an approved workflow or use a new Secret version/name.
4. Ensure the application **reloads** the value: roll out Pods if using env; reload files or restart if using mounts when the app does not support hot reload.
5. Verify the application genuinely connects using the new credential.
6. Revoke the old credential once no clients are using it, then verify logs/backups/traces did not capture unexpected plaintext.

**Never revoke the old credential before the new workload is ready**, unless responding to an active key-compromise incident requiring emergency action. Conversely, do not leave the old credential active indefinitely just because "the Secret was already edited."

### 8.1. Mutable vs. Immutable Secrets

Kubernetes supports `immutable: true` on Secrets. With this setting, Secret data cannot be edited like a normal mutable Secret after creation; changing versions typically requires creating an appropriate new object and switching references / rolling out as planned.

`immutable` helps prevent accidental edits and improves watch/kubelet behavior at scale, yet it **does not add encryption to data**, does not replace RBAC, and does not prevent deletion by authorized identities.

### 8.2. Using Checksum Annotations to Trigger Rollouts When Needed

For Deployments consuming Secrets via env, updating a Secret **does not cause the Deployment to create new Pods**. A common pattern in Helm/GitOps is placing a **checksum of securely managed data** in `spec.template.metadata.annotations` so that when the source secret changes, the Pod template changes and triggers a rollout.

Notes:

- The annotation is purely a **template-change signal**; it is not a place to put plaintext or Secret values.
- The workflow must actually recompute the checksum and apply the Deployment when the Secret changes; Kubernetes **does not calculate checksums automatically**.
- Hashes/identifiers must not be chosen in a way that leaks low-entropy content; evaluate metadata/logging policies.
- A rollout does not prove the new credential works; a smoke test is still required.

## 9. Hands-On: Seeing Firsthand That Base64 Does Not Protect Content

This lab has three goals: create a Secret using `stringData` with dummy data, see the API return base64 `data`, and then observe the difference between **env** and **file mounts** when the Secret is updated.

### 9.1. Safe Preparation

Requires a lab cluster, a dedicated namespace, permissions to create Secrets/Pods, and the ability to pull the `busybox:1.36` image. Examples use **public, non-sensitive values**:

```text
username = demo-user
password = demo-only-not-real
```

Check your context to avoid modifying the wrong cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create secrets -n default
kubectl auth can-i create pods -n default
kubectl create namespace secret-lab
```

If `secret-lab` already exists and holds someone else's resources, **do not use or delete that namespace**. Choose your own lab namespace and update the namespace name in the manifests/commands below.

### 9.2. Create a Secret Using `stringData`

Create `demo-secret.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-credential
  namespace: secret-lab
  labels:
    lesson: secret-base64
type: Opaque
stringData:
  username: demo-user
  password: demo-only-not-real
```

Apply it:

```bash
kubectl apply -f demo-secret.yaml
kubectl get secret demo-credential -n secret-lab
kubectl describe secret demo-credential -n secret-lab
```

Normally `kubectl describe secret` displays key names and byte sizes rather than printing plaintext. However, "not seeing the password in `describe` output" **does not prove the Secret is encrypted**.

### 9.3. Observe the API Returning Base64 and Decode the Dummy String

Only for this Secret containing **non-sensitive demo data**:

```bash
kubectl get secret demo-credential -n secret-lab \
  -o jsonpath='{.data.username}{"\n"}'

kubectl get secret demo-credential -n secret-lab \
  -o yaml
```

You will see the `username` key represented under `data` in base64, equivalent to:

```text
ZGVtby11c2Vy
```

Verify:

```bash
printf '%s' 'ZGVtby11c2Vy' | base64 --decode
# demo-user
```

This is direct proof that **anyone with API permission to read Secrets can recover the plaintext**, even when encryption at rest is enabled in etcd. **Never run these print/decode commands against real credentials in tickets, recorded terminals, or CI pipelines.**

### 9.4. Create a Pod Using Both env and a Secret Volume

Create `secret-consumer.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-consumer
  namespace: secret-lab
  labels:
    lesson: secret-base64
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      env:
        - name: DEMO_USERNAME
          valueFrom:
            secretKeyRef:
              name: demo-credential
              key: username
      volumeMounts:
        - name: credential-files
          mountPath: /etc/demo-credential
          readOnly: true
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: credential-files
      secret:
        secretName: demo-credential
```

Two Secret consumption paths in the same Pod:

- Env var `DEMO_USERNAME` pulled from key `username`.
- Files `/etc/demo-credential/username` and `/etc/demo-credential/password` created by the secret volume.

`automountServiceAccountToken: false` is set because the lab container does not call the Kubernetes API directly. Mounting a Secret **does not require** the container to have `get secrets` permission in its ServiceAccount RBAC.

Apply and observe:

```bash
kubectl apply -f secret-consumer.yaml
kubectl wait --for=condition=Ready pod/secret-consumer \
  -n secret-lab --timeout=120s

kubectl describe pod secret-consumer -n secret-lab
```

Because all values are **dummy data** in this lab, you can print them to verify:

```bash
kubectl exec -n secret-lab secret-consumer -c reader -- \
  sh -c 'printf "env=%s file=%s\n" "$DEMO_USERNAME" "$(cat /etc/demo-credential/username)"'
```

Expected output:

```text
env=demo-user file=demo-user
```

**Do not** copy this `cat`/`printf` pattern into production with real secrets: values can be captured in logs, history, or terminal recordings.

### 9.5. Update the Secret and Compare env vs. Volume

Using dummy values only, patch the Secret:

```bash
kubectl patch secret demo-credential -n secret-lab \
  --type=merge \
  -p '{"stringData":{"username":"demo-user-v2","password":"demo-only-rotated"}}'
```

Wait for kubelet to sync the standard volume (there may be a delay), then inspect:

```bash
kubectl exec -n secret-lab secret-consumer -c reader -- \
  sh -c 'printf "env=%s file=%s\n" "$DEMO_USERNAME" "$(cat /etc/demo-credential/username)"'
```

Expected output after the volume syncs:

```text
env=demo-user file=demo-user-v2
```

Key observations:

1. The environment of the **running container still retains its startup value**.
2. A normal Secret volume **can be updated after a delay**.
3. An application that reads the file once at startup may continue using the old data even after the file changes; a reload mechanism is needed.

If the file does not update immediately, verify the Pod/Secret and mount path and wait for kubelet sync; do not conclude the Secret failed to update after checking just a few seconds later. If you use a `subPath` mount for a single file, this automatic update mechanism **does not work** the way a normal Secret mount does.

### 9.6. Why API Reads and Encryption at Rest Do Not Contradict Each Other

Learners sometimes ask: "If etcd is encrypted, why can `kubectl get secret` still read it?"

Because they are **two separate layers**. The API server is responsible for storing and retrieving data as configured, and once a caller passes **authentication + authorization** to read a Secret, the API server serves the data over HTTPS according to the Secret API schema. Base64 in `data` is purely a representation format and tells you nothing about how etcd stores it on disk.

This lab **does not prove whether your cluster has encryption at rest enabled or disabled**; that must be verified against control plane/infrastructure configuration via administrative procedures.

### 9.7. Clean Up Lab Resources

```bash
kubectl delete pod secret-consumer -n secret-lab
kubectl delete secret demo-credential -n secret-lab

# Only delete the namespace if you created it yourself and nothing needs to be kept.
kubectl delete namespace secret-lab
```

Do not run the namespace deletion command if other workloads exist inside it. If sharing a namespace, delete only the demo Pod and Secret. The `demo-secret.yaml`/`secret-consumer.yaml` manifests on your local machine contain only dummy values; for real credentials, separate policies govern files, artifacts, and history.

## 10. Common Secret Exposure Scenarios

### 10.1. "It's already base64, so it's safe to commit to Git"

**False.** Anyone with repository read access can decode it; Git history and artifacts retain the data even after the file is deleted in a newer commit.

**How to handle:** Never commit plaintext or base64 of real credentials. Use a secret management system or true encryption for GitOps. If accidentally committed, **rotate the credential** first; deleting the file or scrubbing history only reduces further exposure afterward.

### 10.2. "Encryption at rest is enabled, so users with `get` cannot see it"

**False.** Encryption at rest protects bytes stored in etcd within its configured scope. A caller permitted by RBAC to read a Secret still receives the data via the API and can decode it.

**How to handle:** Design least-privilege RBAC, restrict RoleBindings/ClusterRoleBindings, protect kubeconfigs, and audit sensitive actions.

### 10.3. "The app lacks `get secrets`, so it cannot leak mounted Secrets"

**False.** The app reads mounted files/env inside the container by design, without needing API `get secret` permission. If the Pod is compromised, an attacker can access whatever data the container can read.

**How to handle:** Pod Security, container `securityContext`, file and mount permissions, restricting network egress per policy, controlling exec/debug access, and credential lifecycles.

### 10.4. "When a Secret changes, every container uses the new value immediately"

**False.** Running containers' env vars do not change; volumes update after a delay, yet apps must reload, and `subPath` does not receive automatic updates.

**How to handle:** Define a rotation plan tailored to how the Secret is consumed, verify readiness/rollouts, and confirm the old credential is revoked.

### 10.5. "Keeping Secrets in a namespace gives complete isolation"

**False.** Namespaces organize API objects; cross-namespace RBAC, Pod creation/exec rights, operators, or `cluster-admin` can broaden access. Nodes, kubelet, and the control plane are also shared components.

**How to handle:** Evaluate full trust boundaries, API permissions, admission controls, NetworkPolicies, and node hardening. When stronger tenant isolation is required, consider separate clusters per your threat model.

### 10.6. "KMS encryption automatically protects backups, shell history, and logs too"

**False.** KMS/encryption at rest operates within its integration scope; an environment dump, screenshot, Git patch, or pipeline artifact containing plaintext sits **outside** that scope.

**How to handle:** Inventory everywhere data flows, encrypt backups, redact logs, enforce revocation procedures, and restrict key access.

## 11. Quick Diagnostic Table

| Symptom | Causes to Consider | Checks / Remediation |
| --- | --- | --- |
| Pod `CreateContainerConfigError` | Required Secret/key does not exist, wrong namespace, or bad reference | `kubectl describe pod` and Events; `get secret` to check name/key without printing values |
| Pod stuck in `ContainerCreating` | Secret volume, kubelet, CSI/mount, or node issue | Pod Events, node status, driver/projection for the environment |
| App receives old password after rotation | Env does not update on running containers; app caches values | Check consumption method; perform controlled rollout/reload |
| Secret volume does not show new value yet | Kubelet sync delay, Secret unchanged, `subPath` used | Inspect Pod spec, Secret `resourceVersion`, mount mode; do not expose values |
| `kubectl get secret` returns `Forbidden` | Missing RBAC permissions in namespace or wrong context | `kubectl config current-context`, `kubectl auth can-i`, RoleBindings |
| Secret has `data` with seemingly random characters | Base64 representation | Safe to decode for dummy data; in production, do not print to logs |
| Application leaks token in logs | App prints env, config, exceptions, or headers | Revoke token, reduce logging, redact, inspect artifacts, and audit |
| Encryption at rest enabled yet API still reads Secret | Normal: authorized callers are served data by the API server | Restrict RBAC; encryption at rest does not replace authorization |
| After changing Secret, Service still returns errors | Workload has not reloaded, downstream credential not rotated in sync | Check rollout, redacted app logs, readiness, and target system |
| Secret deleted, yet volume or data remains elsewhere | Pods/runtime/backups/caches or copied files have independent lifecycles | Audit copies, revoke credential—do not just delete the API object |
| Pod restarts when Secret changes | Likely triggered by a reloader/operator or Pod template change, not default behavior for all Secrets | Check Deployment events, annotations, and reconciliation tools |

Commands that **mostly read metadata only** for investigation:

```bash
kubectl config current-context
kubectl get secrets -n NAMESPACE
kubectl describe secret SECRET_NAME -n NAMESPACE
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get events -n NAMESPACE --sort-by=.metadata.creationTimestamp
kubectl auth can-i get secrets -n NAMESPACE
```

**Caution:** `kubectl get secret -o json/yaml`, `kubectl exec ... printenv`, `kubectl logs`, and debug commands inside a Pod can expose real values if printed by the app or tooling. Share only reviewed metadata/status; never print a password to prove an RBAC issue.

## 12. Layered Secret Protection Checklist

- [ ] **Secret source:** Real secrets are never in source code, images, public ConfigMaps, or Git as plaintext/base64.
- [ ] **Format:** Everyone on the team understands base64 `data` is encoding and `stringData` is plaintext input; neither is encryption.
- [ ] **In transit:** Client–API server communication uses authenticated TLS; kubeconfigs/tokens and certificates are protected.
- [ ] **API permissions:** Control `get/list/watch` Secrets as well as Pod creation, exec/debug, RoleBindings, and ClusterRoleBindings.
- [ ] **At rest:** Verify encryption at rest for Secret resources per cluster policy; manage KMS/keys and backups separately.
- [ ] **Namespaces:** Secrets live in the right namespace; do not treat namespaces as the sole security boundary.
- [ ] **Pods:** Each container receives only the Secrets it needs; avoid automounting API tokens when not calling the Kubernetes API.
- [ ] **Runtime:** Minimize container privileges, restrict sensitive exec/logging, protect Secret files and credentials in memory.
- [ ] **Updates:** Know whether apps use env or mounted files; test reload, `subPath`, and rollout strategies.
- [ ] **Rotation:** Plan synchronized credential updates across both the issuing system and applications; revoke old values at the right time.
- [ ] **Immutability:** Understand `immutable: true` if used; manage versioned names when needed.
- [ ] **Leak incidents:** Prioritize revoking/rotating first, then investigate Git history, CI logs, backups, artifacts, and audit logs.
- [ ] **Observability:** Dashboards/alerts record only necessary metadata, never Secret plaintext.
- [ ] **Recovery:** Cluster and secret manager backups/restores are encrypted, access-controlled, and tested; verify restores do not reintroduce revoked credentials.

## 13. Self-Check Questions

1. Why can a Secret with base64 `data.password` still be read by anyone with `get secrets` permission?
2. How does base64 differ from encryption and hashing? Which mechanisms require a key?
3. Is `stringData` "safer" than `data` because Kubernetes converts it to base64 upon storage?
4. What does TLS to the API server protect? Why does it not protect plaintext in Git?
5. When encryption at rest is enabled, can a user permitted to read Secrets via the API still read the values?
6. Why does encrypting data in etcd not replace RBAC or node hardening?
7. Does a Pod using `secretKeyRef` for env automatically pick up a new password when the Secret is patched?
8. When a Secret is mounted as a normal volume, does the app immediately use the new value? What about `subPath`?
9. Does an application that only reads a Secret volume need a ServiceAccount with API `get secrets` permission?
10. Why is `kubectl create secret --from-literal=password=...` risky on real machines?
11. If a password leaked into Git, are deleting the file and rotating the KMS key enough?
12. What aspect of a Secret does `immutable: true` protect, and what does it not protect?
13. Why might rolling back a Deployment to an earlier image fail to fix a Secret rotation error?
14. Why can you not conclude a cluster encrypts Secrets in etcd merely by seeing base64 in `data`?

**Hints:** (1) Decoding needs no key; (2) base64 is representation, encryption needs a key, password hashing is for verification; (3) no; (4) protects data in transit, not in Git; (5) yes, the API server serves valid callers; (6) API permissions and runtime plaintext are distinct layers; (7) no, requires appropriate restart/reload; (8) normal volumes update eventually and apps must re-read, while `subPath` does not auto-update; (9) not merely to mount; (10) shell history/process arguments/logs; (11) no, must rotate the actual credential and audit copies; (12) restricts modifying `data` after creation, not encryption; (13) target system and workload must use compatible credentials; (14) base64 is an API response format and does not prove at-rest configuration.

## Summary

**Base64 is encoding, not encryption.** Kubernetes Secrets use `data` with base64 representation or `stringData` for convenient plaintext input; neither **protects secrets on its own** if unauthorized actors can read manifests or API responses. Secrets are only secure within a **defense-in-depth system**: sources and pipelines do not leak credentials, TLS protects transit, the API server enforces access control, encryption at rest/KMS protects stored data per configuration, kubelet and containers are hardened, applications avoid logging values, and rotation/revocation processes exist.

When operating Kubernetes, understand the Secret's journey from **API → etcd → node → application**, avoid equating "base64-encoded" with "encrypted," and distinguish updating **env** from **Secret volumes**. Testing with dummy data, applying least-privilege access, and verifying each security layer helps deploy workloads in their desired state without introducing secret leaks during debugging or rollouts.

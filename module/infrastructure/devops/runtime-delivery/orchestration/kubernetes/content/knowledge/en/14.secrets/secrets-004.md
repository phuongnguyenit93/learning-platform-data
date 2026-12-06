# Providing Secrets via Environment Variables or Volumes with Least Privilege

## 1. The Problem: Applications Need Credentials Without Leaking Them

An API running in Kubernetes needs a database password, service call token, or authentication key. Hardcoding those values directly into images, Dockerfiles, public Deployment YAML, or unsecured configuration variables risks leaking information in repositories, CI/CD pipelines, and logs. Kubernetes provides the **Secret** object to manage and supply sensitive data to Pods without baking it into images.

However, **putting a string into a Secret does not make it automatically secure**. Anyone permitted to read Secrets, create Pods referencing Secrets, access nodes, or inspect running processes can still obtain the values if other protection layers are neglected. Choosing between **environment variables** and **volumes** also determines how credentials can be rotated and how applications receive updates.

This lesson belongs to the **Secret** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects directly to deploying, updating, monitoring, and troubleshooting Pods, Deployments, and Services on a cluster according to **desired state** and **safe operations**, while using RBAC and node protections to enforce least privilege.

After this lesson, you will be able to:

1. Distinguish Secrets from ConfigMaps and recognize that **base64 is not cryptographic encryption**.
2. Inject the exact Secret keys into containers via `env.valueFrom.secretKeyRef`, `envFrom.secretRef`, or `volumes[].secret`.
3. Explain why env-based Secrets **do not change automatically**, whereas Secret volumes can refresh after a delay yet require reload logic.
4. Design least-privilege boundaries: Pods mount only necessary values, ServiceAccounts omit unused API tokens/roles, and RBAC grants API access only when actually calling the API.
5. Practice rotating a **completely dummy value** without printing Secret contents to logs, and observe env vs. volume behavior.

## 2. What Is a Secret, and What Does It Not Guarantee Automatically?

A Secret is a **namespaced** API object. When a Pod references a Secret via `secretKeyRef` or a standard Secret volume, the Secret must reside in the **same namespace**. A Pod in namespace A cannot directly point to a Secret in namespace B using these standard references.

Illustrative example of an `Opaque` Secret with **dummy data not used for real authentication**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-credential
  namespace: demo
type: Opaque
stringData:
  API_TOKEN: "placeholder-not-a-real-token"
```

The `stringData` field lets you provide human-readable strings when submitting requests to the API server. Kubernetes converts the content into `data` stored as bytes; when retrieving the object via the API, `stringData` is not persisted as a separate field. The `data` field represents bytes using **base64** in YAML/JSON. This is **not encryption**: anyone permitted to read the data can decode it effortlessly.

| Property | What to Understand |
| --- | --- |
| `metadata.name` and `metadata.namespace` | Identifies the Secret referenced by Pods in the same namespace |
| `type: Opaque` | General-purpose type for application-defined secret key/value pairs |
| `data` | Bytes represented in base64 in API/YAML |
| `stringData` | Convenient string input; the API server converts it to `data` |
| `immutable: true` | Prevents editing `data` once set; useful for versioned Secrets |
| `kubernetes.io/tls`, `kubernetes.io/dockerconfigjson`, and other `type` values | Specialized Secret types with corresponding key conventions and validations |

Secrets are not bulk storage; each Secret is limited to roughly **1 MiB**. Never use them as a database, backup store, log archive, or giant configuration file. When versioning, rotation, centralized auditing, or HSM/KMS integration is needed, evaluate an organization-approved secret manager and sync mechanism.

### 2.1. Comparing Secrets and ConfigMaps

| Criterion | ConfigMap | Secret |
| --- | --- | --- |
| Data | **Non-secret** configuration | Credentials, keys, tokens, or data classified as sensitive |
| Usable for env/volumes? | Yes | Yes |
| Readable from API when authorized? | Yes | **Yes**, even though `data` appears in base64 |
| Guarantees encryption at rest automatically? | No | **Not by default across all clusters**; verify encryption at rest config |
| Safe to commit real plaintext values to Git? | Yes if non-sensitive and permitted by policy | **No**; use a secret manager or approved encryption workflow |

Never treat Secrets as a sufficient security boundary if everyone in the namespace has `get/list/watch secrets` or can freely create Pods that mount them.

### 2.2. Protection Layers Actually Required

- **API access:** The Kubernetes API is protected by authentication/authorization; RBAC must restrict who can view or modify Secrets.
- **Stored data:** Configure **encryption at rest** for Secrets at the Kubernetes/etcd layer per administrator guidance; never assume it is already on.
- **Nodes and runtime:** Kubelet transfers needed data to the node running the Pod. On Linux, Secret volumes are commonly backed by in-memory storage like `tmpfs`, yet nodes and high privileges remain surfaces that must be hardened.
- **Application:** Never log credentials or put them in URLs, diagnostic headers, metric labels, error messages, or crash dumps.
- **Config sources:** Never store plaintext values in Git, tickets, pipeline artifacts, or uncontrolled backups.
- **Lifecycle:** Support rotation, revocation of old keys, and investigation if credentials are suspected of leaking.

## 3. Supplying Secrets to Containers via Environment Variables

Kubernetes can read a key from a Secret to populate an **environment variable at container startup**.

### 3.1. Selecting a Specific Key with `secretKeyRef`

Snippet of a **container spec**, not a complete manifest:

```yaml
containers:
  - name: api
    image: your-registry/api:version
    env:
      - name: DATABASE_PASSWORD
        valueFrom:
          secretKeyRef:
            name: database-credentials
            key: password
```

Kubelet fetches the `password` value from Secret `database-credentials` **in the Pod's namespace** and injects it into the `DATABASE_PASSWORD` environment variable when creating the container. Plaintext values never need to appear in the Pod template.

**Note:** the variable name in the Pod spec and the key in the Secret do not have to match. If a required Secret or key is missing, the container may fail to start with `CreateContainerConfigError`, such as `couldn't find key`. `optional: true` is appropriate only if the application genuinely tolerates a missing value.

### 3.2. Loading Multiple Keys with `envFrom.secretRef`

```yaml
containers:
  - name: api
    image: your-registry/api:version
    envFrom:
      - prefix: APP_
        secretRef:
          name: api-credentials
```

`envFrom` attempts to project all keys from the Secret as environment variables. Keys invalid under environment variable naming rules enforced by Kubernetes/runtime versions may be skipped, generating an `InvalidVariableNames` Event. `prefix` helps avoid name collisions, but **does not restrict which keys are injected into the container**. For least privilege, per-key `secretKeyRef` is much easier to audit when a container needs only a few values.

### 3.3. Why Do Environment Variables Not Update When a Secret Changes?

Once a container is running, **environment variables belong to the already-spawned process**. Modifying `Secret.data` or `stringData` through the API does not alter the environment of that running process.

```mermaid
flowchart LR
    A["Secret v1"] --> B["Kubelet creates container"]
    B --> C["Process runs with env v1"]
    D["Secret changes to v2"] --> E["API updates Secret"]
    E -.-> F["Old process env stays v1"]
    G["New container/Pod created"] --> H["Env v2"]
```

With Deployments, an intentional Pod template change or `rollout restart` is required so new Pods pull the current Secret into their env. Rollouts can impact traffic, so configure readiness probes, multiple replicas, and an update strategy fitting system requirements.

### 3.4. Exposure Surface When Using env

Env values can appear in:

- Startup logs if the application dumps its entire environment or configuration.
- Diagnostic endpoints, crash dumps, process inspection tools, or authorized `kubectl exec` commands.
- Child processes spawned by the main process that inherit the environment.
- Debugging tools, tickets, or screenshots.

Never log or print variables like `DATABASE_PASSWORD`, and do not dump all environment variables on real Pods just to "verify the Secret mounted." Instead, verify via Pod status, Events, and non-disclosing connectivity checks.

## 4. Supplying Secrets via File Volumes

Secret volumes fit applications that read **files**, such as TLS keys, certificates, or file-based credentials at specific paths. Pod specs use `volumes[].secret` and `volumeMounts`:

```yaml
spec:
  containers:
    - name: api
      image: your-registry/api:version
      volumeMounts:
        - name: credentials
          mountPath: /var/run/app-credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: api-credentials
        items:
          - key: token
            path: token
```

This is a Pod spec excerpt. If Secret `api-credentials` has key `token`, its content is projected as `/var/run/app-credentials/token`. Using `items` ensures only listed keys are projected into that volume. If a required Secret or key is absent, the Pod may block at mount time; inspect `FailedMount` Events.

**Do not assume every container in the same Pod sees the file.** Only containers declaring a corresponding `volumeMount` receive that mount in their filesystem. Still, containers in the same Pod are not a strict security boundary; evaluate `exec` permissions, shared process namespaces, other mounts, and sidecar trust.

### 4.1. File Read Permissions: `defaultMode`, UID/GID, and `fsGroup`

Secret volumes typically default to permissions allowing owner read and potentially broader read access inside the container depending on mode. To tighten permissions, specify:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 20001
    fsGroup: 20001
  containers:
    - name: api
      image: your-registry/api:version
      volumeMounts:
        - name: credentials
          mountPath: /var/run/app-credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: api-credentials
        defaultMode: 0440
```

This is a **permission analysis example**, not a standalone runnable manifest. On Linux Pods with a runtime supporting volume group ownership as expected, `fsGroup` grants processes in that group read access to group-readable files. `defaultMode: 0440` is YAML octal syntax matching `r--r-----`; in JSON, it must be written as decimal `288`. Always verify actual permissions in your app/CSI environment rather than relying on theory alone.

**Common pitfall:** setting `defaultMode: 0400` (owner root only) while running the container as a non-root UID lacking read rights. The Pod stays `Running` yet the app fails to read the file. Fix this with appropriate mode, group, and `securityContext`—never enable `privileged` or root just to read a file.

### 4.2. Do Volumes Receive New Secrets During Rotation?

For **standard Secret volumes not mounted with `subPath`**, kubelet updates the projected contents **after a delay** when the Secret changes. Timing depends on kubelet sync, watch/cache intervals, and node conditions; **immediate updates are not guaranteed**.

The application must actually re-read/reload the new file. A process that reads the file once at startup or retains an open file descriptor will keep using the old credential even after the path has new content. Rotation therefore does not end at the API update.

**If mounted using `volumeMounts[].subPath`, the Secret file will not receive automatic updates.** If an image requires a single file path, consider mounting the parent directory where appropriate and adjusting app config, or recreating Pods per workflow. For **`immutable: true` Secrets**, there is no in-place update loop under the same name either; create a new Secret and replace referencing Pods.

| Delivery Mechanism | Impact When Secret Changes | Application / Operational Requirement |
| --- | --- | --- |
| `env.secretKeyRef` | Existing container env **stays the same** | Recreate container/Pod to receive the new value |
| `envFrom.secretRef` | Existing env variables **stay the same** | Recreate container/Pod |
| Standard Secret volume | File content refreshes **eventually** | App re-reads/reloads; account for delay |
| Secret volume via `subPath` | Mounted file does **not** auto-refresh | Typically requires Pod recreation |
| Direct Kubernetes API query | Can read new version via `get/watch` | RBAC, token, retry, and change-handling logic |

## 5. Least Privilege: Which Secrets Reach Which Containers?

The **least privilege** principle applies across multiple layers, not just RBAC:

1. **Secret scope:** Each Secret contains only keys sharing the same protection level and lifecycle; never lump unrelated systems' credentials together.
2. **Namespace scope:** Create Secrets and Pods in matching responsibility namespaces; standard Pod references do not cross namespaces.
3. **Container scope:** Inject/mount only essential keys into the specific containers that need them; do not expose credentials to unnecessary sidecars.
4. **File scope:** Use `items` to project only needed keys and set mode/UID/GID so only the right process can read them.
5. **Kubernetes API scope:** Restrict users/ServiceAccounts allowed to `get/list/watch` Secrets or create Pods using Secrets.
6. **Node scope:** Secure kubelet, container runtime, host namespaces, node admin access, and auditing.
7. **Lifecycle:** Support rotation, revocation, and verifying no copies leak into logs/backups.

### 5.1. Key Point: Mounting a Secret Does **Not** Require a ServiceAccount with `get secrets`

When a Pod declares `secretKeyRef` or a Secret volume, **kubelet** fetches the data to build the container or mount the volume using node-level authorization. Applications inside containers **do not need a Role granting `get secrets`** just to consume Secrets in those two ways.

Thus, the following manifest makes complete sense:

```yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: your-registry/app:version
      env:
        - name: APP_TOKEN
          valueFrom:
            secretKeyRef:
              name: app-credential
              key: token
```

`automountServiceAccountToken: false` disables automatic mounting of the ServiceAccount API token into the Pod, **without blocking kubelet from supplying referenced Secrets**. This is good practice for apps that do not call the API server, reducing unnecessary API token exposure.

**Critical security note:** a user permitted to create Pods in a namespace can design a Pod referencing Secrets in that namespace and have their process read them, **even if the user lacks direct `get secrets` permission**. Consequently, you must also control permissions to **create/update Pods or workload controllers**, Pod admission, and namespace boundaries.

### 5.2. When an Application Genuinely Must Call the Secret API

If a controller/agent legitimately needs to read **one specific Secret via the Kubernetes API**, a Role can restrict `get` via `resourceNames`. The example below illustrates RBAC scoping only; **do not apply it for the lab in Section 8**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-secret-reader
  namespace: secret-delivery-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: single-secret-reader
  namespace: secret-delivery-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["app-credential-lab"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: single-secret-reader-binding
  namespace: secret-delivery-lab
subjects:
  - kind: ServiceAccount
    name: api-secret-reader
    namespace: secret-delivery-lab
roleRef:
  kind: Role
  name: single-secret-reader
  apiGroup: rbac.authorization.k8s.io
```

This Role **does not grant `list`, `watch`, `create`, or `update`**; it allows `get` solely on the exact named Secret in that namespace. If an app does not need to call the API, **do not grant these permissions**. For true API clients, configure/rotate ServiceAccount tokens appropriately and audit requests.

Never casually convert a RoleBinding into a ClusterRoleBinding, as that can grant rights beyond the namespace. `list secrets` generally returns full Secret contents, not just metadata, making it a sensitive permission.

### 5.3. Checking Permissions Without Viewing Contents

```bash
kubectl --context LAB_CONTEXT auth can-i get secrets -n secret-delivery-lab
kubectl --context LAB_CONTEXT auth can-i list secrets -n secret-delivery-lab
kubectl --context LAB_CONTEXT auth can-i create pods -n secret-delivery-lab
kubectl --context LAB_CONTEXT auth can-i get pods/log -n secret-delivery-lab
```

`LAB_CONTEXT` is a placeholder; replace it with your verified lab context. These queries reflect the permissions of the **identity in your kubeconfig**, not automatically the Pod's ServiceAccount. Testing another SA with `--as=system:serviceaccount:NAMESPACE:NAME` requires impersonation permission and organizational authorization.

## 6. Rotating Credentials Without Leaks or Unexpected Outages

**Rotation** means replacing a secret value, ensuring applications adopt the new value, and revoking the old value at the right time. Updating the Secret object alone does not complete rotation.

```mermaid
flowchart TD
    A["Create new credential in source system"] --> B["Update Secret or secret manager"]
    B --> C{"How does the Pod consume the Secret?"}
    C -->|Env| D["Roll out / recreate Pods"]
    C -->|Standard volume| E["Wait for kubelet projection; app reloads file"]
    C -->|subPath| F["Recreate Pods"]
    D --> G["Verify requests/auth succeed without logging credentials"]
    E --> G
    F --> G
    G --> H["Only after verification: revoke old credential"]
```

### Recommended Workflow

1. Confirm Secret owner, application scope, credential type, expiration, and coordination with the issuing system.
2. Create the new credential in the trusted source; if supported, maintain an **overlap window** where both old and new keys are valid to reduce cutover errors.
3. Update the Secret source via a controlled workflow. In GitOps, **do not commit plaintext or base64 values** to Git; use a secret manager, encryption, or approved delivery mechanism.
4. If the app uses env, roll out Pods intentionally; if using volumes, verify the file is projected and the app reloads. Handle `subPath` and immutable Secrets explicitly.
5. Monitor readiness, failed requests, authentication results with the target system, and logs/metrics **containing no credential values**.
6. Only once all workloads use the new value, revoke the old credential and verify no lingering Pods or delayed Jobs rely on the old version.
7. Record results, timestamps, owners, and rollback steps; never copy secrets into incident records.

**Avoid making `kubectl create secret --from-literal=TOKEN=<real_value>` an operational habit**: values can land in shell history, process listings, or tool logs. Writing plaintext `stringData` YAML and running `kubectl apply` can also leave values in local files, Git, or the `kubectl.kubernetes.io/last-applied-configuration` client-side apply annotation. Use dummy strings in labs; in real systems, use properly secured and environment-vetted provisioning.

### 6.1. Immutable Secrets and Versioned Naming

`immutable: true` blocks editing `data`/`binaryData` in the object. To rotate, create a **new** Secret (for example, pipeline-managed versioned names), update Pod references, and roll out; delete the old Secret only once no Pods reference it and off-cluster dependencies are verified.

If you delete and recreate an immutable Secret with the same name, existing Pods **are not guaranteed to pick up new data** in volumes; plan Pod recreation. Versioned or hash-suffixed names help track which revision uses which key without embedding secret values in names or annotations.

## 7. Secure Manifest Patterns and Anti-Patterns to Avoid

### 7.1. Provide Only Needed Keys and Omit Unused API Tokens

An application Pod can use both env and a volume for **two different keys**, though it shouldn't needlessly duplicate the same credential across both. Example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: illustrative-consumer
  namespace: demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: your-registry/app:version
      env:
        - name: SERVICE_PASSWORD
          valueFrom:
            secretKeyRef:
              name: service-auth
              key: password
      volumeMounts:
        - name: service-ca
          mountPath: /var/run/service-ca
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: service-ca
      secret:
        secretName: service-auth
        items:
          - key: ca.crt
            path: ca.crt
```

This manifest is illustrative only; `image`, Secret, and namespace are placeholders and cannot run standalone. In real systems, if `ca.crt` is a public CA certificate, it can be classified and stored separately in a ConfigMap. The key principle is transmitting **only required components and keys** into the container.

### 7.2. Anti-Pattern Checklist

| Anti-Pattern | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Committing Secret YAML with real values in `stringData` | Exposes plaintext in Git and copies/backups | Secret manager or organization-approved encryption flow |
| Treating base64 `data` as cryptographic encryption | Readers can decode it immediately | Encryption at rest + RBAC + lifecycle protection |
| Printing all env vars or `cat`ing Secret files to logs/tickets | Leaks credentials into centralized systems | Check status/auth health without printing values |
| Using `envFrom` to inject a multi-key Secret into all containers | Expands exposure and complicates audits | Per-key `secretKeyRef`, mounting specific `items` |
| Granting `cluster-admin` so Pods can mount Secrets | Pod mounts do not require app `get secrets` | Omit API roles unless needed; control Pod creation |
| Mounting ServiceAccount tokens in apps that don't call the API | Places an unnecessary credential inside the Pod | `automountServiceAccountToken: false` |
| Using `subPath` and expecting Secret files to auto-update | Does not receive automatic updates | Mount the directory normally or recreate Pods |
| Rotating by editing the API Secret without restarting env consumers | Old Pods keep using old credentials | Match rotation steps to consumption method via rollout/reload |
| Keeping all organization credentials in one giant Secret | One breach exposes a huge blast radius | Split by app, purpose, namespace, and lifecycle |
| Enabling `privileged`/`hostPath` to fix Secret file permissions | Grants overly broad host privileges | Tune mode, UID/GID, `fsGroup`, and security policies |

## 8. Lab: Observing Fixed env and Updating Volume After Simulated Rotation

**Goal:** create a **completely dummy** Secret with key `DEMO_TOKEN` holding `lab-v1-placeholder`; a Deployment reads that key via both env and volume. After updating it to `lab-v2-placeholder`, the script **prints only comparison flags**, **never printing the Secret value**. This proves the file updates while env remains unchanged; after a `rollout restart`, both reflect the new version.

This lab is only for **kind/minikube or authorized test clusters** and a dedicated namespace. Both sample strings are **not real credentials** and cannot log into any service. If working on production or a shared namespace, **do not run the create/delete steps below**.

### Step 1 — Verify Context, Nodes, and Namespace

Replace `LAB_CONTEXT` with your verified lab context after checking:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace secret-delivery-lab
```

If the namespace does not exist yet, `NotFound` is normal. If the name is already used by someone else, pick another namespace and update manifests/commands consistently; never delete an existing namespace.

### Step 2 — Create the Dummy Secret and a Deployment Without API Permissions

Save this manifest as `secret-delivery-demo.yaml` on your lab machine:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secret-delivery-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: secret-lab-app
  namespace: secret-delivery-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Secret
metadata:
  name: app-credential-lab
  namespace: secret-delivery-lab
type: Opaque
stringData:
  DEMO_TOKEN: "lab-v1-placeholder"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-consumer
  namespace: secret-delivery-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-consumer
  template:
    metadata:
      labels:
        app: secret-consumer
    spec:
      serviceAccountName: secret-lab-app
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        fsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                if [ "$DEMO_TOKEN" = "lab-v2-placeholder" ]; then
                  env_is_v2=yes
                else
                  env_is_v2=no
                fi
                if grep -qx "lab-v2-placeholder" /var/run/app-secret/token; then
                  file_is_v2=yes
                else
                  file_is_v2=no
                fi
                echo "env_is_v2=$env_is_v2 file_is_v2=$file_is_v2"
                sleep 5
              done
          env:
            - name: DEMO_TOKEN
              valueFrom:
                secretKeyRef:
                  name: app-credential-lab
                  key: DEMO_TOKEN
          volumeMounts:
            - name: app-secret
              mountPath: /var/run/app-secret
              readOnly: true
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -r /var/run/app-secret/token"]
            periodSeconds: 5
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-secret
          secret:
            secretName: app-credential-lab
            defaultMode: 0440
            items:
              - key: DEMO_TOKEN
                path: token
```

Lab design notes:

- The Secret contains only a **dummy string**; the manifest has plaintext solely for learning mechanics. **Never copy the `stringData` pattern with real credentials into Git.**
- The dedicated ServiceAccount **has no Roles/RoleBindings**, and `automountServiceAccountToken: false` is set on both SA and Pod. The Pod still consumes the Secret via kubelet.
- The Secret is mounted only into the `reader` container; `defaultMode: 0440`, `fsGroup: 65534`, and non-root UID/GID allow the process to read the file under standard Linux semantics.
- `readOnlyRootFilesystem: true`, `capabilities.drop: ALL`, `allowPrivilegeEscalation: false`, and `seccompProfile: RuntimeDefault` suit a privilege-free lab.
- The shell checks only whether the Secret matches the **v2 placeholder value** and prints `yes/no`; **it never prints the token contents**. This placeholder comparison is strictly for training—**never hardcode real credentials into images or Pod templates**.

### Step 3 — Deploy and Inspect Logs Safely

```bash
kubectl --context LAB_CONTEXT apply -f secret-delivery-demo.yaml
kubectl --context LAB_CONTEXT -n secret-delivery-lab rollout status deployment/secret-consumer --timeout=120s
kubectl --context LAB_CONTEXT -n secret-delivery-lab get secret app-credential-lab -o name
kubectl --context LAB_CONTEXT -n secret-delivery-lab get pods -l app=secret-consumer -o wide
kubectl --context LAB_CONTEXT -n secret-delivery-lab logs deployment/secret-consumer -c reader --tail=10
```

Expected output with Secret v1:

```text
env_is_v2=no file_is_v2=no
env_is_v2=no file_is_v2=no
```

**Note:** the lab deliberately **avoids** `kubectl get secret -o yaml`, `printenv`, or `cat /var/run/app-secret/token`. Learners check only object existence, Pod readiness, and logical indicators that reveal no credentials.

### Step 4 — Rotate the Dummy Value Without Recreating Pods

In `secret-delivery-demo.yaml` on your lab machine, **change only**:

```yaml
stringData:
  DEMO_TOKEN: "lab-v2-placeholder"
```

Then reapply the manifest:

```bash
kubectl --context LAB_CONTEXT apply -f secret-delivery-demo.yaml
kubectl --context LAB_CONTEXT -n secret-delivery-lab logs deployment/secret-consumer -c reader --follow --tail=12
```

At first you may still see `no/no`. Once kubelet updates the Secret volume, logs look like:

```text
env_is_v2=no file_is_v2=no
env_is_v2=no file_is_v2=yes
env_is_v2=no file_is_v2=yes
```

This is an **illustrative result**. Volume sync timing is not fixed; it depends on kubelet/watch/cache cycles and node state. **Env stays unchanged** because the current container started with `lab-v1-placeholder`. Stop `--follow` with `Ctrl+C`; this only stops log streaming.

Confirm the Deployment did not roll out just because the Secret changed:

```bash
kubectl --context LAB_CONTEXT -n secret-delivery-lab get deployment secret-consumer -o wide
kubectl --context LAB_CONTEXT -n secret-delivery-lab get pods -l app=secret-consumer -o wide
```

### Step 5 — Recreate the Pod so env Receives v2

```bash
kubectl --context LAB_CONTEXT -n secret-delivery-lab rollout restart deployment/secret-consumer
kubectl --context LAB_CONTEXT -n secret-delivery-lab rollout status deployment/secret-consumer --timeout=120s
kubectl --context LAB_CONTEXT -n secret-delivery-lab logs deployment/secret-consumer -c reader --tail=10
```

Expected output:

```text
env_is_v2=yes file_is_v2=yes
```

The new Pod receives env from Secret v2 and its volume contains v2 data. In production, this must go through desired-state tooling (GitOps/Helm/pipelines) and an SLO-appropriate rollout strategy. **Do not use placeholder comparisons as a way to validate real credentials**; validate via authorized business requests and redacted logs.

### Step 6 — Clean Up Resources

Only delete the `secret-delivery-lab` namespace if you are sure **you created it exclusively for this lesson and it holds no one else's resources**:

```bash
kubectl --context LAB_CONTEXT get namespace secret-delivery-lab
kubectl --context LAB_CONTEXT -n secret-delivery-lab get deployments,pods,serviceaccounts,secrets
kubectl --context LAB_CONTEXT delete namespace secret-delivery-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/secret-delivery-lab --timeout=120s
```

If using a shared namespace, delete only the objects created for this lesson by verified name/owner—**never delete the entire namespace**. Local manifest files are not deleted by `kubectl delete namespace`; because the lab uses only dummy strings, you can clean them up like normal lab files. Real Secrets require separate credential revocation, copy cleanup, and backup procedures.

## 9. Diagnosing Failures When a Pod Cannot Read a Secret

| Symptom | Common Causes | Investigation Path |
| --- | --- | --- |
| `CreateContainerConfigError` | Secret/key in `secretKeyRef` missing or misspelled | `describe pod`, Events, Pod spec; cross-check name/key/namespace |
| `FailedMount` / Pod stuck `ContainerCreating` | Secret volume or `items` missing key, kubelet/mount error | `describe pod`, node/kubelet status, permissions, and volume refs |
| App reports `Permission denied` reading file | `defaultMode` too strict, mismatched UID/GID/`fsGroup` | Inspect `securityContext` and permission design; avoid `privileged` |
| Secret changed yet env remains old | Env captured only at container creation | Check revision, intentional rollout, and new Pod state |
| Volume file did not change immediately | Kubelet sync/cache delay or immutable Secret | Check mount type/Secret type, wait for sync cycle |
| Volume file never updates | `subPath` mount or app holds old file descriptor | Switch to directory mount/reload or recreate Pod |
| Pod Ready yet auth fails after rotation | App did not reload, old credential revoked early, or data unsynced | Check auth failures without logging tokens; coordinate with issuer |
| Secret exists in another namespace yet Pod cannot find it | Native Secret references are restricted to the Pod's namespace | Provision Secret in target namespace via approved tooling |
| `Forbidden` when app calls Secret API | ServiceAccount lacks RBAC `get` or API token unmounted | Grant API permission only if app truly calls API; distinguish from volume/env |
| `Forbidden` when operator runs `get secret` | Insufficient user permissions | Evaluate required permissions; do not grant `cluster-admin` casually |
| Pod mounts Secret yet sidecar sees no file | Sidecar lacks matching `volumeMount` | Mount only if sidecar truly needs it; do not widen access to debug |
| Secret appears in logs/CI/tickets | App or pipeline leaked data | Stop spread, classify incident, rotate credential, and audit |

Diagnostic commands that **do not print Secrets**:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n secret-delivery-lab get secret app-credential-lab -o name
kubectl --context LAB_CONTEXT -n secret-delivery-lab get deployment secret-consumer -o yaml
kubectl --context LAB_CONTEXT -n secret-delivery-lab get pods -l app=secret-consumer -o wide
kubectl --context LAB_CONTEXT -n secret-delivery-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n secret-delivery-lab describe deployment secret-consumer
```

**Note:** `get deployment -o yaml` typically shows only **Secret references**, not Secret values, yet it can still expose sensitive values if someone hardcoded them into env or annotations. Review diagnostic outputs before sharing. Never run `kubectl get secret -o yaml` or print all env vars into unsafe log/ticket channels.

To inspect a specific Pod:

```bash
kubectl --context LAB_CONTEXT -n secret-delivery-lab describe pod POD_NAME
kubectl --context LAB_CONTEXT -n secret-delivery-lab logs pod/POD_NAME -c reader --tail=50
```

`POD_NAME` is a placeholder replaced with a name from `get pods`. Use `logs` only once you have confirmed the app does not print credentials; for unverified production logs, apply masking/protection per organizational policy.

## 10. Designing Least Privilege in Production

### 10.1. Separating Permissions by Layer

| Layer | Mandatory Questions | Control |
| --- | --- | --- |
| Organization/app | Who owns the credential and what is its lifetime? | Classification, rotation, revocation, auditing |
| Namespace | Which workloads genuinely need the Secret? | Appropriate namespaces and policies; avoid unnecessary sharing |
| Pod/container | Which keys are injected/mounted? | Specific `secretKeyRef` or `items`, mounted only to needed containers |
| File/process | Which UID/GID can read it? | `defaultMode`, `fsGroup`, non-root, read-only mounts |
| API | Does the app call the Kubernetes API to read Secrets? | No RBAC by default; if needed, `get` scoped by `resourceNames` |
| ServiceAccount | Does an API token need to be mounted? | `automountServiceAccountToken: false` when not calling the API |
| Administrators | Who can `get/list secrets`, create Pods, or `exec` into Pods? | RBAC, admission, auditing, separation of duties |
| Node/runtime | Who has privileges on hosts and kubelet? | Harden nodes, restrict `privileged`/`hostPath` and root |
| Storage | Where is the Secret encrypted? | Encryption at rest, appropriate KMS, backup controls |
| Delivery | Can values leak into Git/CI? | Secret manager, encrypted config, log redaction |

### 10.2. Secret Managers and Out-of-Cluster Integrations

Native Kubernetes Secret API objects suit many apps, yet organizations often require short-lived credentials, automatic rotation, centralized auditing, and strict access policies. In those cases, you can adopt an **external secret manager**, a Secret-syncing controller, or **Secrets Store CSI Driver**. These components **are not installed by default**, and how apps receive updates depends on the provider/driver; verify behavior specifically rather than assuming native Secret volume rules apply to every integration.

Regardless of the mechanism, the rule remains: **supply only the required values, over the right channel, to the right workload identity, for only as long as needed**.

## 11. Practice Scenarios and Summary

1. **A Pod uses `env.secretKeyRef` to read a password; the Secret is updated to a new password. Does the running container's env change?** No. You must recreate the container/Pod and confirm the app picks up the new value.
2. **An application reads a private key from a standard Secret volume and supports file reload. Is a rollout always needed?** Not necessarily; the file updates after a delay, though you must verify kubelet projected it and the app actually reloaded. If using `subPath`, plan Pod recreation.
3. **If a ServiceAccount lacks `get secrets`, can a Pod still mount a Secret?** Yes. Kubelet supplies Secrets referenced by the Pod; the app needs no API permissions just to consume env/volumes.
4. **A user cannot `get secret` yet can `create pods` in the namespace. Is there a Secret access risk?** Yes. The user can create a Pod referencing the Secret and read it via the process, so workload creation and admission must also be restricted.
5. **Why is base64 `data` in a Secret not secure enough?** Base64 is only data representation; anyone reading the object can decode it. RBAC, encryption at rest, node protection, and secure operations are required.
6. **A non-root container cannot read a Secret file with `defaultMode: 0400`. Should you enable `privileged`?** No. Adjust UID/GID, `fsGroup`, and the minimal suitable mode.
7. **A Pod only makes outbound requests to an external API using a mounted token. Does it need a Kubernetes ServiceAccount token mounted?** No, if it does not call the Kubernetes API. Set `automountServiceAccountToken: false`.
8. **Can an `immutable: true` Secret have its `data` patched for rotation?** No. Create a new Secret, update references, and roll out per procedure.
9. **Should you use `envFrom.secretRef` for a Secret holding ten credentials when the app needs only one key?** No. Per-key `secretKeyRef` scopes access far better.
10. **After updating a Secret, when may you revoke the old credential?** Once you have verified relevant Pods/Jobs use the new value and work properly, respecting issuer behavior and overlap windows.
11. **Should you verify a Secret safely by having `kubectl logs` display the password?** No. Verify presence, status, and controlled auth checks without printing credential values.

### Key Takeaways

- **Secret does not mean absolute encryption**: `data` is base64, while security depends on RBAC, encryption at rest, nodes, and operational practices.
- **Env is fixed for the container's lifetime; standard Secret volumes update eventually**, while `subPath` mounts and non-reloading apps will not pick up new values automatically.
- **Pod Secret mounting does not require the ServiceAccount to have `get secrets`**. Restrict both direct Secret reads **and permissions to create/edit Pods** that can mount them.
- **Shrink the credential surface:** expose only required keys, only to containers that need them, omit unnecessary API tokens, and use minimal file permissions.
- **Rotation is an end-to-end process:** update the source, transition Pods/apps, verify authentication, and only then revoke old credentials.
- **Never use real credentials in labs or logs**, never commit plaintext/base64 `stringData` to Git, and never treat `kubectl get secret -o yaml` as a routine diagnostic command.

Secure Secret delivery does not start with the question "how do I make the value visible to the Pod?", but rather **"which Pod, which container, which identity, and for how long genuinely needs that value?"**. Answering that clarifies whether to choose env or volumes and how to enforce least privilege, keeping Kubernetes safe across deployments, updates, and troubleshooting.

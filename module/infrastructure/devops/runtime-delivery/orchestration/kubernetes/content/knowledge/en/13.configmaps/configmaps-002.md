# Creating Configuration from Literals, Files, and Declarative Manifests

## 1. Scenario and Learning Objectives

A web application uses the same container image across development, staging, and production environments, yet requires different configurations: log level, display mode, retry duration, or web server configuration file contents. If every value is baked into the image and rebuilt on every change, it becomes hard to guarantee that "one tested image" runs consistently across multiple environments. If configuration is written directly into Pods and edited manually, the source of truth easily fragments and becomes hard to trace.

**ConfigMap** is a Kubernetes API object that holds **non-secret** configuration data as key-value pairs. Workloads can consume that data via environment variables, command arguments, or mounted files. Choosing the right way to create a ConfigMap affects repeatability, reviewability, and change control.

This lesson belongs to the **ConfigMap** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, connecting to deploying and updating Pods/Deployments, monitoring configuration changes, access control, and operating workloads on a cluster according to the **desired state** principle.

After this lesson, you will be able to:

1. Explain the `data` and `binaryData` structure of a ConfigMap, and distinguish it from Secrets and `metadata` fields.
2. Create ConfigMaps using `kubectl create configmap --from-literal`, `--from-file`, `--from-env-file`, and declarative YAML manifests.
3. Accurately predict the **key names and values** created when importing multiple files or assigning custom key names.
4. Inspect ConfigMaps using `kubectl get/describe` commands, and use `--dry-run=client -o yaml` to preview without writing to the API server.
5. Consume ConfigMaps via `configMapKeyRef`, `envFrom`, or volumes; explain differences when data is updated.
6. Choose management approaches for labs, CI/CD, or GitOps and troubleshoot missing keys, wrong namespaces, and un-updated data.
7. Practice the entire cycle: create → inspect → mount → modify → observe → clean up in a lab namespace.

**Security boundary:** ConfigMap is **not** a place for passwords, bearer tokens, private keys, or sensitive information. A ConfigMap's `data` field can be read by any identity granted permission to view that ConfigMap. For credentials, use Secrets and dedicated secrets management mechanisms per organizational policy.

## 2. ConfigMap Structure and Data Rules

A ConfigMap in Kubernetes typically looks like:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-settings
  namespace: app-lab
  labels:
    app.kubernetes.io/name: web
data:
  APP_MODE: "demo"
  LOG_LEVEL: "info"
  RETRY_SECONDS: "5"
  application.properties: |
    feature.login=true
    web.theme=blue
```

Explanation:

| Component | Meaning | Notes |
| --- | --- | --- |
| `apiVersion: v1` and `kind: ConfigMap` | API object type | Not a Pod or Deployment |
| `metadata.name` | ConfigMap name within the namespace | Pods must reference the exact name |
| `metadata.namespace` | Namespace scope | A Pod normally only references ConfigMaps in the **same namespace** |
| `metadata.labels` | Administrative labels for filtering/tracing | Not application configuration data |
| `data` | Map from key to **UTF-8 string** | YAML values in `data` must be represented as strings |
| `binaryData` | Map from key to **base64-encoded** binary data | Not a security mechanism or secret encryption |
| `immutable` | When `true`, prevents modifying data during the object's lifecycle | Changing content requires a new object or controlled delete/recreate workflow |

### 2.1. Key Names and Values Must Be Understood Correctly

A key in `data` or `binaryData` may only contain alphanumeric characters, `-`, `_`, and `.`; keys must not duplicate across the two maps. Keys are typically chosen to match environment variable names or mounted configuration filenames, such as `APP_MODE` or `server.conf`.

Values in `data` are **strings**. In YAML, to prevent the parser from interpreting them as numbers or booleans, wrap them in quotes:

```yaml
data:
  RETRIES: "3"          # String "3"
  FEATURE_ENABLED: "true" # String "true"
  MODE: "production"
```

Do not write `RETRIES: 3` and assume the API will accept it as a string. For multi-line files, use the `|` block scalar when trailing newlines should be preserved:

```yaml
data:
  application.yaml: |
    server:
      port: 8080
    logging:
      level: info
```

The `|` indicator preserves a trailing newline by default. For configuration parsers sensitive to whitespace or trailing newlines, inspect the exact mounted data after creation.

### 2.2. `binaryData` and Size Limits

For example, the string value `hello` with a trailing newline is represented in base64 as `aGVsbG8K`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: binary-demo
  namespace: app-lab
binaryData:
  example.bin: aGVsbG8K
```

`binaryData` is suitable when a configuration file is not UTF-8. This is a **representation encoding** for binary data, **not** protection against anyone permitted to read the ConfigMap.

A ConfigMap has a data size limit of approximately **1 MiB** according to Kubernetes documentation. ConfigMap is unsuitable for large data, working datasets, logs, private key certificates, or per-request frequently changing content. Those cases should use volumes, object storage, Secrets, or dedicated configuration systems depending on requirements.

### 2.3. ConfigMap Has an Independent Lifecycle from Pods

Updating `ConfigMap.data` does not mean the API will rewrite `Pod.spec` or create new Pods. Only the consumption mechanism on the Pod (environment or volume), kubelet, the application, and relevant controllers determine **when** new values take effect.

This is a key principle for the safe update exercises in later sections.

## 3. Method 1 — Creating a ConfigMap from Literals

`--from-literal=KEY=VALUE` suits a few short, non-secret values used quickly in a lab or for generating test configurations.

Assuming the `app-lab` namespace exists:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-literal \
  --from-literal=APP_MODE=demo \
  --from-literal=LOG_LEVEL=debug \
  --from-literal=RETRY_SECONDS=5
```

Equivalent result in terms of data content:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-literal
  namespace: app-lab
data:
  APP_MODE: demo
  LOG_LEVEL: debug
  RETRY_SECONDS: "5"
```

The `create` command will fail with `AlreadyExists` if a ConfigMap with the same name already exists; it does not automatically update an existing object's contents.

### 3.1. Previewing Without Creating the Object

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-literal \
  --from-literal=APP_MODE=demo \
  --from-literal=LOG_LEVEL=debug \
  --from-literal=RETRY_SECONDS=5 \
  --dry-run=client -o yaml
```

- `--dry-run=client` builds the object locally for preview; it **does not create the ConfigMap on the cluster**.
- `-o yaml` prints the expected output to verify keys, values, name, and namespace.
- If you want to create via a declarative workflow, you can save the reviewed output as a manifest and run `kubectl apply -f`; avoid mixing `create` and `apply` on the same name without an ownership plan.

### 3.2. Common Pitfalls with Literals

- Each `--from-literal` declares one key/value pair; values containing `=` are parsed as the value after the first delimiter when parsed properly.
- Spaces, `$`, quotes, and special characters may be interpreted by the shell before reaching `kubectl`; quote appropriately for Bash, PowerShell, or CI environments.
- Literal values appear in **shell commands** and can be recorded in history/CI logs. This reinforces why passwords/tokens must **not** be passed via ConfigMap/literals.
- A multi-line literal or complex configuration is hard to review; switch to files or declarative YAML instead.

**When to use:** A lab configuration with two or three short values. **When not to use:** Critical production configurations requiring code review, auditing, and consistent multi-environment deployment — choose versioned manifests and an appropriate pipeline.

## 4. Method 2 — Creating a ConfigMap from One or More Files

`--from-file` reads the **contents of a file on the machine running kubectl** into the ConfigMap. This differs from storing only a file path: once created, the data is stored on the API server under the ConfigMap key.

Suppose you have a local directory:

```text
lab-config/
  application.properties
  nginx.conf
```

Contents of `lab-config/application.properties`:

```properties
feature.checkout=true
retry.seconds=5
log.level=info
```

Contents of `lab-config/nginx.conf` (simplified, solely to illustrate file importing, **not** representing a complete Nginx configuration):

```text
worker_processes 1;
events { worker_connections 128; }
```

### 4.1. Importing Files with Default Keys Taken from Filenames

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-files \
  --from-file=./lab-config/application.properties \
  --from-file=./lab-config/nginx.conf
```

The result has **two keys**, `application.properties` and `nginx.conf`. The values are the **contents** of each file (not their paths):

```yaml
data:
  application.properties: |
    feature.checkout=true
    retry.seconds=5
    log.level=info
  nginx.conf: |
    worker_processes 1;
    events { worker_connections 128; }
```

Keys such as `application.properties` are valid for ConfigMaps, but not a good choice for direct use as **environment variable names**. For mounted files, dotted names are completely natural.

### 4.2. Assigning a Custom Key When Importing

Use the syntax `--from-file=KEY=PATH`:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-renamed-file \
  --from-file=server-config=./lab-config/nginx.conf
```

Now the ConfigMap has key `server-config` instead of `nginx.conf`. This is useful when you want a consistent key interface regardless of the filename on a developer's machine.

If you specify duplicate keys for multiple data sources in the same command, validation will reject the duplicate key; proactively define unique keys rather than relying on overwrites.

### 4.3. Importing an Entire Directory

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-directory \
  --from-file=./lab-config
```

This command imports **eligible files directly inside the directory** as keys. It does **not** automatically convert nested directory trees into multi-level structures. Do not point it to a directory containing temporary files, backups, tokens, or private data.

When using `--from-file` with a directory, include a step to inspect the list of files to be imported and review `--dry-run=client -o yaml` output to avoid accidentally pushing unwanted files to the API server.

### 4.4. Choosing Between File Import and Inline YAML Declaration

Advantages of `--from-file`:

- Preserves the application's familiar config format (e.g., `.properties`, `.ini`, `.json`, or nested YAML).
- Allows binding keys to target filenames.
- Convenient when importing configuration produced by a build step.

Disadvantages:

- Result depends on **local contents at runtime**; without versioning the files and manifest generation, it is hard to reproduce.
- If a file is modified on another machine without committing, two deployments running the same command can produce different contents.
- Importing binaries or large files does not turn ConfigMap into a suitable storage system; size limits and access controls still apply.

## 5. Method 3 — Creating a ConfigMap from an env-file

When you have many `KEY=VALUE` pairs, use `--from-env-file`. It reads **data from the file**, rather than executing the file like a shell script.

Example contents of `lab-config/settings.env`:

```dotenv
APP_MODE=demo
LOG_LEVEL=info
RETRY_SECONDS=5
FEATURE_CHECKOUT=enabled
```

Create the ConfigMap:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-envfile \
  --from-env-file=./lab-config/settings.env
```

Resulting data:

```yaml
data:
  APP_MODE: demo
  LOG_LEVEL: info
  RETRY_SECONDS: "5"
  FEATURE_CHECKOUT: enabled
```

Points to control:

1. One line assigns one key/value pair; the file may use comment lines following the `--from-env-file` format supported by kubectl.
2. This file is **not executed as Bash**: do not expect `export`, command substitution, `$VAR` expansion, or complex shell syntax to behave as when using `source`.
3. Values placed in the ConfigMap are strings and do not automatically become environment variables in a Pod until a Pod **references** that ConfigMap.
4. Do not use `--from-env-file` to import `.env` files containing passwords/tokens. Naming a file `.env` does not make its contents safer.
5. When duplicate keys or invalid file syntax occur, fix the input file and inspect client dry-run output instead of guessing the final values.

Comparison:

| Source | Example | Generated Key | Value |
| --- | --- | --- | --- |
| Literal | `--from-literal=APP_MODE=demo` | `APP_MODE` | `demo` |
| File | `--from-file=./lab-config/nginx.conf` | `nginx.conf` | Entire file content |
| File with custom key | `--from-file=server-config=./lab-config/nginx.conf` | `server-config` | Entire file content |
| Directory | `--from-file=./lab-config` | Names of eligible files | Content of each file |
| Env-file | `--from-env-file=./lab-config/settings.env` | Keys from `KEY=VALUE` lines | Value of each line |

**Do not confuse** `--from-env-file` during ConfigMap **creation** with `envFrom.configMapRef` during Pod **consumption** of a ConfigMap. One reads a local file; the other turns keys in an existing ConfigMap into environment variables when a container is created.

## 6. Method 4 — Declarative Manifests and Desired State

In pipelines, GitOps, and production, the easiest approach to review is usually storing the ConfigMap in a repository as a manifest. Declare the API object and use `kubectl apply` to reconcile desired state with the cluster.

Save `app-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: app-lab
  labels:
    app.kubernetes.io/name: config-consumer
    app.kubernetes.io/part-of: config-lab
data:
  APP_MODE: "demo"
  LOG_LEVEL: "info"
  RETRY_SECONDS: "5"
  message.txt: |
    release=alpha
    environment=lab
```

### 6.1. Validating and Applying

**The namespace must exist beforehand** when running a server-side dry-run on a namespaced ConfigMap:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=client -f app-config.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server -f app-config.yaml
kubectl --context=kind-lab-k8s apply -f app-config.yaml
kubectl --context=kind-lab-k8s -n app-lab get configmap app-config -o yaml
```

- `--dry-run=client` validates the manifest client-side without saving data to the API server.
- `--dry-run=server` sends the validation request to the API server/admission without **persisting** the object. It may fail due to missing RBAC or cluster policy.
- `apply` actually creates or updates the ConfigMap in the declared namespace; run only after confirming the target cluster and modification permissions.
- `get ... -o yaml` inspects what is stored in the cluster; it may contain configuration data that the organization does not want exposed publicly.

`kubectl create configmap` is used to **create** a ConfigMap from convenient inputs, while `kubectl apply -f` is used to manage repeatable **desired state** from manifests. Avoid having both imperative scripts and GitOps automation overwrite the same object with different values.

### 6.2. Generating Manifests from Local Inputs Without Writing to the Cluster

You can generate YAML from literals:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap generated-demo \
  --from-literal=APP_MODE=demo \
  --from-literal=LOG_LEVEL=info \
  --dry-run=client -o yaml
```

Or generate from a file:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap generated-file-demo \
  --from-file=./lab-config/application.properties \
  --dry-run=client -o yaml
```

This output should be reviewed before committing, keeping key names and contents aligned with organizational standards. This bridges the imperative workflow for **scaffolding** with the declarative workflow for **long-term control**.

### 6.3. GitOps and Safe Changes

A stable workflow typically looks like:

1. Modify source files/manifests in the repository; separate dev, staging, and production values using appropriate configuration management tools.
2. Review the diff to identify added/deleted/modified keys, impact on consumers, and reason for the change.
3. Validate YAML, required keys, and admission policies on authorized environments.
4. Apply via the organization's chosen source of truth (GitOps/CI pipeline) rather than manual out-of-band edits.
5. Verify that the application has **actually received** the new values via environment or volume mechanisms, not just that the ConfigMap changed.
6. Monitor logs/metrics/rollout and keep a compatible rollback path.

**Warning when deleting keys:** If a Pod references a specific key via a non-optional `configMapKeyRef`, new Pods may fail to start when that key is deleted. Check consumers before editing or deleting configuration data.

## 7. How Does a Pod Consume a ConfigMap?

A ConfigMap can exist without being referenced by any Pod. After creating it, you need to specify the consumption mechanism in `Pod.spec.containers` or `Pod.spec.volumes`.

### 7.1. Selecting a Single Key with `configMapKeyRef`

```yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: app-config
        key: APP_MODE
```

When the container is created, the value of `data.APP_MODE` becomes the `APP_MODE` environment variable. Use this method when the application only needs a few keys, you want explicit environment variable names, and you need to control dependencies on specific keys.

### 7.2. Importing Multiple Keys via `envFrom`

```yaml
envFrom:
  - configMapRef:
      name: app-config
```

Keys eligible as container environment variable names become environment variables. Across many Kubernetes versions, a valid ConfigMap key like `message.txt` may **not be suitable as an environment variable name** under cluster or application rules; check Events and do not assume every ConfigMap key becomes an env var.

To avoid compatibility errors, name keys meant for environment use with `UPPER_SNAKE_CASE`. When a prefix is needed:

```yaml
envFrom:
  - prefix: WEB_
    configMapRef:
      name: web-envfile
```

For example, `APP_MODE` from `web-envfile` becomes `WEB_APP_MODE` inside the container. The prefix does not alter the data stored inside the ConfigMap.

### 7.3. Mounting Data as Files

```yaml
volumes:
  - name: config-files
    configMap:
      name: app-config
      items:
        - key: message.txt
          path: message.txt
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: config-files
        mountPath: /etc/app-config
        readOnly: true
```

The example above is a **Pod spec snippet**, not a complete Pod. Inside the container, `/etc/app-config/message.txt` contains the value of key `message.txt` from the ConfigMap. The `items` field mounts only the needed keys; if `items` is omitted, every valid key is projected as a file in the mount directory.

**Note:** Mounting a ConfigMap onto an entire directory causes the existing contents at the mount point to be hidden by the volume inside the container. Do not mount directly over a directory containing important application files without understanding the image layout. If you only need to replace a single file, `subPath` can help, **but files mounted via subPath do not receive automatic ConfigMap updates**.

### 7.4. A Pod Can Use Both Env and Volumes

The same ConfigMap can be used for both environment variables and file mounts. The two methods **do not share the same update behavior**:

| Usage Method | When Value Is Resolved | When ConfigMap Changes |
| --- | --- | --- |
| `env.valueFrom.configMapKeyRef` | When container is created | Environment variable of a **running container does not change automatically** |
| `envFrom.configMapRef` | When container is created | Does not automatically change running container environment |
| ConfigMap volume (without subPath) | Kubelet projects keys as files | Files can be updated **after a delay**, depending on sync and cache |
| ConfigMap volume mounted via `subPath` | Content at mount time | **Does not receive automatic updates** for the subPath file |
| `immutable: true` | Read-only ConfigMap content in API | Cannot directly modify `data`/`binaryData` to produce changes |

**The application must re-read the file itself** or have a configuration reload mechanism when volume data changes. An updated file does not guarantee the running process automatically adopts the new values; many programs only read files at startup.

## 8. Complete Lab: Creating and Inspecting ConfigMaps Four Ways

This lab has two objectives: comparing ConfigMap **creation** methods and demonstrating **consumption/update** behavior. Commands assume a Bash environment on Linux/macOS or an equivalent Bash shell. In PowerShell, create files using an editor or corresponding PowerShell commands; **do not copy Bash heredocs verbatim into PowerShell**.

### 8.1. Confirm the Cluster and Create the Lab Namespace

Assume the test context is `kind-lab-k8s`; replace with the **actual context name you are authorized to use**. Do not run labs on production.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace app-lab
```

If namespace `app-lab` already exists, stop at the creation step and verify ownership, contents, and policies before reusing it. Do not delete or overwrite a shared namespace.

### 8.2. Prepare Local Files for Importing

Create a directory and configuration files **containing no secrets**:

```bash
mkdir -p ./lab-config

cat > ./lab-config/application.properties <<'EOF'
feature.checkout=true
retry.seconds=5
log.level=info
EOF

cat > ./lab-config/nginx.conf <<'EOF'
worker_processes 1;
events { worker_connections 128; }
EOF

cat > ./lab-config/settings.env <<'EOF'
APP_MODE=demo
LOG_LEVEL=info
RETRY_SECONDS=5
FEATURE_CHECKOUT=enabled
EOF
```

These are files on the **machine running kubectl**, not files created inside the cluster. For each `--from-file` or `--from-env-file` command, relative paths are resolved from the **current local working directory**.

### 8.3. Create Three ConfigMaps Using Imperative Commands

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-literal \
  --from-literal=APP_MODE=demo \
  --from-literal=LOG_LEVEL=debug \
  --from-literal=RETRY_SECONDS=5

kubectl --context=kind-lab-k8s -n app-lab create configmap web-files \
  --from-file=./lab-config/application.properties \
  --from-file=./lab-config/nginx.conf

kubectl --context=kind-lab-k8s -n app-lab create configmap web-envfile \
  --from-env-file=./lab-config/settings.env
```

Inspect:

```bash
kubectl --context=kind-lab-k8s -n app-lab get configmaps
kubectl --context=kind-lab-k8s -n app-lab get configmap web-literal -o yaml
kubectl --context=kind-lab-k8s -n app-lab get configmap web-files -o yaml
kubectl --context=kind-lab-k8s -n app-lab get configmap web-envfile -o yaml
```

Compare the number of keys and values; do not re-run `create` with the same name expecting an overwrite. To preview another approach like importing an entire directory, run:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap preview-directory \
  --from-file=./lab-config --dry-run=client -o yaml
```

The `settings.env` file will be included as the **content of a single file** when using `--from-file=directory`, unlike `--from-env-file` which parses it into four key/value pairs. This is an easily confused difference and should be checked via dry-run output.

### 8.4. Create the Fourth ConfigMap Using a Manifest

Save `app-config.yaml` per the template in section 6, then:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f app-config.yaml
kubectl --context=kind-lab-k8s apply -f app-config.yaml
kubectl --context=kind-lab-k8s -n app-lab get configmap app-config -o yaml
```

You now have four separate objects: `web-literal`, `web-files`, `web-envfile`, and `app-config`. They were created using different methods, yet all are Kubernetes ConfigMaps.

### 8.5. Create a Pod Consuming the Declarative ConfigMap

Save `consumer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-reader
  namespace: app-lab
  labels:
    app.kubernetes.io/name: config-reader
spec:
  restartPolicy: Always
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "APP_MODE at startup: $APP_MODE"
          while true; do sleep 30; done
      env:
        - name: APP_MODE
          valueFrom:
            configMapKeyRef:
              name: app-config
              key: APP_MODE
      volumeMounts:
        - name: config-files
          mountPath: /etc/app-config
          readOnly: true
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: config-files
      configMap:
        name: app-config
        items:
          - key: message.txt
            path: message.txt
```

This Pod does **not** run a web server or access external APIs; it simply waits so you can read the environment variable and file. Apply once ConfigMap `app-config` exists:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f consumer-pod.yaml
kubectl --context=kind-lab-k8s apply -f consumer-pod.yaml
kubectl --context=kind-lab-k8s -n app-lab \
  wait --for=condition=Ready pod/config-reader --timeout=180s
kubectl --context=kind-lab-k8s -n app-lab \
  exec pod/config-reader -c reader -- printenv APP_MODE
kubectl --context=kind-lab-k8s -n app-lab \
  exec pod/config-reader -c reader -- cat /etc/app-config/message.txt
```

Initial expected output:

```text
APP_MODE: demo
message.txt:
release=alpha
environment=lab
```

`printenv` only prints the value `demo`, while the summary above includes the key names for clarity.

### 8.6. Update the ConfigMap and Observe Both Consumption Types

In the lab, perform the update using `kubectl patch` on ConfigMap `app-config` only:

```bash
kubectl --context=kind-lab-k8s -n app-lab patch configmap app-config \
  --type=merge \
  -p '{"data":{"APP_MODE":"updated","message.txt":"release=beta"}}'
```

Note that this is a **write** operation: in a GitOps system, modify the manifest/source of truth instead of live patching. In this lab, we use patch to easily observe the effect without another controller.

Re-read from the API server:

```bash
kubectl --context=kind-lab-k8s -n app-lab get configmap app-config -o yaml
```

Re-read from the container:

```bash
kubectl --context=kind-lab-k8s -n app-lab \
  exec pod/config-reader -c reader -- printenv APP_MODE
kubectl --context=kind-lab-k8s -n app-lab \
  exec pod/config-reader -c reader -- cat /etc/app-config/message.txt
```

Expected results after kubelet syncs the volume change:

- `APP_MODE` in the running container **remains `demo`** because the environment was set when the container was created.
- `/etc/app-config/message.txt` eventually reflects `release=beta`. The update may take time due to kubelet sync periods and caching; **there is no guarantee it happens instantaneously**.
- The new file only contains `release=beta` because the patch replaced the entire value of key `message.txt`, without automatically preserving the `environment=lab` line.
- The test app is just sleeping so it needs no reload; a real application would need to re-read the file or restart according to its designed strategy.

If you want the Pod to pick up `APP_MODE=updated` via environment variable, you must **recreate the container/Pod** using an appropriate workflow. When a Deployment manages the workload, you typically update the manifest source and trigger a Pod template rollout via the controller/GitOps; changing a ConfigMap does **not automatically** make a Deployment create new replicas.

**Note on bare Pods in the lab:** Deleting Pod `config-reader` has no Deployment/ReplicaSet to recreate it automatically. In production, use a Deployment or appropriate controller if self-healing and rolling updates are required.

### 8.7. Controlled Cleanup

Before cleaning up:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n app-lab get pod,configmap
```

If namespace `app-lab` was created solely for this exercise, contains no resources from others, and does not need to be kept:

```bash
kubectl --context=kind-lab-k8s delete namespace app-lab
```

Deleting a namespace requests deletion of **all namespaced resources** inside it. If the namespace is shared, delete only the verified test objects instead of deleting the namespace.

The `./lab-config/*` files are local data on the learner's machine and are **not** deleted when deleting the namespace. You can keep them for later practice or clean them up according to workspace policy; never clean up directories broader than the confirmed path.

## 9. Updates, Versioning, and Configuration Immutability

### 9.1. Mutable ConfigMaps and Sync Mechanism

By default, a ConfigMap can be modified when a principal has permission. When data is updated:

1. The API server writes the new value.
2. Kubelet on the node running the Pod receives the new ConfigMap info via watch/cache/sync mechanisms.
3. If the Pod uses a standard ConfigMap volume, kubelet updates the projected volume contents.
4. The application must re-read the data to change behavior, or be rolled out/restarted.

Env values of **already created containers** are not updated automatically. Volume sync behavior also does not apply to `subPath` mounts. This is a **difference in mechanism**, not a persistent ConfigMap bug.

### 9.2. `immutable: true` When Configuration Should Not Change in Place

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config-v1
  namespace: app-lab
immutable: true
data:
  APP_MODE: "demo"
  message.txt: |
    release=alpha
```

An immutable ConfigMap prevents modifying `data`/`binaryData` and cannot be toggled back to mutable on the same object. With the immutable model, **create a new ConfigMap name** when contents change (for example `app-config-v2`), then update the Pod template to reference the new name so the controller rolls out.

Benefits:

- Prevents accidental modification of data currently referenced by Pods.
- Allows identifying which configuration version a Pod is using via the ConfigMap name.
- Can reduce configuration-watching load on kubelet/API server in certain scenarios.

Drawbacks:

- Increases the number of versioned objects; requires cleanup rules for old configs **once no consumers remain**.
- Requires updating references in the Pod template; new ConfigMaps are not automatically picked up by workloads.
- Cannot reuse the in-place update path of mutable ConfigMaps from lab 8.6.

### 9.3. Kustomize/Helm and Hash-Based Naming

Tools like Kustomize can generate ConfigMaps from literals/files and use names with a content-hash suffix under appropriate default settings. When content changes, a new name and updated references are generated, causing the Pod template to change and assisting rollouts.

This is a **deployment workflow**, not an automatic feature of every ConfigMap. With Helm, naming, checksum annotations, and rollout triggers depend on the specific chart design. Do not assume that adding a key to a ConfigMap will automatically trigger a Deployment rollout without a mechanism linking it to the Pod template.

## 10. Security, RBAC, and Operational Limits

### 10.1. ConfigMap Is Unsuitable for Secrets

ConfigMap data is not protected like a Secret merely because the object lives in the cluster. Backup systems, support dumps, `kubectl get -o yaml`, and inventories can export configuration data. Do not store:

- Database passwords, API access tokens, or secret keys.
- Client private keys, service account tokens, or cloud credentials.
- Personal information not permitted in manifests/repositories.
- URLs containing credentials in query strings or headers containing tokens.

If secrets are needed, use **Secret** along with encryption at rest, least-privilege RBAC, and external secret managers/rotation per policy. Even Secrets require proper protection; `base64` is not security encryption.

### 10.2. Read and Modify Permissions on ConfigMaps Are Separate Permissions

You can check permissions in the lab namespace:

```bash
kubectl --context=kind-lab-k8s -n app-lab auth can-i get configmaps
kubectl --context=kind-lab-k8s -n app-lab auth can-i list configmaps
kubectl --context=kind-lab-k8s -n app-lab auth can-i create configmaps
kubectl --context=kind-lab-k8s -n app-lab auth can-i update configmaps
kubectl --context=kind-lab-k8s -n app-lab auth can-i patch configmaps
```

An account that only needs to view configuration for diagnostics does not necessarily need `create/update/patch`. Anyone with permission to update a ConfigMap used by Pods can alter application behavior when the app re-reads config or when Pods restart, so do not treat this as a "metadata-only edit" permission.

Development teams must also consider **who has permission to create Pods or Deployments** in a namespace: if someone can run arbitrary workloads under a privileged ServiceAccount or mount resources with sensitive data, the risk extends beyond ConfigMap read permissions. RBAC design goes hand in hand with admission, ServiceAccounts, NetworkPolicies, and secure deployment mechanisms.

### 10.3. Frequently Changing Data and Scale

ConfigMap is suitable for **relatively small configuration that changes infrequently**. Do not use ConfigMap as:

- A transactional database or real-time counter.
- A job queue or user profile store.
- An artifact store of tens of MBs or streaming logs.
- A per-request messaging channel between Pods.

Continuously modifying ConfigMaps increases write/watch/reconcile load and can degrade update latency. For large or dynamic configuration, consider a configuration service, cache/database, object storage, or dedicated API according to requirements.

## 11. Common Troubleshooting

| Symptom | Possible Cause | Verification and Resolution |
| --- | --- | --- |
| `configmaps "app-config" not found` | ConfigMap not created yet, wrong name, or wrong namespace | `kubectl get cm -n ...`, check manifests and references |
| Pod `CreateContainerConfigError` | Required ConfigMap/key does not exist | `kubectl describe pod`, Events, `configMapKeyRef.key` |
| Environment has old value | Env is captured at container creation, not live-updated | Check Pod creation time; rollout/recreate per procedure |
| Mounted file unchanged right after patch | Kubelet cache/sync latency or app reads old data | Check API ConfigMap, wait for sync, check mount |
| File mounted via `subPath` does not receive updates | SubPath mechanism limitation | Change mount method or perform rollout on config change |
| `envFrom` missing some keys | Key names do not match cluster or app env var rules | `describe pod`/Events, name keys using `UPPER_SNAKE_CASE` |
| Mounting on `/etc/app` hides existing files | Volume mount obscures image contents at mount point | Choose a separate mount directory, review paths |
| Apply reports invalid data type | `data` contains non-string number/bool or invalid key | Quote values, check YAML/API validation |
| `AlreadyExists` on create | ConfigMap with that name already exists | Inspect existing object, choose a new name or use apply per source of truth |
| `Forbidden` | Missing RBAC permissions for get/create/patch/update | `kubectl auth can-i` in the right namespace |
| `immutable ConfigMap cannot be updated` | `immutable: true` | Create a ConfigMap with a new name, update reference, and roll out |
| Manifest apply succeeds but app still fails | Invalid config content or app has not reloaded | Check parser/health/logs, readiness, rollout, and config version |
| GitOps reverts content to old value | Another manifest source/controller is reconciling | Edit the repository/source of truth, avoid prolonged live patching |
| ConfigMap too large | Exceeds object size limit | Split or move data to an appropriate storage mechanism |
| File import missing data | Wrong local path/working directory, file not read as expected | Check local files and `--dry-run=client -o yaml` output |

### 11.1. Systematic Diagnostic Sequence

1. **Confirm target:** `kubectl config current-context`, namespace, ConfigMap name, and consumer.
2. **Inspect data stored on the API server:** `kubectl get configmap <name> -n <namespace> -o yaml`; avoid sharing output widely before reviewing.
3. **Inspect how the Pod consumes it:** `env`, `envFrom`, `volumes`, `volumeMounts`, `items`, `subPath`.
4. **Inspect Pod status and Events:** `describe pod` to find reference/permission and startup errors.
5. **Compare running container against new state:** env does not auto-change, volume may update with delay, application may only read config at startup.
6. **Check source of change:** GitOps/Helm/apply/patch, ownership, and change history.
7. **Fix at the declared source:** inspect diff, dry-run, deploy, and monitor the application after update.

Do not immediately delete Pods or ConfigMaps upon seeing an old value; first determine the consumption mechanism to avoid unnecessary disruption.

## 12. Practice Exercises and Self-Assessment Questions

### Exercise 1 — Predicting Keys/Values

Given three commands:

```bash
kubectl create configmap cm-a --from-literal=PORT=8080
kubectl create configmap cm-b --from-file=./lab-config/application.properties
kubectl create configmap cm-c --from-file=main.conf=./lab-config/nginx.conf
```

Write the corresponding `data` of each ConfigMap. Why does `cm-b` not automatically have keys `feature.checkout` and `log.level` even though `application.properties` contains those lines?

### Exercise 2 — Distinguishing env-file from File

A local file `settings.env` contains:

```dotenv
APP_MODE=demo
LOG_LEVEL=info
```

Compare `--from-file=./settings.env` and `--from-env-file=./settings.env`: how do the number of keys created, key names, and values differ? Which approach is suitable for an application needing the `APP_MODE` environment variable?

### Exercise 3 — YAML Values

Why should `MAX_RETRIES: "3"` be declared instead of `MAX_RETRIES: 3` in `data`? With `message.txt: |`, how is the trailing newline handled and why must the application reading the config understand this?

### Exercise 4 — Updating Configuration While a Container Is Running

A Pod gets `LOG_LEVEL` via `configMapKeyRef` and file `runtime.yaml` via a ConfigMap volume. You update both keys with `kubectl apply`, but the Pod does not restart. Predict the two observed outcomes and name two approaches for the application to receive the change in a controlled manner.

### Exercise 5 — Workflow Selection

A development team creates a ConfigMap using `--from-literal` in production, while a GitOps pipeline manages the same name from YAML. After every pipeline sync, the values revert to defaults. Analyze the source of conflict and propose a workflow to converge on **a single source of truth**.

### Exercise 6 — Data Protection

A colleague plans to put a DB password into `binaryData` thinking base64 provides secure encryption. Explain why this is incorrect and what a more appropriate credential management architecture is.

### Exercise 7 — Versioned Deployment Design

You want every ConfigMap change to trigger a rolling update so the application receives new environment variables. Compare two strategies: updating a checksum annotation in the Pod template versus creating a new ConfigMap by name/hash. State the risk of cleaning up old ConfigMaps too early.

### Exercise 8 — Writing an Error Remediation Runbook

New Pods hit `CreateContainerConfigError` after a PR renames key `APP_MODE` to `APPLICATION_MODE`. Write the order of `kubectl get/describe/auth can-i` commands to inspect and a rollback strategy that avoids losing serving capacity.

## 13. Key Takeaways and References

- **ConfigMap stores non-secret configuration**; `data` holds strings and `binaryData` holds base64-represented data, not encrypted secrets.
- **`--from-literal`** creates short key/values, **`--from-file`** imports file contents (defaulting the key to the filename), **`--from-env-file`** parses `KEY=VALUE` lines, and **YAML manifests** express desired state.
- **`create` differs from `apply`:** `create` creates objects; `apply` maintains declarative configuration. Do not let multiple tools overwrite the same ConfigMap without an agreed source of truth.
- **ConfigMaps do not enter Pods automatically.** Pods must reference them via `configMapKeyRef`, `envFrom`, or volumes in the same namespace.
- **Environment variables do not live-update; file volumes can typically update with a delay, except `subPath`.** Applications may need a reload or Pod rollout.
- **Immutable ConfigMaps** fit versioned configuration strategies: create a new object, update references, and perform a controlled rollout.
- **Operational safeguards:** verify context/namespace, RBAC, dry-run, ensure data contains no credentials, diff before changing, and check readiness after configuration is applied.

### References

- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/)
- [Kubernetes — Update Configuration via a ConfigMap](https://kubernetes.io/docs/tutorials/configuration/updating-configuration-via-a-configmap/)
- [Kubernetes — Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#configmap-immutable)
- [kubectl create configmap](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_configmap/)
- [Kubernetes — Declarative Management Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

# CreateContainerConfigError Due to Missing ConfigMap, Secret, or Misconfiguration

> **Chapter:** Workload Troubleshooting
>
> **Context:** Operating applications on Kubernetes according to desired state. When a Deployment fails to create containers due to an invalid ConfigMap/Secret reference, operators must read the Pod status accurately, identify the missing resource or key, fix the configuration at the source, and verify a safe rollout.

## 1. Understanding CreateContainerConfigError Accurately

`CreateContainerConfigError` is a **waiting reason** in a Kubernetes container's status. This reason typically appears when **kubelet cannot build the configuration required to start the container**, for example because an environment variable references a ConfigMap, Secret, or key that does not exist.

For example, a Deployment declares:

~~~yaml
env:
  - name: PAYMENT_ENDPOINT
    valueFrom:
      configMapKeyRef:
        name: checkout-settings
        key: payment_endpoint
  - name: PAYMENT_TOKEN
    valueFrom:
      secretKeyRef:
        name: checkout-credentials
        key: token
~~~

When the Pod is scheduled onto a node but ConfigMap `checkout-settings` or Secret `checkout-credentials` does not yet exist in the **same namespace as the Pod**, kubelet cannot retrieve the required value. The container has not been successfully created yet; therefore, application logs are usually unavailable.

A Pod may show `STATUS=CreateContainerConfigError` in `kubectl get pods`, though note that the `STATUS` column is how `kubectl` presents the prominent condition, not the name of `Pod.phase`. In many cases, `Pod.phase` remains `Pending`, while details appear under `status.containerStatuses[].state.waiting.reason` or `status.initContainerStatuses[].state.waiting.reason`.

### 1.1. Where the Error Sits in the Workload Lifecycle

~~~mermaid
flowchart TD
    A["Deployment creates ReplicaSet and Pod"] --> B["Scheduler selects node"]
    B --> C["Kubelet prepares container"]
    C --> D{"Are config references<br/>resolvable?"}
    D -- "No" --> E["Waiting:<br/>CreateContainerConfigError"]
    E --> F["Events report missing<br/>ConfigMap/Secret name or key"]
    F --> G["Fix resource or<br/>Pod template at source"]
    G --> C
    D -- "Yes" --> H["Create and run container"]
    H --> I{"Does application start cleanly?"}
    I -- "No" --> J["May enter CrashLoopBackOff<br/>or other state"]
    I -- "Yes" --> K["Verify readiness<br/>and rollout"]
~~~

**Key takeaway:** Kubernetes is still reconciling toward the desired state. This message does not mean you must delete the Pod immediately. Once the dependent configuration appears or is corrected, kubelet will generally retry creating the container.

### 1.2. Distinguishing from Easily Confused States

| Symptom | Stage with Issue | Where to Check First |
|---|---|---|
| `CreateContainerConfigError` | Kubelet cannot build container startup config; commonly involves `env`, `envFrom`, and required ConfigMap/Secret references | `kubectl describe pod`, `Events`, `waiting.message`, manifest |
| `ContainerCreating` with `FailedMount` | Unable to mount a volume from a ConfigMap/Secret/PVC or another source | Pod Events, `Volumes` section, mounted resources |
| `ErrImagePull` / `ImagePullBackOff` | Unable to pull image | Image name/tag, registry, imagePullSecrets, network |
| `CrashLoopBackOff` | Container ran previously, exited, and is restarting repeatedly | `kubectl logs --previous`, exit code, probes, application config |
| `RunContainerError` / `CreateContainerError` | Runtime encountered an error creating/running the container, possibly runtime config or node environment | Pod Events and kubelet/container runtime |
| `Pending` due to `FailedScheduling` | Scheduler has not placed Pod on an eligible node | CPU/RAM, taint/toleration, affinity, volume binding |
| `Running` but not `Ready` | Container is running but readiness has not passed | Readiness probe, logs, and dependencies |

Specifically, when a **volume-mounted ConfigMap/Secret** is missing, it usually triggers `FailedMount` events and keeps the container in `ContainerCreating`, rather than reliably displaying `CreateContainerConfigError`. Prioritize **Events and actual error messages** over guessing from a single status label.

## 2. Fast, Low-Impact Diagnostic Workflow

Suppose Deployment `checkout-api` runs in namespace `orders` and a Pod is reporting an error. Substitute the actual namespace, Deployment name, and Pod name before running commands.

### Step 1 — Identify Affected Pods

~~~bash
kubectl -n orders get deployments
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders get pods -l app=checkout-api --show-labels
~~~

Abbreviated example output:

~~~text
NAME                            READY   STATUS                       RESTARTS   AGE
checkout-api-785b8d6f8b-x2p9m  0/1     CreateContainerConfigError   0          3m
checkout-api-785b8d6f8b-v8q6j  0/1     CreateContainerConfigError   0          3m
~~~

`RESTARTS=0` together with `CreateContainerConfigError` suggests the container has never started. However, restart count alone does not prove the root cause; confirm using container status and Events. If only one Pod fails, compare Pod template, namespace, node, and creation time; if all replicas fail right after a rollout, look for a shared change in the release configuration.

### Step 2 — Read the Message from Kubelet

~~~bash
kubectl -n orders describe pod <POD_NAME>
~~~

Focus on these sections:

- `Containers` and `State: Waiting`, especially `Reason`.
- `Environment`: variables sourced from `ConfigMapKeyRef` or `SecretKeyRef`, and the `Optional` field.
- `Environment Variables from`: `envFrom` sources.
- `Volumes` and `Mounts` if the application reads config from files.
- `Events` near the bottom: kubelet usually names the offending ConfigMap, Secret, or key.

Illustrative event example:

~~~text
Warning  Failed  ...  kubelet  Error: configmap "checkout-settings" not found
~~~

Or:

~~~text
Warning  Failed  ...  kubelet  Error: couldn't find key payment_endpoint in ConfigMap orders/checkout-settings
~~~

Exact error strings vary across Kubernetes versions, reference types, and kubelet code paths. Do not rely on character-for-character matching of error messages.

### Step 3 — Inspect the Right Container or Init Container

~~~bash
kubectl -n orders get pod <POD_NAME> -o jsonpath='{range .status.containerStatuses[*]}{.name}{": "}{.state.waiting.reason}{" / "}{.state.waiting.message}{"\n"}{end}'
~~~

If the Pod has init containers, check them too:

~~~bash
kubectl -n orders get pod <POD_NAME> -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{": "}{.state.waiting.reason}{" / "}{.state.waiting.message}{"\n"}{end}'
~~~

A Pod can get stuck in `Init:CreateContainerConfigError` because an **init container** has an invalid reference, even when the main `containers` spec is completely valid.

### Step 4 — Inspect Events Chronologically

~~~bash
kubectl -n orders get events --sort-by=.lastTimestamp
~~~

If there are many Events, filter by Pod name using `--field-selector` appropriate for the Kubernetes Events API in use, or inspect the `Events` section of `kubectl describe pod`. Events have a retention window and may expire; when Events are missing, `waiting.message` and the manifest remain key evidence.

**Do not start with `kubectl logs`:** if the container has not started, there will be no application logs to read. A line like `container ... is waiting to start: CreateContainerConfigError` indicates you should return to `describe pod` and the manifest. `kubectl exec` cannot be used either when the container has not been created.

## 3. Three Common Root Cause Groups

### 3.1. Missing ConfigMap or Secret Entirely

Suppose a Pod in namespace `orders` requires:

~~~yaml
envFrom:
  - configMapRef:
      name: checkout-settings
  - secretRef:
      name: checkout-credentials
~~~

These resources must exist in the **same namespace `orders`**. A ConfigMap with the same name in `default` or `staging` does not satisfy a reference inside a Pod in `orders`; `configMapRef` and `secretRef` on a Pod do not allow cross-namespace references.

Verify object existence:

~~~bash
kubectl -n orders get configmap checkout-settings
kubectl -n orders get secret checkout-credentials
kubectl -n orders get configmaps
kubectl -n orders get secrets
~~~

If `NotFound`, locate the proper definition in your manifest/Helm/Kustomize/GitOps repo or secret management system in use, then deploy the dependency into the right namespace. Avoid creating an empty placeholder object just to clear the Pod error: the application may depend on specific keys to run safely.

**Deployment ordering issues:** applying a Deployment before its ConfigMap/Secret is created can cause this state temporarily. Once the valid dependency appears, kubelet normally retries automatically. If the error persists, double-check names, keys, namespaces, and the latest Events.

### 3.2. Object Exists but Is Missing a Required Key

Suppose the Pod requests:

~~~yaml
env:
  - name: PAYMENT_ENDPOINT
    valueFrom:
      configMapKeyRef:
        name: checkout-settings
        key: payment_endpoint
  - name: PAYMENT_TOKEN
    valueFrom:
      secretKeyRef:
        name: checkout-credentials
        key: token
~~~

However, the ConfigMap only contains key `payment_url`, or the Secret only contains `api_token`. Kubelet cannot locate the declared key; with `optional` defaulting to `false`, the container can enter `CreateContainerConfigError`.

Inspect keys in a ConfigMap:

~~~bash
kubectl -n orders describe configmap checkout-settings
kubectl -n orders get configmap checkout-settings -o yaml
~~~

For a Secret, prefer checking **key names and sizes** via:

~~~bash
kubectl -n orders describe secret checkout-credentials
~~~

There is no need to decode or print Secret values to prove the `token` key exists. Values in `Secret.data` are base64-encoded when shown in manifests, and **base64 is not security encryption**; never paste this content into tickets, logs, chats, or screenshots.

Check common pitfalls:

- Case mismatch: `TOKEN` and `token` are two distinct keys.
- Confusing the object's `metadata.name` with a `data` key inside it.
- Renaming a key in the ConfigMap/Secret without updating the Pod template.
- Hash-suffixed names generated by Kustomize/Helm while a consuming manifest still points to the old name.
- Manifest applying the dependency to the wrong namespace.

### 3.3. Inconsistent Reference Configuration

Fields behave differently:

| Declaration | What to Check | Common Symptom When Wrong |
|---|---|---|
| `env[].valueFrom.configMapKeyRef` | `name` and `key` exist in a ConfigMap in the same namespace; `optional` matches intent | `CreateContainerConfigError` when required object/key is missing |
| `env[].valueFrom.secretKeyRef` | `name` and `key` exist in a Secret in the same namespace; do not confuse secret name with key | `CreateContainerConfigError` when required object/key is missing |
| `envFrom[].configMapRef` | ConfigMap exists; source name is right | `CreateContainerConfigError` when required source is missing |
| `envFrom[].secretRef` | Secret exists; source name is right | `CreateContainerConfigError` when required source is missing |
| `volumes[].configMap` / `volumes[].secret` | Object, `items[].key`, `optional`, mount path | Often `FailedMount` / `ContainerCreating`; read Events |
| `env[].valueFrom.fieldRef` | Field path supported by Kubernetes; valid manifest | May be rejected by the API or cause config failure depending on context |
| `envFrom[].prefix` | Whether variable names remain valid after prepending the prefix | May emit Events about skipped keys while container still runs |

**Important boundary:** wrong **value contents**—such as an invalid database connection URL, wrong password, wrong port, or a format rejected by the app—are usually **not** caught by kubelet during container creation. The container may start and then crash, fail readiness, or report application errors. `CreateContainerConfigError` points to kubelet **failing to resolve/prepare container configuration**, not every business-logic misconfiguration.

## 4. Reading Manifests to Trace the Actual Reference

A Pod can be created by a Deployment, CronJob, Job, StatefulSet, or DaemonSet. When managed by a controller, the durable configuration source is typically the **Pod template in the workload controller** or the corresponding manifest/Helm chart/GitOps file.

Inspect the current workload configuration:

~~~bash
kubectl -n orders get deployment checkout-api -o yaml
kubectl -n orders describe deployment checkout-api
kubectl -n orders get pod <POD_NAME> -o yaml
~~~

Note that Pod/Deployment YAML output may contain inline `value` environment variables, including sensitive data if misconfigured; share only the relevant reference sections.

Check **all containers** thoroughly: `spec.containers`, `spec.initContainers`, and if applicable during investigation, ephemeral containers. For each container, cross-check `env`, `envFrom`, and `volumeMounts`; at the Pod level, inspect `volumes`. Do not conclude "the Secret already exists" when the Pod actually points to a **different Secret name**.

The dependency chain can be visualized as:

~~~mermaid
flowchart LR
    D["Deployment / Pod template"] --> R["env / envFrom"]
    D --> V["volumes / volumeMounts"]
    R --> C["ConfigMap: name + key"]
    R --> S["Secret: name + key"]
    V --> C
    V --> S
    C --> N["Same namespace as Pod"]
    S --> N
    N --> O["Kubelet prepares container"]
~~~

A single release change can simultaneously alter `name`, `key`, namespace, Helm release version, and dependent configurations. Therefore, compare the **live manifest on the cluster** against the **intended manifest from the deployment source**, rather than only looking at one sample file in a repository.

## 5. Remediation Examples for env and envFrom

### 5.1. Direct References Using configMapKeyRef and secretKeyRef

Suppose a release declares:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: registry.example.invalid/checkout-api:1.8.3
          env:
            - name: PAYMENT_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: checkout-settings
                  key: payment_endpoint
            - name: PAYMENT_TOKEN
              valueFrom:
                secretKeyRef:
                  name: checkout-credentials
                  key: token
~~~

Kubernetes will look up:

- `ConfigMap/orders/checkout-settings` containing `data.payment_endpoint`;
- `Secret/orders/checkout-credentials` containing `data.token`.

If the ConfigMap was created with `data.payment_url`, decide whether to fix the **key name in the configuration source** or fix **`configMapKeyRef.key` in the Deployment**, based on the contract between the application and configuration. Do not guess which key is right without checking what the application expects.

Example valid ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: orders
data:
  payment_endpoint: "https://payments.example.invalid"
~~~

For production Secrets, references must point to objects managed by your organization's secret management workflow. Avoid putting real secrets into repositories or documentation examples.

### 5.2. envFrom Importing All Keys from an Object

~~~yaml
envFrom:
  - configMapRef:
      name: checkout-settings
  - secretRef:
      name: checkout-credentials
~~~

Unlike `configMapKeyRef`/`secretKeyRef`, `envFrom` imports multiple keys as environment variables. Missing the entire required object can prevent the container from being configured. However, a **specific missing key** inside the object simply means that variable is not imported; kubelet does not know whether the application expects it. The application may start and fail later.

If a ConfigMap key name is invalid under the environment variable naming rules used by the runtime/Kubernetes, Kubernetes may **skip the invalid keys and emit a warning Event** while still creating the container. Thus, an Event warning about an environment variable is not necessarily `CreateContainerConfigError`.

If using `prefix` to avoid collisions, ensure application code reads the prefixed variable name.

### 5.3. `optional` Is Not a Default Fix

~~~yaml
env:
  - name: PAYMENT_ENDPOINT
    valueFrom:
      configMapKeyRef:
        name: checkout-settings
        key: payment_endpoint
        optional: true
~~~

`optional: true` allows skipping a missing object/key for that reference. Similarly, `envFrom[].configMapRef`, `envFrom[].secretRef`, and volume sources support optionality via their respective fields.

Only choose `optional: true` when the **application has a clear, verified fallback** and the variable is genuinely optional. If missing a payment endpoint, credential, or encryption key lets the application boot with an insecure configuration, setting `optional: true` can mask deployment bugs. For required dependencies, keep `optional: false` (the default) and provide the proper resource.

## 6. When a ConfigMap or Secret Is Mounted as a Volume

Example:

~~~yaml
spec:
  containers:
    - name: checkout-api
      image: registry.example.invalid/checkout-api:1.8.3
      volumeMounts:
        - name: runtime-config
          mountPath: /etc/checkout
          readOnly: true
  volumes:
    - name: runtime-config
      configMap:
        name: checkout-settings
        items:
          - key: application.yaml
            path: application.yaml
~~~

If `checkout-settings` does not exist or lacks `data.application.yaml` without appropriate optionality configured, volume preparation can fail. Common symptom:

~~~text
Warning  FailedMount  ...  MountVolume.SetUp failed for volume "runtime-config": ...
~~~

The container may still display `ContainerCreating`. This is why you must read `Volumes`, `Mounts`, and `Events` rather than looking only for `CreateContainerConfigError`.

When updating a ConfigMap/Secret used as a volume, distinguish:

- For **normal volumes**, Kubernetes can propagate updated mounted contents after a delay; the application may still require a reload or restart to pick them up.
- For **mounts using `subPath`**, ConfigMap/Secret updates are not automatically reflected into the mounted file through the standard volume update mechanism.
- For **environment variables**, values are resolved when the container is created. A running container does not automatically receive updated values from a ConfigMap/Secret. To take effect, new containers/Pods must be created through an appropriate rollout.
- When a missing object prevented a Pod from starting, creating that object may be enough for kubelet to retry automatically; do not immediately delete the Pod or restart the entire Deployment.

## 7. Controlled Lab: Induce the Error and Fix It

The lab below uses an NGINX Deployment solely to test **kubelet's environment variable preparation stage**. NGINX does not read the two illustrative variables, isolating container creation behavior from business logic.

**Prerequisites:** permission to create namespaces, Deployments, ConfigMaps, and Secrets in a practice cluster. Do not run in production namespaces. The manifests and values below are for lab use only.

### Step 1 — Create a Dedicated Namespace

~~~bash
kubectl create namespace lab-config-error
~~~

### Step 2 — Save the Failing Deployment Manifest to `demo-deployment.yaml`

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-check
  namespace: lab-config-error
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-check
  template:
    metadata:
      labels:
        app: config-check
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          env:
            - name: API_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: runtime-config
                  key: api_endpoint
            - name: ACCESS_TOKEN
              valueFrom:
                secretKeyRef:
                  name: runtime-secrets
                  key: access_token
~~~

Apply and observe:

~~~bash
kubectl apply -f demo-deployment.yaml
kubectl -n lab-config-error get pods -w
~~~

Press Ctrl+C to exit the watch command. With both the ConfigMap and Secret missing, the Pod may transition to `CreateContainerConfigError`. If intermediate states like `Pending`/`ContainerCreating` appear, wait for kubelet to process and inspect details:

~~~bash
kubectl -n lab-config-error describe deployment config-check
kubectl -n lab-config-error get pods -l app=config-check
kubectl -n lab-config-error describe pod <POD_NAME>
~~~

Note the resource names kubelet reports missing in `Events`. Messages may repeat as kubelet retries.

### Step 3 — Create the Right ConfigMap and Secret

Save the two resources below to `demo-deps.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: runtime-config
  namespace: lab-config-error
data:
  api_endpoint: "https://api.example.invalid"
---
apiVersion: v1
kind: Secret
metadata:
  name: runtime-secrets
  namespace: lab-config-error
type: Opaque
stringData:
  access_token: "DEMO_ONLY_DO_NOT_USE"
~~~

`stringData` is used here strictly for the lab example: values are written in plaintext in the file, so never use real credentials. In real deployments, provision Secrets through an appropriate secret management workflow.

~~~bash
kubectl apply -f demo-deps.yaml
kubectl -n lab-config-error get configmap runtime-config
kubectl -n lab-config-error describe secret runtime-secrets
kubectl -n lab-config-error rollout status deployment/config-check --timeout=120s
kubectl -n lab-config-error get pods -l app=config-check
~~~

Expected result: once both objects and keys are valid, kubelet retries automatically, creates the container, and the Deployment can reach `READY 1/1`. The retry timing is not necessarily instantaneous. If it still fails, read the **latest** Events to look for another missing dependency or wrong key; do not assume success just because you applied the file.

### Step 4 — Test a Wrong-Key Scenario

In the lab, rename the ConfigMap's `api_endpoint` key to `api_url`, **and recreate the Pod** so kubelet re-evaluates the env reference. A new Pod is needed because running containers keep the variables resolved at creation time.

One way in the **lab namespace** is to edit `demo-deps.yaml`, apply the ConfigMap, and then run:

~~~bash
kubectl apply -f demo-deps.yaml
kubectl -n lab-config-error rollout restart deployment/config-check
kubectl -n lab-config-error get pods -w
~~~

Now the new Pod requests `api_endpoint` while the ConfigMap only has `api_url`, producing a config error. Restore the `api_endpoint` key in the file and reapply. Kubelet will retry creating the failing container; no extra restart is needed if the issue was solely a missing dependency.

### Step 5 — Clean Up the Lab

After confirming there are no other important resources in the dedicated lab namespace:

~~~bash
kubectl delete namespace lab-config-error
~~~

Deleting a namespace is destructive to everything inside it; only run this on a lab namespace under your management.

### Outcome Checklist

- When a dependency is missing, you can point out `waiting.reason` and the ConfigMap/Secret name reported in `Events`.
- You can distinguish "missing object" from "object exists but missing key".
- After adding the dependency, a new or waiting Pod can be brought to running state by kubelet.
- When changing values for a **running container**, you understand why environment variables do not update automatically.
- You do not need to read real Secret values to diagnose key names.

## 8. Handling Properly in Deployments and GitOps/Helm Systems

### 8.1. Fix the Source of Truth, Not Only the Failing Pod

Pods managed by a Deployment are replaceable resources. If you run `kubectl edit pod` directly or manually create a ConfigMap as a "temporary patch", the next reconcile/rollout can reintroduce the error.

The operational workflow should be:

1. Identify the Pod's owner and the active release name, such as Deployment/ReplicaSet or Helm release.
2. Compare the live cluster manifest against the configuration managed in Git, Helm values, or Kustomize overlays.
3. Fix the resource name, key, namespace, and Secret/ConfigMap provisioning order at the **deployment source**.
4. Sync again through your pipeline/GitOps according to organizational procedures, then monitor Pod Events and the rollout.
5. Check readiness and logs/metrics after the container starts to confirm the business issue is resolved, not just the waiting state.

When using Kustomize `configMapGenerator` or `secretGenerator`, resource names may carry a hash suffix; Kustomize usually updates references in recognized fields, but overlays or custom structures can leave a reference unrewritten. Inspect the **rendered manifest** and **actual resource names in the namespace** to confirm. For Helm, compare the actual names generated by the chart, including release prefixes and namespaces.

### 8.2. When Is a Rollout Restart Needed?

| Situation | Usually Appropriate Action |
|---|---|
| Pod waiting in `CreateContainerConfigError` because ConfigMap/Secret does not exist yet | Create or fix the dependency; observe kubelet retry first |
| Pod waiting due to wrong name/key reference in Pod template | Fix template at source and roll out new Pods |
| Pod already running, need to update **environment variable values** from ConfigMap/Secret | New Pods/containers are needed to pick up values; perform a controlled rollout |
| Pod already running, ConfigMap/Secret mounted as normal volume was updated | Verify update propagation and how the app reloads; restart if the app requires it |
| Pod mounts ConfigMap/Secret via `subPath` | New Pods are required to pick up updated file contents |
| Only an old error event exists, Pod is already `Running`/`Ready` | Check recent Events and health; do not restart just for historical Events |

`kubectl rollout restart` on a Deployment modifies the Pod template and triggers a rollout, which can cause impact if replicas are insufficient, readiness is misconfigured, or disruption budgets are unsuitable. Do not treat it as a universal fix-all command.

### 8.3. Safe Deployment Ordering

In pipelines, ensure dependencies **already exist and are verified** before or alongside the workload consuming them. For Secrets provisioned by an external controller, account for asynchrony: creating a custom resource does not mean the target Secret has finished reconciling.

You can add verification steps in your pipeline:

~~~bash
kubectl -n orders get configmap checkout-settings
kubectl -n orders get secret checkout-credentials
kubectl -n orders rollout status deployment/checkout-api --timeout=180s
~~~

`get` commands only verify existence; **they do not verify all keys are present**. For required dependencies, validate schemas, key names, or use admission/CI checks on rendered manifests. Avoid treating "any Secret exists" as a signal of release readiness.

## 9. Diagnostic Pitfalls and How to Avoid Them

| Hasty Conclusion | Why It Can Be Wrong | How to Verify |
|---|---|---|
| "Pod is Pending, so CPU is insufficient." | `Pending` also covers containers waiting on config after scheduling | Check `PodScheduled`, `waiting.reason`, and Events |
| "Secret error means we must grant RBAC to the app's ServiceAccount." | Kubelet normally fetches Secrets for env/volumes on the Pod's behalf using node permissions/mechanisms, not the app's ServiceAccount API calls | Read kubelet messages and verify name/key/namespace first; only investigate authorization if Events say `Forbidden` |
| "The Secret is already in the cluster." | The Secret may be in a different namespace or have a different name | `kubectl -n <namespace> get secret <name>` |
| "Having the right object name is enough." | `secretKeyRef`/`configMapKeyRef` also require the inner key | Compare `key` against the actual list of keys |
| "Updating the ConfigMap makes the running process pick up new env vars." | Env vars are resolved at container creation | Create new Pods via an appropriate rollout |
| "Just delete the Pod to fix it." | The Deployment will create a new Pod with the same broken template | Fix the dependency or Pod template at the source |
| "No logs means it cannot be investigated." | Container has not started, so Events and status are the primary sources | `describe pod`, `waiting.message` |
| "Every ConfigMap/Secret error produces CreateContainerConfigError." | Volume mounts typically report `FailedMount`; bad values can cause runtime crashes | Read actual status and Events |
| "Setting `optional: true` is safe." | Can hide mandatory configuration | Verify config contract and application fallback behavior |
| "Once CreateContainerConfigError disappears, the deployment is healthy." | Container can still crash or fail readiness | Monitor readiness, logs, metrics, and rollout status |

## 10. Production Incident Response Workflow

When a Kubernetes release triggers `CreateContainerConfigError`, prioritize confirming the **scope of impact** and **exact cause** before intervening.

**Phase 1 — Scope.** Record namespace, Deployment, affected Pods/ReplicaSets, image/version, rollout timestamp, Ready Pod count, and waiting Pod count. Check whether older-version replicas are still serving traffic. This governs urgency and rollback choices.

**Phase 2 — Extract Evidence.** Capture `State/Reason/Message` of the affected container and the latest Events. Record the exact ConfigMap/Secret/key name reported by kubelet. Inspect references in the Pod template and corresponding key lists; do not extract Secret values.

**Phase 3 — Cross-Reference Deployment Source.** If a Secret has not appeared because the secret management system is failing, investigate that controller or upstream pipeline. If the template has the wrong name/key, fix it in source control/Helm/Kustomize. If the error only affects the new release and impacts production, rolling back may restore service per organizational procedure—provided the previous revision and its dependencies remain valid.

**Phase 4 — Fix and Confirm.** After applying or syncing configuration, monitor kubelet retries, Pod readiness, rollout progress, and subsequent errors. If the status transitions from `CreateContainerConfigError` to `CrashLoopBackOff`, that is a **separate error at the application startup stage** requiring log and probe inspection; do not mark the incident resolved just because the old status vanished.

**Phase 5 — Prevent Recurrence.** Add dependency name/key validation in CI, align deployment ordering, verify target Secret reconciliation, control resource update permissions, and document name/key changes in configuration contracts. Use monitoring such as `kube_pod_container_status_waiting_reason` or equivalent Kubernetes signals if collected, combining duration and affected-replica thresholds to avoid noisy alerts on transient delays.

### Final Verification Command Set

~~~bash
kubectl -n orders get deployment checkout-api
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders describe pod <POD_NAME>
kubectl -n orders get events --sort-by=.lastTimestamp
kubectl -n orders rollout status deployment/checkout-api --timeout=180s
~~~

If the Pod is Running but not Ready, inspect readiness probes and logs for the right container next. For containers that never started, never treat `kubectl logs` as the sole diagnostic source.

## 11. Self-Check Scenarios

**Scenario A:** A Deployment in namespace `orders` requires `secretKeyRef.name=payment-secret`, but a Secret with that name only exists in namespace `payments`.

**Explanation:** Pod references cannot access Secrets across namespaces; a valid Secret is needed in `orders`, or the secret distribution architecture must be adjusted. Changing a namespace inside an environment variable does not change the reference mechanism.

**Scenario B:** The ConfigMap exists, but the Pod requests `key: APP_PORT` while `data` only has `app_port`.

**Explanation:** Name and case mismatch; with a required `configMapKeyRef`, kubelet can report the missing key and wait in `CreateContainerConfigError`. Fix the key contract at the source.

**Scenario C:** A ConfigMap mounted at `/etc/app/config.yaml` is missing; the Pod shows `ContainerCreating` and Event `FailedMount`.

**Explanation:** The error is at the volume preparation stage. Do not force-fit the diagnosis into `CreateContainerConfigError`; inspect the object, `items[].key`, mount path, and relevant system permissions.

**Scenario D:** Adding `optional: true` lets the Pod run, but the application crashes due to missing credentials.

**Explanation:** Kubelet's dependency check was bypassed, yet the application still needs credentials. Restoring the required reference and ensuring a valid Secret is the proper fix.

**Scenario E:** A Secret was updated while the Pod was running, yet the application still uses the old credential from env.

**Explanation:** Environment variables do not automatically update in running processes. A rollout creating new Pods is needed, with service readiness checks and credential rotation planning.

## 12. Key Principles to Remember

1. `CreateContainerConfigError` is a **container waiting reason**, usually because kubelet cannot resolve a required configuration reference.
2. Prioritize `kubectl describe pod`, `waiting.message`, and **Events**: they pinpoint missing resources or keys more clearly than `kubectl get pods`.
3. Check **namespace, object name, key name, reference type, and container**; Secret/ConfigMap namespaces must match the Pod's namespace for standard env/volume references.
4. Distinguish **env/envFrom** errors from **volume mount** errors and **post-startup application crashes**. Each requires different evidence and fixes.
5. Fix at the **managed configuration source** and let controllers/kubelet reconcile. Recreate Pods only when applying an updated Pod template or refreshing env vars in running processes.
6. Never print Secret contents for debugging, never use `optional: true` to hide required dependencies, and always verify **Ready + rollout + application behavior** after fixing.

Once you understand the boundary between kubelet, ConfigMap/Secret references, and container lifecycle, you can resolve `CreateContainerConfigError` in a verifiable sequence: **identify the failing Pod and container → read Events → match object/key/namespace → fix configuration source → confirm workload returns to desired state**.

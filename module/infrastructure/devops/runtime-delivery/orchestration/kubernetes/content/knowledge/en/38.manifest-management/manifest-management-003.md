# Using Kustomize with Bases, Overlays, and Transformations

> **Chapter:** Manifest Management
>
> **Module Scope:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Practice deploying, updating, monitoring, and troubleshooting cluster workloads following desired-state principles and safe operations.

## 1. Why Do We Need Kustomize?

Suppose an application has a Deployment and Service deployed across three environments: `dev`, `staging`, and `prod`. Most configuration is identical: container ports, readiness probes, selectors, Service ports, and ConfigMap references. However, environments differ in namespace, replica count, image, resources, and environment variables. If you copy the entire YAML into three separate versions and edit them manually, a security patch or readiness update can easily be missed in one environment.

**Kustomize** lets you maintain one shared configuration (**base**) and describe environment differences using **overlays**. Kustomize reads the manifest tree, applies transformations, and outputs final Kubernetes manifests. The tool does not run Pods itself, does not maintain a reconciliation loop, and does not create resources merely because you run `build`.

After this lesson, learners will be able to:

1. Organize bases and overlays into a directory tree with a clear source of truth, without duplicating full Deployments/Services.
2. Use `kustomization.yaml`, `resources`, `namePrefix`, `namespace`, `labels`, `images`, and `replicas`.
3. Distinguish Strategic Merge patches from JSON Patch (RFC 6902) and choose the right approach for each change.
4. Generate ConfigMaps via `configMapGenerator`, understanding name hashing and how Kustomize updates references.
5. Render, diff, dry-run, and apply using `kubectl kustomize`, `kubectl diff -k`, and `kubectl apply -k`.
6. Recognize common errors involving selectors, namespaces, patch targets, object names, and differences between build tooling and live cluster state.

**Scope note:** The manifests below are a self-contained Kubernetes lab; apply them only to a sandbox cluster where you have permission. Learners use Bash/WSL for illustrative commands. Different `kubectl` versions may embed different Kustomize versions than the standalone `kustomize` binary; in real pipelines, pin and test the tool version.

## 2. Mental Model: Base → Overlay → Output

```mermaid
flowchart LR
    B["base: Deployment, Service, ConfigMap generator"] --> D["dev overlay"]
    B --> P["prod overlay"]
    D --> TD["Kustomize build: dev YAML"]
    P --> TP["Kustomize build: prod YAML"]
    TD --> KD["kubectl apply -k: cluster"]
    TP --> KP["kubectl apply -k: cluster"]
```

| Concept | Role | Self-Check Question |
|---|---|---|
| `base` | Reusable shared set of manifests | Does it contain only what is truly identical across environments? |
| `overlay` | A `kustomization.yaml` referencing the base and adding transformations/patches | Are the differences minimal and transparent? |
| `resources` | Lists files or subdirectories containing child resources/Kustomizations | Are relative paths accurate from the current kustomization's location? |
| Transformer | Modifies names, labels, namespaces, images, replicas, and eligible fields | Could it unintentionally alter selectors or reference names? |
| Patch | Modifies selected fields on a resource | Does the target match the right Kind/name and does the patch match its structure? |
| Generator | Generates ConfigMaps/Secrets from literals or files | Does the hashed name change when content changes? |
| Render/build | Transformed YAML output not yet sent to the cluster | Can it be validated independently of the live cluster? |
| Apply | Sends desired state to the API server for controllers to reconcile | Are namespace, permissions, admission, and capacity ready beforehand? |

**Example:** The base defines Deployment `web` with 2 replicas and a Service `web`. The `dev` overlay prefixes it as `dev-web` with 1 replica; `prod` prefixes it as `prod-web` with 3 replicas and higher resource requests. Updating the readiness probe in the base propagates to both outputs on rebuild, while overlays retain the ability to override specific fields.

A base does not necessarily have to be applied directly. In practice, bases are usually reusable building blocks, while overlays are the deployable units.

## 3. Building a Lab with One Base and Two Overlays

### 3.1. Directory Tree

Create the following directory tree in your own practice workspace:

```text
kustomize-lab/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        ├── kustomization.yaml
        └── patch-resources.yaml
```

All render commands below assume your terminal is in the `kustomize-lab` directory. The `../../base` path inside an overlay is resolved **relative to the overlay directory**, not your current terminal working directory.

### 3.2. Base: Deployment

File `base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app.kubernetes.io/name: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
          envFrom:
            - configMapRef:
                name: app-settings
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

Explanation:

- `selector.matchLabels.app: web` must match the `app: web` label in the Pod template. This selector identifies Pods belonging to the Deployment; once a Deployment is created, its selector is immutable across most update operations.
- The container uses `nginx:alpine` so the base does not dictate a fixed tag for every environment. **Overlays must choose fixed tags**, and production should pin images by digest after testing; floating tags like `alpine` are insufficient for reproducible deployments.
- `envFrom.configMapRef.name: app-settings` references a ConfigMap generated by `configMapGenerator`; the rendered name will include a prefix and hash. Kustomize recognizes standard Kubernetes references like `configMapRef` and updates them accordingly.
- The base uses small requests/limits so the lab runs on test clusters. Production sizing must come from measured CPU/RAM usage and SLOs.

### 3.3. Base: Service

File `base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
```

The Service selects Pods with `app: web` and forwards traffic to the container port named `http`. Both the Deployment and Service are named `web` because they have different `kind`s; when rendered, `namePrefix` renames both resources, while selector `app: web` continues to work.

### 3.4. Base: Kustomization and ConfigMap Generator

File `base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - deployment.yaml
  - service.yaml

configMapGenerator:
  - name: app-settings
    literals:
      - APP_MODE=base
      - LOG_LEVEL=info
```

`kustomization.yaml` is **Kustomize's configuration file**, not a resource submitted directly to the Kubernetes API. `resources` tells Kustomize which resources to read; `configMapGenerator` generates an additional ConfigMap containing `APP_MODE` and `LOG_LEVEL`. By default, a content-hash suffix is appended to the ConfigMap name, triggering rollouts when configuration changes and keeping references updated.

Test-render the base (no cluster access required):

```bash
kubectl kustomize ./base
```

In the output, locate the Deployment, Service, and generated ConfigMap. The ConfigMap name takes the form `app-settings-<hash>`; the Deployment references the exact transformed name. Exact hashes **are not fixed** across arbitrary contents or tool versions, so never hardcode them into `envFrom`.

**Note:** With the sample NGINX image, `APP_MODE` and `LOG_LEVEL` are environment variables illustrating configuration—they do not directly alter the HTML page served. You can inspect their values with `printenv` after deployment; real applications need code that reads and acts on those variables.

## 4. Dev Overlay: Transforming Names, Namespace, Image, and Config

File `overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - ../../base

namePrefix: dev-
namespace: demo-dev

labels:
  - pairs:
      app.kubernetes.io/part-of: kustomize-lab
      environment: dev
    includeSelectors: false
    includeTemplates: true

replicas:
  - name: web
    count: 1

images:
  - name: nginx
    newTag: 1.28-alpine

configMapGenerator:
  - name: app-settings
    behavior: merge
    literals:
      - APP_MODE=dev
      - LOG_LEVEL=debug

patches:
  - target:
      group: apps
      version: v1
      kind: Deployment
      name: web
    patch: |-
      - op: replace
        path: /spec/template/spec/containers/0/resources/requests/cpu
        value: 50m
```

Transformations and expected outcomes:

| Setting | Base | After Dev Overlay |
|---|---|---|
| `resources` | Deployment + Service + ConfigMap generator | Inherits full base configuration |
| `namePrefix` | `web`, `app-settings-<hash>` | `dev-web`, `dev-app-settings-<hash>` |
| `namespace` | No fixed namespace set | Namespaced resources placed in `demo-dev` |
| `labels` | Has `app: web` label for Pod selection | Adds `environment: dev` and `app.kubernetes.io/part-of` |
| `replicas` | 2 | 1 |
| `images` | `nginx:alpine` | `nginx:1.28-alpine` |
| `configMapGenerator` | `APP_MODE=base`, `LOG_LEVEL=info` | `APP_MODE=dev`, `LOG_LEVEL=debug` |
| `patches` | CPU request 25m | CPU request 50m |

Key details:

- `behavior: merge` tells Kustomize to merge the overlay's `app-settings` entry with the same-named generator from the base. Omitting `behavior` when declaring two generators with the same ID can fail the build with a duplicate resource error. `behavior: replace` replaces the entire source content; with `merge`, untouched keys remain intact.
- `labels.includeSelectors: false` prevents adding environment labels to Service/Deployment selectors. `includeTemplates: true` adds the environment label to the Pod template so Pods can be queried by environment. This is intentional because selectors on existing Deployments generally cannot be changed arbitrarily.
- `replicas.name: web` and patch target `name: web` use the **original source name** from the base. Kustomize tracks resource identities across renames when applying patches; inspecting the rendered output is mandatory verification.
- JSON Patch `op: replace` works only if the target JSON path already exists. In the base, `resources.requests.cpu` on the first container already exists, making the patch valid. When container lists may change order, selecting elements by index `0` requires careful consideration.

Render:

```bash
kubectl kustomize ./overlays/dev
```

Self-check the output: Deployment named `dev-web` in namespace `demo-dev`, `replicas: 1`, image `nginx:1.28-alpine`, CPU request `50m`, Service named `dev-web`, generated ConfigMap with `APP_MODE=dev`. `envFrom.configMapRef.name` in the Deployment must point to **the ConfigMap name with prefix and hash**, no longer the raw string `app-settings`.

## 5. Prod Overlay: Strategic Merge and Resource Configuration

Production requires more replicas and a larger CPU/RAM budget. Differences remain in the overlay; never duplicate the entire base manifest.

File `overlays/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - ../../base

namePrefix: prod-
namespace: demo-prod

labels:
  - pairs:
      app.kubernetes.io/part-of: kustomize-lab
      environment: prod
    includeSelectors: false
    includeTemplates: true

replicas:
  - name: web
    count: 3

images:
  - name: nginx
    newTag: 1.28-alpine

configMapGenerator:
  - name: app-settings
    behavior: merge
    literals:
      - APP_MODE=prod
      - LOG_LEVEL=warn

patches:
  - path: patch-resources.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: web
```

File `overlays/prod/patch-resources.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      containers:
        - name: web
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
```

This is a **Strategic Merge** patch: Kustomize merges fields from the patch into the Deployment rather than replacing the whole manifest. For known Kubernetes types, the containers list is merged by `name`, so only container `web` receives the updates. Do not assume every list merges by `name`: merge rules depend on each field's schema, and custom resources may lack the same merge semantics.

After rendering:

```bash
kubectl kustomize ./overlays/prod
```

Expect Deployment `prod-web` in `demo-prod` with `3` replicas, `maxUnavailable: 0`, container `web` using `nginx:1.28-alpine`, requests `100m CPU/64Mi RAM`, and limits `500m CPU/256Mi RAM`. The new ConfigMap has `APP_MODE=prod` and `LOG_LEVEL=warn`; Service `prod-web` still selects the right Pods.

**Comparing the Two Patch Approaches:**

| Criterion | Strategic Merge (prod) | JSON Patch RFC 6902 (dev) |
|---|---|---|
| Syntax | YAML fragment matching Kubernetes resource structure | List of `op` operations with `path` and `value` |
| Example | Updating `spec.template.spec.containers` by `name` | `replace` at `/spec/template/spec/containers/0/resources/requests/cpu` |
| Pros | Readable for multi-field changes in Pod templates | Precise for `add`/`replace`/`remove` or specific nested fields |
| Risks | List merge rules vary by schema; CRD patching can be unpredictable | Wrong path/index fails or mutates the wrong element |
| When to use | Structural patches on standard Kubernetes resources | Small operations requiring deletion or exact JSON path targeting |

Modern Kustomize unifies patching under `patches`; legacy keys like `patchesStrategicMerge` and `patchesJson6902` are deprecated in favor of `patches` in newer releases. In CI environments, verify the syntax supported by your pinned Kustomize version.

### 5.1. Why Shouldn't Overlays Modify Selectors?

A Deployment's `spec.selector.matchLabels` determines which Pods belong to the controller. Adding `environment: prod` to the selector without synchronizing the Pod template prevents the controller from selecting Pods properly; if the Deployment already exists, modifying the selector will be rejected by the API server because it is immutable.

The lab uses:

```yaml
labels:
  - pairs:
      environment: prod
    includeSelectors: false
    includeTemplates: true
```

Expected result:

```text
Deployment selector: app=web
Pod template labels: app=web, environment=prod
Service selector:    app=web
```

Because the dev and prod overlays reside in different namespaces, each Service sees only Pods within its own namespace. In larger systems, if a namespace hosts multiple workloads sharing `app: web`, Services could match too broadly; design unique, durable labels and selectors in the base from the start. When changing an existing Deployment's selector is required, create a resource migration plan rather than hot-patching.

## 6. Understanding Transformation Order, Generators, and References

### 6.1. Kustomize Does More Than Concatenate YAML Files

YAML files listed under `resources` are loaded into a resource set. Kustomize identifies resources by `apiVersion`, `kind`, `metadata.name`, and namespace; it then runs generators and transformers before emitting final YAML. Overlays can stack multiple layers on top of a base, though deeper layering makes tracing the origin of a modified field harder.

Treat the **rendered manifest** as the artifact for review and deployment, rather than any single source file. Never rely on guessing the internal execution order of multiple transformers if an outcome depends on that order: keep overlays clear, avoid multiple patches modifying the same field, and inspect rendered output in CI.

Flow in the lab:

```text
base/deployment.yaml                 image: nginx:alpine
base/kustomization.yaml              app-settings (APP_MODE=base)
        |
        v
overlays/prod/kustomization.yaml     namePrefix, namespace, images, replicas,
                                     labels, configMapGenerator merge
overlays/prod/patch-resources.yaml   resources, rollout strategy
        |
        v
kubectl kustomize overlays/prod
  - Deployment: prod-web, namespace demo-prod, replicas 3
  - Service: prod-web, selector app=web
  - ConfigMap: prod-app-settings-<hash>, APP_MODE=prod
  - envFrom.configMapRef.name: prod-app-settings-<hash>
```

### 6.2. ConfigMap Name Hashing and Rollout Impact

By default, `configMapGenerator` appends a content-hash suffix. Suppose the base name is `app-settings`:

| Point in Time | Example Output Name | Outcome |
|---|---|---|
| Prod overlay has `LOG_LEVEL=warn` | `prod-app-settings-abc123...` | Pod template references ConfigMap hash A |
| Change `LOG_LEVEL=error` and rebuild | `prod-app-settings-def456...` | Pod template references ConfigMap hash B |
| Apply new build | Deployment Pod template changes | Deployment controller executes rollout per Deployment strategy |

Suffixes in the table are **illustrative only**, not predictable hash values. Because `configMapRef` lives inside `spec.template`, changing the referenced name updates the Pod template and triggers new Pods. When applications read environment variables only at startup, this mechanism is very useful.

However:

- `kubectl apply -k` **does not automatically garbage-collect** old hashed ConfigMaps. After multiple applies, unreferenced ConfigMaps may remain. Delete them only after verifying no old workloads, rollback revisions, or jobs still need them.
- Setting `generatorOptions.disableNameSuffixHash: true` keeps the ConfigMap name fixed. When content changes, the Deployment Pod template **does not change**; existing Pods reading env vars will not pick up new values. Use this only when you have a separate restart/reload mechanism and understand the consequences.
- For volume-mounted files, update behavior depends on mount type. ConfigMap files mounted via `subPath` **do not** receive automatic updates through standard volume refreshes; the app needs a restart or an alternative strategy.
- Kubernetes Secrets can be created with `secretGenerator`, yet a Kubernetes "Secret" does not mean its values are encrypted in Git. Never place real passwords or tokens into `literals` in source control; use a secret manager, encrypted secret workflow, or external secret controller.

Illustrative example of generating from a file (not part of the lab, as it requires `app.env`):

```yaml
configMapGenerator:
  - name: app-settings
    envs:
      - app.env
```

`app.env` might contain `APP_MODE=dev` and `LOG_LEVEL=debug`. Kustomize reads the file **at build time**; if the path is wrong or the file is absent in CI, the build fails. To override specific keys from a base generator in an overlay, use `behavior: merge` as in the lab; with file sources, verify exact keys and check for duplicates after merging.

### 6.3. Name Transformations and Resource References

`namePrefix`, `nameSuffix`, and `namespace` can affect multiple resources, not just Deployments. Kustomize generally updates standard Kubernetes references such as:

- `Deployment.spec.template.spec.containers[*].envFrom.configMapRef.name` and `secretKeyRef.name`.
- Standard ConfigMap/Secret volume mounts in Pod spec.
- Service references in standard fields recognized by transformers.

**Do not assume Kustomize automatically rewrites every text string containing a resource name.** For instance, a URL like `http://web:80` inside `ConfigMap.data` or a custom CRD field may not be updated by `namePrefix`. In those cases, configure field-aware transformers/`replacements`, or maintain environment-specific configuration explicitly. Always inspect rendered output and test the application.

### 6.4. When to Use `replacements`?

`replacements` extracts a field from a source resource and injects it into one or more target fields. It is useful when copying a **prefixed Service name** into a configuration field instead of hardcoding `prod-web`. Conceptual illustration:

```text
Source: Service web -> metadata.name
Target: Deployment web -> a field holding the Service name
Output: transformed source.name copied to target field
```

For `replacements` to work in practice, the target field must exist or be created with the appropriate option, and selectors must target the right resource. Verify exact paths against the resource schema. For standard fields already covered by built-in reference transformers like `configMapRef` in the lab, you **do not need** manual `replacements`.

### 6.5. Other Common Transformers

| Mechanism | Used For | Cautions |
|---|---|---|
| `nameSuffix` | Marking release/variant in resource names | Reference names and DNS names may change |
| `commonAnnotations` / `annotations` | Attaching metadata such as owner/team/commit | Never place sensitive data in annotations |
| `labels` | Applying uniform labels | `includeSelectors` can affect immutable selectors |
| `images` | Changing image name/tag/digest without editing Deployment | Requires reproducibility and image provenance controls |
| `replicas` | Adjusting controller replica counts | HPA may continue adjusting replicas after apply |
| `patches` | Modifying fields by Kind/name/label selector | Target matching and patch ordering can conflict |
| `components` | Bundling reusable features shared across overlays | Requires supporting Kustomize version and dependency management |

Avoid packing too many transformations into a single overlay if reviewers cannot easily understand a change's intent. When multiple patches overwrite the same field, simplify the base/overlay structure.

## 7. Safe Workflow: Render, Validate, and Apply

Kustomize is integrated into `kubectl` via `-k` flags and `kubectl kustomize`. The standalone `kustomize build` binary can also be used if installed. Both can produce slightly different output when embedded engine versions differ; standardize on **one pinned version** across local machines, CI, and GitOps.

### 7.1. Always Start by Rendering Without a Cluster

Run from the `kustomize-lab` directory:

```bash
kubectl version --client
kubectl kustomize ./base
kubectl kustomize ./overlays/dev
kubectl kustomize ./overlays/prod
```

You can save build outputs to temporary files **in a test directory** for review:

```bash
kubectl kustomize ./overlays/dev > dev-rendered.yaml
kubectl kustomize ./overlays/prod > prod-rendered.yaml
```

These rendered files are for inspection or passing to validation steps; avoid committing them as a second source of truth if your pipeline deploys directly from overlays. Never hand-edit a rendered file and expect Kustomize to preserve those edits on the next build.

Verify visually or with YAML/schema tools:

- Does the total resource count equal exactly three objects per environment: Deployment, Service, and generated ConfigMap?
- Does every namespaced object have the right `metadata.namespace`?
- Do Service `metadata.name` and `spec.selector` match Pod `metadata.labels`?
- Is `Deployment.spec.selector.matchLabels` a subset of `Pod template labels`?
- Does `envFrom.configMapRef.name` point to the prefixed and hashed ConfigMap name?
- Do `replicas`, image tag, resources, readiness/liveness probes, and rollout strategy match the overlay?
- Are there no plaintext Secrets, floating image tags, or annotations containing sensitive info in the output?

Validation flow:

```mermaid
flowchart TD
    A["Modify base/overlay"] --> B["kubectl kustomize"]
    B --> C{"Render error?"}
    C -->|Yes| D["Fix paths, patches, targets, generators"]
    D --> B
    C -->|No| E["Review YAML + schema/policy validation"]
    E --> F{"Passed?"}
    F -->|No| D
    F -->|Yes| G["Check context, namespace, RBAC, capacity"]
    G --> H["Server-side dry-run and diff"]
    H --> I["Apply -k in sandbox"]
    I --> J["Rollout + EndpointSlice + HTTP test"]
```

### 7.2. Preparing Dedicated Namespaces for the Lab

Overlay `namespace: demo-dev` and `namespace: demo-prod` **only assign namespaces to resources**—they do not create `Namespace` objects. When practicing on a verified sandbox cluster:

```bash
kubectl config current-context
kubectl get nodes -o wide

# Run only if permitted to create these two lab namespaces.
kubectl create namespace demo-dev --dry-run=client -o yaml | kubectl apply -f -
kubectl create namespace demo-prod --dry-run=client -o yaml | kubectl apply -f -
```

These namespace creation commands are idempotent: `--dry-run=client -o yaml` generates a Namespace manifest and `apply -f -` submits desired state to the API. However, if `demo-dev` or `demo-prod` **is already used by someone else**, do not use this lab to write into those namespaces. Pick an assigned namespace and update `namespace` in the overlays before applying.

### 7.3. API Validation, Diff, and Apply

Once the namespaces exist, run server-side dry-run:

```bash
kubectl apply -k ./overlays/dev --dry-run=server
kubectl apply -k ./overlays/prod --dry-run=server
```

`--dry-run=server` asks the API server to validate create/update requests as far as possible, including schema, admission, and RBAC; it does not guarantee Pods will schedule, pull images, or meet SLOs. Missing permissions or nonexistent namespaces cause dry-run to reject even valid renders.

Preview diff against live cluster state:

```bash
kubectl diff -k ./overlays/dev
kubectl diff -k ./overlays/prod
```

`kubectl diff` typically returns exit code `0` for no differences, `1` when differences exist, and greater than `1` on errors. Do not treat exit code `1` as a test failure when it represents a valid diff; CI scripts must handle these exit codes explicitly.

Once reviewed and confirmed within sandbox scope:

```bash
kubectl apply -k ./overlays/dev
kubectl apply -k ./overlays/prod

kubectl -n demo-dev rollout status deployment/dev-web --timeout=180s
kubectl -n demo-prod rollout status deployment/prod-web --timeout=180s
```

Kustomize only generates manifests; Pods reaching Ready still depends on controllers, the scheduler, node capacity, image registries, admission policies, and cluster networking.

### 7.4. Verifying Live State

Inspect objects in both namespaces:

```bash
kubectl -n demo-dev get deployments,pods,services,configmaps -o wide
kubectl -n demo-prod get deployments,pods,services,configmaps -o wide

kubectl -n demo-dev get pods -l app=web,environment=dev
kubectl -n demo-prod get pods -l app=web,environment=prod

kubectl -n demo-dev get endpointslices -l kubernetes.io/service-name=dev-web
kubectl -n demo-prod get endpointslices -l kubernetes.io/service-name=prod-web
```

Expect **1** Ready Pod in dev and **3** Ready Pods in prod, assuming sufficient cluster capacity and no external controller altering `replicas`. Cross-check ConfigMap names and environment variables:

```bash
kubectl -n demo-dev exec deployment/dev-web -- printenv APP_MODE
kubectl -n demo-dev exec deployment/dev-web -- printenv LOG_LEVEL

kubectl -n demo-prod exec deployment/prod-web -- printenv APP_MODE
kubectl -n demo-prod exec deployment/prod-web -- printenv LOG_LEVEL
```

Expected values are `dev`/`debug` and `prod`/`warn`. If `kubectl exec` hits a starting Pod or lacks permissions, check Pod Ready state and RBAC rather than immediately blaming the generator.

To verify via the Service, open a terminal:

```bash
kubectl -n demo-dev port-forward service/dev-web 8080:80
```

In another terminal:

```bash
curl -fsS --max-time 5 http://127.0.0.1:8080/
```

Receiving the default NGINX page confirms the HTTP path through the Service works. Stop `port-forward` with `Ctrl+C`. To test prod, pick another local port like `8081` and forward to `service/prod-web`. A single `200` request only proves the sample HTTP path—it does not replace monitoring, load testing, or business-logic verification for real applications.

### 7.5. Cleaning Up After Practice

Clean up only when the namespaces were created specifically for the lab and verified to hold nobody else's resources. Inspect resources first, then delete:

```bash
kubectl -n demo-dev get all,configmaps
kubectl -n demo-prod get all,configmaps

kubectl delete -k ./overlays/dev
kubectl delete -k ./overlays/prod
```

`kubectl delete -k` deletes resources rendered by the overlay **in its current state**. It may leave behind older hashed ConfigMaps from earlier applies. For **these two lab-only namespaces**, after confirming it is safe, you can delete the namespaces to clean up remaining objects:

```bash
kubectl delete namespace demo-dev demo-prod
```

Never use `delete namespace` as routine cleanup in shared environments. In production, manage stale resources via GitOps/prune workflows, inventories, retention policies, and explicit rollback plans.

## 8. Common Real-World Changes and Verification

### 8.1. Updating Images Without Modifying the Base

Suppose an image tested in dev needs promotion. Update `images.newTag` in the target environment's overlay, then render and review the diff. For example:

```yaml
images:
  - name: nginx
    newName: nginx
    newTag: 1.28-alpine
```

In this lesson, tags are illustrative. In production pipelines, promote images by **immutable digest**, recording provenance and security scan results. Reusing a mutable tag pushed multiple times can cause two deploys with the same `newTag` config to run different image contents.

Do not edit `base/deployment.yaml` merely to change an image for prod alone, as every inheriting overlay would be affected unintentionally. If a change is meant as a shared standard across all environments, edit the base and review rendered output for **every overlay**.

### 8.2. Modifying Requests/Limits and Assessing Impact

The prod overlay uses a patch to raise `requests` to 100m CPU/64Mi RAM and `limits` to 500m CPU/256Mi RAM. Because this modifies the Pod template, applying it triggers a rollout. Before applying on large clusters:

- Check total requests against `Node.allocatable`, namespace quotas, `LimitRange`, and scheduler constraints.
- Check `maxSurge`/`maxUnavailable`, PDBs, and headroom for creating new Pods during a rolling update.
- Monitor `Pending`, `OOMKilled`, CPU throttling, startup latency, and client availability.
- Avoid changing image, probes, resources, and replicas simultaneously when you need to isolate root causes if a rollout fails.

If a patch edits `spec.replicas` while the overlay also uses the `replicas` transformer, you have two configuration sources targeting the same field. Pick one mechanism per change type to avoid hard-to-control overrides.

### 8.3. Updating a ConfigMap and Verifying the Rollout

In your sandbox, change `LOG_LEVEL=debug` to `LOG_LEVEL=trace` in the dev overlay, then run:

```bash
kubectl kustomize ./overlays/dev
kubectl diff -k ./overlays/dev
```

Verify three expected differences: `data.LOG_LEVEL` in the ConfigMap, the ConfigMap's new hashed name, and `Deployment.spec.template.spec.containers[0].envFrom` referencing the new hash. After review, re-apply:

```bash
kubectl apply -k ./overlays/dev
kubectl -n demo-dev rollout status deployment/dev-web --timeout=180s
kubectl -n demo-dev exec deployment/dev-web -- printenv LOG_LEVEL
```

Output `trace` proves the new Pod picked up the updated configuration. To revert, set the value back to `debug` in the overlay and render/diff/apply again. Do not assume `kubectl rollout undo` alone restores every generator change: old hashed ConfigMaps might have been pruned; source configs and retained objects must support rollback.

### 8.4. Adding a Staging Environment

You can add `overlays/staging/kustomization.yaml` referencing `../../base` with appropriate namespace, prefix, image tag, replicas, and patches. Avoid copying the prod directory wholesale and accidentally leaving unintended settings behind. In larger trees, multi-tier overlays or Kustomize components can share reusable blocks, but keep the dependency graph readable because every change must ultimately be inspected in rendered YAML.

Minimal staging overlay example:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namePrefix: staging-
namespace: demo-staging
replicas:
  - name: web
    count: 2
images:
  - name: nginx
    newTag: 1.28-alpine
configMapGenerator:
  - name: app-settings
    behavior: merge
    literals:
      - APP_MODE=staging
      - LOG_LEVEL=info
```

This overlay is illustrative only; to deploy it, create a dedicated `demo-staging` namespace, verify prerequisites, and add policies/labels per project standards.

## 9. Integrating Kustomize into CI/CD and GitOps

Kustomize is a manifest rendering tool; CI/CD or GitOps automates validation and deployment. A sound review workflow should:

1. Edit the base for shared behavior; edit overlays for environment-specific settings.
2. Build **all affected overlays** using the same pinned tool version in CI.
3. Validate YAML/schemas, Kubernetes API deprecations, namespaces, selectors, image provenance, security policies, and quotas.
4. Diff outputs against previous versions, paying special attention to `spec.selector`, `Service`, `RBAC`, `NetworkPolicy`, `PVC`, and webhooks.
5. Run dry-run/diff against a staging cluster if authorized; apply via an approved deployment workflow.
6. Monitor rollout, synthetic requests, metrics, and alerts; record commit/config versions for rollback.

Simple Bash pipeline example for the **render and file-check step only**:

```bash
set -eu
kubectl kustomize ./overlays/dev > dev-rendered.yaml
kubectl kustomize ./overlays/prod > prod-rendered.yaml

# Illustrative only: confirm files were generated and are non-empty.
test -s dev-rendered.yaml
test -s prod-rendered.yaml
```

These commands are not full production validation: YAML can be syntactically valid yet violate schemas, policies, or namespaces, or fail to schedule Pods. Use a validator loaded with the right Kubernetes schemas and your organization's policy-as-code before deploying.

With GitOps (e.g., Argo CD or Flux), point to the **overlay** path and pay attention to the controller/renderer's Kustomize version. If someone concurrently runs manual `kubectl apply -k` on resources reconciled by GitOps, the next sync may overwrite the manual change. Maintain one agreed desired-state source; emergency changes must have a process for reconciling back to Git and tracking drift.

### 9.1. Kustomize vs. Helm and Plain YAML

| Approach | Best Fit | Limitations to Remember |
|---|---|---|
| Plain YAML | Few resources, single environment, simple changes | Easily duplicates config across environments |
| Kustomize | Shared base, differing overlays, desire to review concrete YAML | Not a general-purpose template engine; complex patches get hard to maintain |
| Helm | Packaging charts, highly parameterized deploys, chart-based release management | Template logic/values can be hard to review without rendering |
| GitOps + Kustomize/Helm | Continuous reconciliation and auditing of desired state | Must manage source of truth, permissions, drift, and renderer versions |

You do not have to pick exclusively one tool: Helm can install third-party add-ons while Kustomize manages internal manifests; a GitOps controller can render both from defined sources. Decide based on complexity, testability, and release mechanisms.

## 10. Troubleshooting Kustomize

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| `kubectl kustomize` reports path/file not found | `resources` or `patches.path` resolved incorrectly relative to `kustomization.yaml` | Check directory tree, relative paths, and case sensitivity on Linux runners |
| `may not add resource with an already registered id` | Two resources share group/version/kind/name/namespace or duplicate generator ID | Review `resources`, `configMapGenerator`, and `behavior` |
| `no matches for Id` / patch missing target | Wrong `kind`, `apiVersion`, `metadata.name`, or patch target | Compare with base, render layer by layer, check source names |
| JSON Patch reports missing path | `op: replace` or `remove` points to a nonexistent field | Check full path and array index; use `add` if creating the field is intended |
| Strategic Merge yields unexpected output | List does not merge on assumed key; patch overrides other values | Inspect final YAML, schema, and patch ordering/overlap |
| Service has no Ready EndpointSlice | Selector mismatch with Pod labels; Pods not Ready or wrong namespace | Inspect `Service.spec.selector`, Pod labels, readiness, and namespace |
| Pod reports ConfigMap/Secret not found | Generator not rendered, hardcoded reference name, wrong namespace, untransformed custom reference | Compare output names with `envFrom`/volume references |
| Build succeeds but `kubectl apply -k` reports `namespace not found` | `namespace` transformer does not create the Namespace | Create the permitted namespace beforehand or include Namespace resource appropriately |
| Apply rejects immutable selector | Transformer/patch alters `Deployment.spec.selector` on a live resource | Keep selectors stable; plan a resource migration if a change is unavoidable |
| No rollout after ConfigMap change | Hashing disabled, Pod template unchanged, or app reads files differently | Compare Pod templates; inspect generator options and reload strategy |
| HPA changes replicas after apply | HPA and `replicas`/`spec.replicas` both control replica count | Clarify HPA field ownership; avoid repeated applies causing contention |
| Local output differs from GitOps output | Different Kustomize/plugin version, path, or source revision | Pin versions, record commit, and compare build artifacts |

### 10.1. Short Diagnostic Sequence

When output is wrong, trace from **source to output**:

```bash
kubectl kustomize ./base
kubectl kustomize ./overlays/dev
kubectl kustomize ./overlays/prod
```

If the base is wrong, fix the base. If only an overlay is wrong, inspect `resources`, `namePrefix`, `namespace`, `labels`, `replicas`, `images`, `configMapGenerator`, and `patches`. Only if rendered output is accurate while the live cluster is wrong should you investigate Events, admission, scheduler, controllers, HPA, Service EndpointSlices, and permissions. These are two distinct failure domains: **rendering** and **runtime reconciliation**.

Useful commands for inspecting live objects post-apply:

```bash
kubectl -n demo-dev describe deployment dev-web
kubectl -n demo-dev describe service dev-web
kubectl -n demo-dev get events --sort-by=.metadata.creationTimestamp
```

If Pods are `Pending` or `CrashLoopBackOff`, check `kubectl describe pod` and logs; Kustomize does not resolve image pull, CNI, CSI, readiness, or node resource failures.

## 11. Reinforcement Exercises and Evaluation Criteria

### Exercise A — Analyzing Output Without a Cluster

From the lab tree in Sections 3–5, use `kubectl kustomize` to fill in the following table using **actual values from the rendered YAML**:

| Field | Dev | Prod |
|---|---|---|
| Namespace | ... | ... |
| Deployment name | ... | ... |
| Replica count | ... | ... |
| Image | ... | ... |
| CPU request | ... | ... |
| Memory limit | ... | ... |
| `APP_MODE` value in ConfigMap | ... | ... |
| Hashed ConfigMap name | ... | ... |
| `envFrom.configMapRef.name` | ... | ... |
| Service selector | ... | ... |

**Success criteria:** Both outputs contain Deployment, Service, and ConfigMap; each Deployment references its environment's matching ConfigMap, selectors match Pod labels, and no duplicate YAML IDs exist. Both columns differ as intended in namespace, prefix, replicas, config, and requests. You do not need to memorize exact hash strings—just verify the reference and generated ConfigMap name match.

### Exercise B — Changing One Field and Predicting Impact

Change `LOG_LEVEL=debug` to `LOG_LEVEL=trace` in the dev overlay while keeping other files unchanged, then re-render. Answer:

1. Which resource name is expected to change because generator input changed?
2. Does the Deployment's Pod template change?
3. Does the Service selector change?
4. Do you need to edit `base/deployment.yaml` directly to update the ConfigMap name?
5. After re-applying, should you verify Pod rollout and `printenv LOG_LEVEL`?

**Success criteria:** Accurately explain hashing and reference updates, distinguishing changes to ConfigMap/Pod template from Service selectors. If executed on a test cluster, observe new Pods using `trace` with no ConfigMap lookup errors.

### Exercise C — Intentionally Breaking a Patch (Render-Only)

In the dev overlay, change the JSON Patch path from:

```text
/spec/template/spec/containers/0/resources/requests/cpu
```

to:

```text
/spec/template/spec/containers/0/resources/requests/nonexistent
```

Keep `op: replace` and run `kubectl kustomize ./overlays/dev`. Record the error. Restore the original path and re-render.

**Success criteria:** Explain why `replace` requires the target field to exist, why this is a **build-time** error, and why you must never try to "fix" it by applying invalid unrendered manifests. No cluster access required.

### Exercise D — Checking Selectors and Planning a Rollout

Suppose you plan to set `includeSelectors: true` for the `environment` label in the prod overlay and re-apply to an existing Deployment. Analyze:

- How would the Deployment selector, Pod template labels, and Service selector change?
- If the Deployment is already running in the cluster, which constraint risks rejecting the update?
- How can you keep a durable selector in the base while still tagging Pods with environment labels?
- Before changing prod configuration, how should you check Ready Pods, capacity, `maxSurge`, `maxUnavailable`, and synthetic requests?

**Success criteria:** Never include immutable selector changes in an ordinary rollout; understand that a syntactically valid build can still be rejected by the API or cause disruption.

### Self-Check Questions

1. Why should shared configuration live in the base and differences in overlays? Give an example of a change that belongs in the base versus one that belongs in prod.
2. How does `kubectl kustomize ./overlays/prod` differ from `kubectl apply -k ./overlays/prod`?
3. When an overlay specifies `namespace: demo-prod`, why can Kubernetes still report the namespace does not exist?
4. Why is `labels.includeSelectors: false` helpful for existing Deployments?
5. In the lab, how does `behavior: merge` differ from `behavior: replace` in `configMapGenerator`?
6. When `LOG_LEVEL` changes, why do the ConfigMap name and Pod template reference change along with it?
7. When is Strategic Merge more readable than JSON Patch? Why can patching a container array by index be risky?
8. If `kubectl kustomize` renders cleanly yet Pods remain `Pending`, which layer should you inspect?
9. Why should you avoid managing the same `spec.replicas` field simultaneously with an overlay, manual scaling, and HPA?
10. In GitOps, what can happen if an operator manually runs `kubectl apply -k` with manifests that differ from Git?

**Expected outcome:** Learners can design Kubernetes manifests around **shared bases + intentional overlays**, use transformers such as `namePrefix`, `namespace`, `labels`, `images`, `replicas`, `configMapGenerator`, and `patches`, and verify output before deploying. Safe operations require treating **rendered YAML, admission, and actual workload state** as three complementary verification steps rather than assuming a successful build proves the cluster or application is ready.

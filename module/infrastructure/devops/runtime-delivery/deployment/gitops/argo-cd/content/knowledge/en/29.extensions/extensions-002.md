# Designing a Sidecar Plugin with Discovery, Init, and Generate

A Config Management Plugin (CMP) lets Argo CD delegate manifest generation to tools installed in a repo-server sidecar. A good design makes clear when the plugin is selected, how inputs are prepared, and how results are returned so Argo CD can distinguish valid manifests from a failed render.

This lesson designs a small CMP with marker discovery, a controlled `init` step, and a `generate` step that keeps stdout clean. We package tools/scripts inside a managed image, register the sidecar, and test with an Application that creates only a ConfigMap. The goal is to understand the plugin contract before integrating complex renderers or sensitive credentials.

## 1. CMP sits at the manifest generation step

```mermaid
flowchart LR
    G[Selected repository and revision] --> R[repo-server fetches source]
    R --> D[Discovery or plugin name]
    D --> C[CMP server in sidecar]
    C --> I[init for the generate run]
    I --> B[generate returns YAML or JSON]
    B --> V[Argo CD reads and compares manifests]
    V --> S[Sync by policy and permissions]
    S --> K[Kubernetes API and workload]
```

CMP is a renderer, not a separate deployment controller. The plugin should return desired objects for Argo CD to manage; do not call `kubectl apply`, `helm install`, or create cluster resources inside `init`/`generate`. If the plugin deploys on its own, users no longer have full visibility into side effects through Argo CD diff/sync.

Helm, Kustomize, and Jsonnet already have native support. If the need is simply standard Kustomize rendering, using native support usually reduces operational overhead. The lab uses Kustomize as an available tool to focus on the CMP lifecycle; a real system should only add a plugin when there is a clear requirement that native flows cannot satisfy.

Plugins run code within an Argo CD trust domain. Administrators are responsible for the image, configuration, tools, and permissions granted to the plugin. Official documentation is at [Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

## 2. Three phases and the output contract

| Phase | Question | Output/exit code to understand |
| --- | --- | --- |
| Discovery | Does the plugin match this source? | For `find.command`, requires exit 0 and non-empty stdout to match |
| init | Are prerequisites and prepared data valid for this render? | Non-zero exit fails generate; output is not treated as manifests |
| generate | What are the desired objects? | Stdout contains only Kubernetes YAML/JSON objects; errors must exit non-zero |

`init` is not a Pod `initContainer` and does not run only once when the sidecar starts. It runs per manifest generation according to the CMP mechanism; it can be invoked again on refresh, cache miss, revision change, or parameter change.

`generate` is not a PreSync hook. It can run when a user merely views a diff/manifest before deciding to sync. Therefore both `init` and `generate` must avoid side effects outside the render environment and must not treat "the plugin is running" as a signal that release has been authorized.

## 3. Design narrow and intentional discovery

### 3.1. Dedicated marker for the plugin

Choose a marker that appears only in source paths needing the plugin, such as `.cmp-lab`. Do not use `*.yaml` to match nearly every application, or bare `Chart.yaml` when you need to distinguish native charts from charts handled by a special renderer.

In this lesson we use:

```yaml
discover:
  fileName: .cmp-lab
```

This is a `fileName` glob inside the source directory per the plugin API, not a regex. A marker indicates the source intends to use the renderer, not that its contents are trusted. Anyone with repo write access can add the marker, so discovery does not replace Git review, AppProject, and plugin governance.

### 3.2. Distinguishing `fileName`, `find.glob`, and `find.command`

Pick only one mechanism in the primary configuration. `fileName` uses a simple glob; `find.glob` can serve nested directory patterns per tool capabilities; `find.command` allows custom logic but must remain fast, side-effect free, and produce clear match output.

If switching to `find.command`, `test -f marker` succeeding without printing anything will not be enough to match. Conversely, a `find` command that finds no files may exit 0 with empty stdout. Verify both conditions against your release's discovery contract.

Do not declare multiple fields assuming they are ANDed together. Current documentation specifies precedence when multiple mechanisms are present; a more reviewable approach is to specify exactly one. With `find.command`, verify the actual working directory and set of files passed in your installation; do not assume relative paths across every step are identical.

### 3.3. Explicit naming or auto-discovery

With `metadata.name: learning-renderer` and `spec.version: v1.0`, the Application name used is:

```yaml
plugin:
  name: learning-renderer-v1.0
```

If `name` is omitted and `plugin: {}` is used, Argo CD can select via discovery. Avoid multiple plugins matching the same app and relying on accidental ordering. The lab uses an explicit name while still keeping `discover` to check the marker.

Without discovery, a plugin will not auto-match, though it may still be invoked by name per supported mechanisms. When discovery is configured and the name is specified explicitly, the source must still satisfy the plugin's corresponding conditions. One Application uses one CMP per source; to combine multiple tools, design an explicit renderer pipeline instead of declaring competing plugins.

## 4. Init: repeatable preparation

`init` should validate inputs, prepare the workspace/cached dependencies at exact versions, and fail fast when conditions are invalid. It is not the place to download the latest version of a binary or update unlocked dependencies every time a user clicks Refresh.

Desired properties:

- Re-running does not accumulate data or alter results unintentionally.
- Writes only within the request's workspace or a dedicated temporary directory.
- Does not rely on leftover files from previous apps or render runs.
- Any preparation failure causes `generate` to fail rather than continuing with stale input.
- Never prints credentials or the full environment for debugging.

CMP sidecars do not share a single source checkout like the legacy plugin model. That does not mean every self-created cache or directory is isolated: if an author explicitly writes to `/tmp/output.yaml` or a shared HOME directory across requests, races or data cross-contamination can still occur.

In the lab, `init` only checks the marker/profile and sets the Kustomization copy's namespace to the allowed destination. It does not download dependencies and does not contact the cluster.

## 5. Generate: stdout is a data protocol

### 5.1. Return manifests only

Do not print "Generating..." banners, tool versions, or JSON status alongside manifest stdout. Use stderr for low-information diagnostics; stderr can still reach the UI or logs, so never treat it as a place for secrets.

Avoid assembling YAML by interpolating arbitrary data directly into shell heredocs. For complex data, use an appropriate serializer/tool and validate inputs. Explicit command/args flags reduce shell injection risk compared to building command strings dynamically from Application parameters.

### 5.2. Do not swallow errors into empty output

A command like `renderer | cat` can cause the shell to return only `cat`'s exit code, masking renderer failures. If a pipeline is needed, use a shell supporting `pipefail` and enable the right option; do not assume `/bin/sh` always has Bash features.

The lab avoids pipelines: it renders into a dedicated temp file, checks the exit status and non-emptiness, and only then writes stdout. This is a guard for a fixture that must never produce an empty inventory, not a parser replacing full manifest validation.

If a plugin returns empty output yet exits 0, Argo CD may interpret the desired inventory as empty; when prune is enabled, resources can be deleted per policy. Explicitly decide in the renderer contract whether empty output is valid or an error. Never append `|| true` just to "clear red status in the UI".

### 5.3. Repeated renders must be stable

Do not put current timestamps, random IDs, mutable network results, or live cluster state into desired manifests unless they are explicitly governed inputs. Identical source revision, inputs, and tool version must produce reproducible results; otherwise the application can stay perpetually `OutOfSync`.

Dependencies downloaded during `init` must be pinned, verified, and properly keyed if cached. The lab uses local files only for easy verification. When secret injection is involved, plaintext still enters the manifest/cache flow; do not grant decryption permissions just because the plugin can execute a binary.

## 6. Lab plugin: config and scripts in the image

### 6.1. Scope

| Component | Illustrative value |
| --- | --- |
| Argo CD lab namespace | `argocd-cmp-lab` |
| Kubernetes / Argo CD CLI context | `gitops-lab` / `cmp-lab-control` |
| Plugin name/version | `learning-renderer` / `v1.0` |
| Sidecar container | `learning-cmp` |
| Application/project | `cmp-render-lab` |
| Destination namespace | `cmp-render-workload` |
| Config Git | `https://git.example.com/lab/cmp-render-config.git` |

Use a dedicated lab Argo CD installed by the platform at a pinned release, with its own repo-server configuration source and independent recovery path. Do not modify the sidecar of a shared instance serving other apps to test renderer errors. The lesson creates only a harmless ConfigMap in a dedicated namespace and needs no Kubernetes permissions or cloud credentials for the plugin.

### 6.2. Complete plugin configuration

`plugin.yaml` is placed in the container at the fixed CMP path:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: learning-renderer
spec:
  version: v1.0
  discover:
    fileName: .cmp-lab
  init:
    command:
      - /usr/local/bin/learning-init
  generate:
    command:
      - /usr/local/bin/learning-generate
  preserveFileMode: false
  provideGitCreds: false
```

This file looks like a Kubernetes object, but it is a CMP configuration on the filesystem, not a CRD to `kubectl apply`. Create a ConfigMap containing the file or bake it into the image; do not create a `ConfigManagementPlugin` resource in the workload namespace.

### 6.3. Managed init script

`learning-init` inside the image:

```sh
#!/bin/sh
set -eu

if [ ! -f .cmp-lab ] || [ ! -f kustomization.yaml ]; then
    printf '%s\n' 'cmp-init: required source files are missing' >&2
    exit 1
fi
if [ -L kustomization.yaml ]; then
    printf '%s\n' 'cmp-init: the lab requires a regular kustomization file' >&2
    exit 1
fi

profile="${ARGOCD_ENV_RENDER_PROFILE:-lab}"
case "$profile" in
    lab) ;;
    *)
        printf '%s\n' 'cmp-init: unsupported render profile' >&2
        exit 1
        ;;
esac

if [ "${ARGOCD_APP_NAMESPACE:-}" != 'cmp-render-workload' ]; then
    printf '%s\n' 'cmp-init: unexpected destination namespace' >&2
    exit 1
fi

command -v kustomize >/dev/null 2>&1
kustomize edit set namespace "$ARGOCD_APP_NAMESPACE"
printf '%s\n' 'cmp-init: source checks completed' >&2
```

The script lives inside the platform image and does not execute scripts supplied by an application repo. The fixed namespace is a fixture-specific constraint; production requires a reviewed, general contract rather than hardcoding lab values and relaxing them ad hoc for other apps.

`ARGOCD_APP_NAMESPACE` in the build environment is the application's destination namespace, not the namespace containing the Application resource. `RENDER_PROFILE` passed by the Application is read as `ARGOCD_ENV_RENDER_PROFILE`. See [Build Environment](https://argo-cd.readthedocs.io/en/stable/user-guide/build-environment/) and CMP env rules.

The `edit` command modifies the workspace copy used for rendering and does not commit back to Git. Re-running `set namespace` with the same value does not append a new namespace every time. This illustrates why `init` must be understood as preparing effective inputs, not merely running read-only checks.

### 6.4. Generate script preserving exit codes

`learning-generate` inside the image:

```sh
#!/bin/sh
set -eu

manifest_file="$(mktemp "${TMPDIR:-/tmp}/learning-cmp.XXXXXX")"
trap 'rm -f "$manifest_file"' EXIT
trap 'exit 1' HUP INT TERM

kustomize build . > "$manifest_file"
if [ ! -s "$manifest_file" ]; then
    printf '%s\n' 'cmp-generate: empty output is not valid for this lab' >&2
    exit 1
fi

cat "$manifest_file"
```

If `kustomize` fails, `set -e` stops the script before `cat`, avoiding masking errors via a pipeline. The temporary file has a per-request name and is cleaned up on normal exit. Force kills or crashes can leave files in the temporary volume until cleaned up by Pod lifecycle; do not rely on `trap` as an absolute secret-erasure mechanism.

The non-empty guard applies because this lab must always emit one ConfigMap. If developing another renderer where empty output is valid, define clear prune controls and evidence rather than removing the guard to make a temporary failure pass.

### 6.5. Packaging a reproducible image

The runtime needs `/bin/sh`, the approved `kustomize` version, `mktemp`, `cat`, and `rm`. You can build from a minimal base prepared by the platform and a verified tool binary, for example:

```text
cmp-image/
├── Dockerfile
├── learning-init
├── learning-generate
└── vendor/
    └── kustomize
```

Illustrative Dockerfile (replace the base digest with a real one before building):

```dockerfile
FROM registry.example.com/platform/cmp-runtime-base@sha256:ACTUAL_BASE_DIGEST
USER 0
RUN mkdir -p /home/argocd/cmp-server/config /home/argocd/cmp-server/plugins \
    && chown -R 999:999 /home/argocd
COPY --chmod=0555 vendor/kustomize /usr/local/bin/kustomize
COPY --chmod=0555 learning-init /usr/local/bin/learning-init
COPY --chmod=0555 learning-generate /usr/local/bin/learning-generate
ENV HOME=/home/argocd
ENV TMPDIR=/tmp
USER 999:999
```

The base must actually provide suitable shell/core utilities and match the `kustomize`/CMP server binaries to be used. Save scripts with LF line endings and proper shebangs; CRLF can cause interpreter errors on Linux. Vendor binaries are artifacts whose source, checksum, and signature are verified by the build pipeline, not downloaded as `latest` at Pod startup.

Building, testing, and publishing the image belong to the platform pipeline; record the digest and tool version. This lesson does not require learners to push to a shared registry themselves. The plugin configuration will be mounted via a ConfigMap in the next section, so this Dockerfile does not include `plugin.yaml`.

## 7. Registering the sidecar and volumes with clear responsibilities

### 7.1. ConfigMap containing the plugin file

`platform/cmp-config.yaml` for the lab instance only:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: learning-cmp-config
  namespace: argocd-cmp-lab
data:
  plugin.yaml: |
    apiVersion: argoproj.io/v1alpha1
    kind: ConfigManagementPlugin
    metadata:
      name: learning-renderer
    spec:
      version: v1.0
      discover:
        fileName: .cmp-lab
      init:
        command:
          - /usr/local/bin/learning-init
      generate:
        command:
          - /usr/local/bin/learning-generate
      preserveFileMode: false
      provideGitCreds: false
```

The ConfigMap is a managed Kubernetes object; the `plugin.yaml` contents are configuration for the CMP process. Do not confuse the two levels and try to apply `plugin.yaml` directly as a CRD.

### 7.2. Patching the lab repo-server Deployment

The strategic merge patch fragment below must be merged into the lab repo-server configuration source according to your release. It adds a sidecar without replacing the main container:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: argocd-repo-server
  namespace: argocd-cmp-lab
spec:
  template:
    spec:
      securityContext:
        fsGroup: 999
      containers:
        - name: learning-cmp
          image: registry.example.com/platform/learning-cmp@sha256:ACTUAL_CMP_IMAGE_DIGEST
          command:
            - /var/run/argocd/argocd-cmp-server
          env:
            - name: ARGOCD_EXEC_TIMEOUT
              value: 30s
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            runAsGroup: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: var-files
              mountPath: /var/run/argocd
              readOnly: true
            - name: plugins
              mountPath: /home/argocd/cmp-server/plugins
            - name: learning-cmp-config
              mountPath: /home/argocd/cmp-server/config/plugin.yaml
              subPath: plugin.yaml
              readOnly: true
            - name: learning-cmp-tmp
              mountPath: /tmp
      volumes:
        - name: learning-cmp-config
          configMap:
            name: learning-cmp-config
        - name: learning-cmp-tmp
          emptyDir:
            sizeLimit: 256Mi
```

Replace the image with the built and verified digest; do not apply placeholders. Resource requests/limits are starting points for a small fixture, not sufficient sizing for every repository.

The patch assumes the base already has `var-files`, `plugins`, and an `initContainer` providing the CMP binary matching the Argo CD release. Inspect the pinned base or live Deployment before applying. If volume names or binary provisioning differ, adjust them in the platform source; do not supply an arbitrary standalone CMP binary version to pair with repo-server.

`fsGroup` in the Pod template affects volume permissions across the entire Pod; in the lab, components must be compatible with this UID/GID. Do not overwrite an existing `securityContext` on a shared instance. When encountering permission denied errors, inspect specific ownership and mounts rather than running as root or `chmod 777` across the filesystem.

### 7.3. Why are these volumes needed?

| Volume/path | Role | What not to do |
| --- | --- | --- |
| `var-files` at `/var/run/argocd` | `argocd-cmp-server` binary prepared by the base | Download a mutable binary over the network at startup |
| `plugins` at `/home/argocd/cmp-server/plugins` | Socket for repo-server to communicate with CMP | Expose an internal socket via a public Service/NodePort |
| `plugin.yaml` ConfigMap | Contract for name/version/discovery/init/generate | Let regular apps arbitrarily modify plugin commands |
| `learning-cmp-tmp` at `/tmp` | Sidecar workspace/temp files | Share the same `/tmp` volume with the repo-server container |

Separating `/tmp` per CMP guidance reduces the risk of unintended path access. It does not turn a co-located Pod sidecar into a sandbox against all malicious behavior; the network namespace, shared volumes, and Pod administrative privileges remain a shared trust domain.

The lab does not mount kubeconfig, ServiceAccount tokens, Git credentials, or decryption keys into the sidecar. If a future pipeline requires secrets, re-evaluate permissions, logs/caches, egress, and isolation rather than adding Secret mounts out of habit.

### 7.4. Applying the configuration via the owning source

Review the rendered platform overlay: the `repo-server` container, `initContainer`/base volumes, and the new sidecar with the right name/image/UID/paths should all be present, with no unintended workloads created. The lab instance administrator applies changes through the source owning the Deployment/ConfigMap.

For a manually seeded lab owned by one administrator, the patch above can be saved as `platform/learning-cmp-sidecar.patch.yaml` and applied with:

```powershell
kubectl --context gitops-lab -n argocd-cmp-lab apply --dry-run=server -f platform/cmp-config.yaml
kubectl --context gitops-lab -n argocd-cmp-lab apply -f platform/cmp-config.yaml
kubectl --context gitops-lab -n argocd-cmp-lab patch deployment argocd-repo-server --type strategic --patch-file platform/learning-cmp-sidecar.patch.yaml
kubectl --context gitops-lab -n argocd-cmp-lab rollout status deployment/argocd-repo-server --timeout=180s
```

Only use this seed method if no other controller reconciles the configuration back. Strategic merge by container/volume name differs from replacing an entire array with an inappropriate JSON patch; inspect diffs before acting and read back the result.

Editing `plugin.yaml` inside a ConfigMap requires restarting the repo-server Pod so CMP reads the new configuration as documented; a `subPath` mount does not hot-reload config. If `plugin.yaml` is baked into the image, build a new image/digest and roll out intentionally. Do not use `latest` and guess which replica picked up the new script.

## 8. Source fixture and Application

### 8.1. Lab repository

```text
cmp-render-config/
└── apps/cmp-demo/
    ├── .cmp-lab
    ├── kustomization.yaml
    └── configmap.yaml
```

`.cmp-lab` is a regular marker file whose contents can be:

```text
learning-renderer-v1
```

`apps/cmp-demo/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`apps/cmp-demo/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cmp-render-result
  labels:
    learning.example.com/renderer: cmp-lab
data:
  message: hello-from-cmp
  revisionMarker: fixture-v1
```

The fixture contains no Secrets, network dependencies, plugin scripts, or cluster permissions. `init` adds the effective namespace to Kustomization in the render workspace; Git retains the reviewed source above.

### 8.2. Project allowing only ConfigMap in a dedicated namespace

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: cmp-render-lab
  namespace: argocd-cmp-lab
spec:
  sourceRepos:
    - https://git.example.com/lab/cmp-render-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: cmp-render-workload
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

This governs deployment permissions for the app's output. It does not grant or sandbox OS-level permissions of the plugin inside repo-server; permissions to alter sidecars/configs/images still belong to the platform.

`control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: cmp-render-lab
  namespace: argocd-cmp-lab
spec:
  project: cmp-render-lab
  source:
    repoURL: https://git.example.com/lab/cmp-render-config.git
    targetRevision: main
    path: apps/cmp-demo
    plugin:
      name: learning-renderer-v1.0
      env:
        - name: RENDER_PROFILE
          value: lab
  destination:
    server: https://kubernetes.default.svc
    namespace: cmp-render-workload
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Replace the Git URL in both files and ensure the lab Argo CD can read it via platform credentials/trust. Do not declare `source.helm` or `source.kustomize` alongside `source.plugin` expecting two renderers to chain automatically.

`main` is chosen to observe new commits in the lab; record the resolved revision when verifying. In SHA-pinned systems, update the pin via the corresponding owning source. Here the control namespace is `argocd-cmp-lab`, while `ARGOCD_APP_NAMESPACE` expects `cmp-render-workload` from `destination`.

### 8.3. Seed the namespace and app

Verify the name/namespace does not already belong to another app. If objects already exist, check ownership rather than deleting them to retry:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace cmp-render-workload
```

Review, commit, and push the source fixture, verify the sidecar is ready, then seed the Project/Application through the owning source:

```powershell
kubectl --context gitops-lab -n argocd-cmp-lab apply -f control/project.yaml
kubectl --context gitops-lab -n argocd-cmp-lab apply -f control/application.yaml
argocd app get cmp-render-lab --refresh --argocd-context cmp-lab-control
argocd app manifests cmp-render-lab --argocd-context cmp-lab-control
argocd app diff cmp-render-lab --argocd-context cmp-lab-control
```

Expect the plugin name/version to match, output to contain only ConfigMap `cmp-render-result` in `cmp-render-workload`, marker `fixture-v1`, and expected data. Because there are no Secrets, the fixture manifest can be inspected freely; for plugins handling real secrets, access to views/output must be restricted.

Manual sync without automated prune helps observe each lab step. That does not make empty plugin output safe in every environment; authors must still maintain proper exit codes and guards.

## 9. Verifying registration, rendering, and sync separately

### 9.1. A running sidecar does not mean the plugin matched

```powershell
kubectl --context gitops-lab -n argocd-cmp-lab get pods -l app.kubernetes.io/name=argocd-repo-server
kubectl --context gitops-lab -n argocd-cmp-lab logs deployment/argocd-repo-server -c learning-cmp --since=5m
```

Verify in logs that the container, socket, and config loaded properly for your installation. With multiple replicas, check all relevant Pods rather than just one replica that happened to get the new config. Do not dump the entire environment or repository into logs to hunt down a typo in the plugin name.

Layers to verify in order:

1. Pod/container runs the image and CMP binary at the right path.
2. `plugin.yaml` exists at the fixed path and parses cleanly.
3. Repo-server connects to the socket, and the plugin name/version is recognized.
4. Discovery for the source fixture matches the marker.
5. `init` passes and `generate` returns the expected manifests.
6. Argo CD compares and syncs the output to the allowed namespace/kind.

### 9.2. Sync when the diff is correct

```powershell
argocd app sync cmp-render-lab --argocd-context cmp-lab-control
argocd app wait cmp-render-lab --sync --health --timeout 180 --argocd-context cmp-lab-control
kubectl --context gitops-lab -n cmp-render-workload get configmap cmp-render-result -o jsonpath='{.data.message}'
kubectl --context gitops-lab -n cmp-render-workload get configmap cmp-render-result -o jsonpath='{.data.revisionMarker}'
```

Read only non-sensitive fixture fields. Record the source revision, sidecar image digest, and plugin config/version used. A `Healthy` ConfigMap app does not prove a production renderer can handle every other input.

### 9.3. Init/generate can re-run without a new sync

Create a fixture commit that only changes `revisionMarker` to `fixture-v2`, merge per lab workflow, and refresh. Compare the resolved revision and new output before manually syncing; `init` must be called again for the generate run whenever Argo CD needs to render manifests.

Caching exists between observations, so do not equate the number of Refresh clicks with the exact number of times the script ran. To verify a fresh render, use a new commit/input and timestamped logs; when you truly need to bypass cache in the lab, use a hard refresh on that specific app:

```powershell
argocd app get cmp-render-lab --hard-refresh --argocd-context cmp-lab-control
```

Hard refresh does not reinstall the plugin, alter ConfigMaps, or restart the sidecar. Conversely, restarting a Pod does not guarantee stale manifest cache errors disappear. Choose the action corresponding to the layer being changed rather than invoking both reflexively on every app.

## 10. Testing failures per phase

Perform the following tests only on the lab source/Application with a baseline to return to. Make isolated changes, record the revision/input, and verify the exact failure type; do not test by modifying a shared plugin or production resources.

| Test | Expected rejection phase | Evidence to observe |
| --- | --- | --- |
| Remove `.cmp-lab` marker | Discovery | Named plugin does not match source under configured rules |
| Set `RENDER_PROFILE` to a value other than `lab` | `init` | Unsupported profile message and manifest generation fails |
| Destination outside script contract | `init` or Project layer | Rejecting layer is clearly distinguished instead of passing `init` |
| Break YAML syntax in `configmap.yaml` | `generate`/Kustomize | Non-zero exit, does not return a cached success file from earlier |
| Kustomization with no remaining resources | `generate` guard | Empty output is treated as an error for the fixture |
| Inject stdout banner into `generate` in a test-only image | Manifest parser | Demonstrates why stdout must contain objects only |
| Intentionally sleep long in a test-only plugin version | Timeout | Request fails within limits with no cluster side effects |

You do not have to run every fault test on the live sidecar in the same session. Code edits like adding a banner or sleep should run in a test sandbox or separate test plugin version/container, not by modifying `v1.0` used by other apps as a demo.

For the invalid profile test, update the lab Application via its owning source to:

```yaml
plugin:
  name: learning-renderer-v1.0
  env:
    - name: RENDER_PROFILE
      value: invalid-profile
```

Refresh the specific app/revision and observe the `init` error. The previously deployed live ConfigMap should not be altered or deleted by the plugin because the script makes no cluster API calls; a render failure is also not a successful empty manifest result. Restore `lab` profile via the owning source and confirm fresh renders succeed again.

When testing empty output, modify only the fixture source under control. The `learning-generate` guard must return an error; do not enable prune just to "see if it actually deletes". The goal is to prove clear failure before sync, without causing a resource-loss incident.

In the image's CI, test the scripts using the packaged image and a writable workspace copy suitable for UID 999. Run `init` then `generate` with env matching the contract and verify the output parses, the inventory is exactly one ConfigMap, namespace/message are right, failures exit non-zero, and stdout contains no logs. Do not test directly on a checkout containing others' changes because `init` modifies Kustomization in the workspace.

Local tests lack the CMP socket, discovery, cache, and Argo CD request flow, so a canary on the lab instance is still needed to test integration. Conversely, a passing lab app does not replace script input/error testing before releasing the image.

## 11. Environment and parameters are untrusted inputs by default

### 11.1. Three distinct env groups

| Group | Examples | Source/control |
| --- | --- | --- |
| Sidecar env | `TMPDIR`, `PATH`, `ARGOCD_EXEC_TIMEOUT` | Deployment/image administrator |
| Build env | `ARGOCD_APP_REVISION`, `ARGOCD_APP_NAMESPACE` | Request/build metadata provided by Argo CD |
| Application env | `RENDER_PROFILE` becomes `ARGOCD_ENV_RENDER_PROFILE` | Anyone permitted to edit Application/source |

The `ARGOCD_ENV_` prefix prevents directly overwriting system env variables, but it does not automatically make values safe when scripts consume them. If code takes a value and passes it to `eval`, a command string, or an unchecked path, the prefix will not stop injection or path traversal.

The lab uses a profile allowlist, checks a fixed namespace, and passes quoted arguments. Never run `sh -c "$ARGOCD_ENV_COMMAND"`, concatenate inputs into commands that fetch/run code, or construct file paths outside the workspace. For general renderers, parse explicit data types, validate paths/enums/ranges, and pass `argv` rather than constructed command strings.

Do not use Application `env` to hold passwords or tokens, as the spec and observability tools may expose them to a broader audience than intended. Credentials must be provisioned through platform mechanisms with minimum scope and never printed via stdout, stderr, or debug logs.

### 11.2. Parameter announcements do not supply runtime defaults

If you add UI parameters—for example, a profile string—authors must define the same default in code. Defaults displayed by announcements are not automatically sent at runtime if the user did not explicitly set the parameter.

Parameters set on an Application can be passed as JSON in `ARGOCD_APP_PARAMETERS` and corresponding `PARAM_` variables. Use a real JSON parser rather than splitting JSON with `grep`/`cut` and interpolating into a shell. Check collisions and data types per tool conventions and use supported keys only.

The lab uses only the `RENDER_PROFILE` env to keep a single clear input path. If adding a profile parameter later, define a concrete precedence order among env, parameter, and default; do not let two channels govern the same setting and rely on accidental ordering.

## 12. Timeouts, concurrency, and source size

### 12.1. Timeouts span multiple layers

A single render may be bounded by deadlines from the server/controller to repo-server and the command timeout of the CMP sidecar. Raising one timeout does not automatically extend the remaining layers. Current documentation includes `ARGOCD_EXEC_TIMEOUT` for commands and `ARGOCD_EXEC_FATAL_TIMEOUT` for forced termination after a graceful exit window.

The lab sets exec timeout to `30s` to bound a small ConfigMap render; it is not a blanket recommendation for all plugins. Internal dependency/network calls also need bounded deadlines/retries rather than looping indefinitely until the user sync times out.

When a timeout occurs, inspect which phase was slow, the revision/inputs, resources, and network dependencies. Do not raise every deadline to hours to mask deadlocks or mutable dependency downloads. Cancelled tasks should terminate child processes and clean up temporary state where possible; do not leave a downloader consuming unbounded resources after a failed request.

### 12.2. Multiple apps and concurrent requests

A single sidecar can serve multiple requests and apps. Never write output to a global fixed filename or cache keyed solely by app name while ignoring repo, revision, and inputs. Do not treat the legacy plugin `lockRepo` as protection for custom caches inside a modern sidecar.

If caching dependencies, keys must accurately reflect relevant versions, checksums, platforms, and toolchains, use atomic writes, enforce size limits, and exclude unintended credentials. Caching must never cause a failed request to return another app's previously successful manifests.

`init`/`generate` in this lesson use only the copied workspace and `mktemp` files without cross-app caching. This keeps reasoning simple, rather than claiming the sidecar automatically isolates arbitrary directories created by authors.

### 12.3. Files transmitted to the plugin

Repo-server may exclude certain files from the tar stream or send only subsets of source based on `manifest-generate-paths` configuration in supported versions. Such optimizations can cause markers, values files, or files outside the source path to be absent.

When files are missing, check exclusion/path configuration against your installation before disabling all restrictions. Recent releases changed `**` glob behavior; do not copy patterns from another release without verifying. Exclude `.git` when the plugin does not need it and avoid designing `generate` to depend on a directory outside the contracted file set.

The lab marker and all resources live together in `apps/cmp-demo`. If exclusions accidentally omit `.cmp-lab` or `configmap.yaml`, adjust the scope appropriately in platform configuration; do not widen discovery to match every repo just to compensate for missing files.

## 13. Trust boundaries and least privilege

CMP is installed by the platform, and its code runs on Git sources that others may modify. Evaluate both sides: which extensions/scripts the tool may execute from a repo, which files/URLs it can access, and which credentials are mounted to it.

The lab's choices are deliberate:

- Scripts are baked into the image rather than invoking arbitrary scripts from the repo.
- `preserveFileMode` is `false`; do not assume a file lacking an executable bit cannot be run by a shell if code explicitly invokes it.
- `provideGitCreds` is `false`; the fixture needs no additional source clones.
- No kubeconfig, cloud tokens, decryption keys, or apply APIs exist in the plugin.
- Non-root execution, read-only root filesystem outside needed mounts, resource limits, and `/tmp` separated from repo-server.
- Repository/app/project serve only the lab namespace/kind, and sidecar/config changes remain under platform administration.

Enabling `provideGitCreds` gives the plugin ability to use credentials provided by repo-server through that mechanism; you must vet the source and protect usage. This is not an "all repositories allowed" flag. Remote dependencies, egress, and trust still require separate policies.

If secret decryption is added inside `generate`, Argo CD receives manifests containing values to apply and cache. Evaluate plaintext exposure in stdout, repo-server/cache, UI, logs, artifacts, and backups by design rather than claiming there are no secrets simply because Git stores ciphertext. Never use this lab plugin as an excuse to place production private keys into a shared sidecar.

Networking across containers in the same Pod is shared. A standard NetworkPolicy selecting the repo-server Pod does not separate egress per CMP container using standard selectors. If teams have different trust levels or a plugin needs strong credentials, consider separate instances/renderers and corresponding isolation rather than merely adding another named sidecar.

See [Argo CD security considerations](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/) regarding repository sources and rendering tools. An AppProject restricting kinds does not sandbox code executing inside a plugin prior to the apply step.

## 14. Updates, versioning, and plugin rollback

Treat a plugin release as the combination of image digest, tool version, `plugin.yaml`, scripts, and sidecar configuration. `spec.version` is part of the identity Applications use to select a renderer; it does not build, publish, or guarantee compatibility by itself.

When changing behavior, you can introduce `learning-renderer-v1.1` and point a canary app to it. If running two versions side by side is needed, register sidecars/configs with non-conflicting names, versions, and sockets per supported mechanisms while ensuring discovery does not cross-match. Never change output for all apps by replacing scripts under the same mutable tag without a plan.

A sensible release flow:

1. Build/test the image and config against valid and invalid fixtures, recording digests and tool versions.
2. Render the platform patch and verify permissions, volumes, and resources.
3. Roll out to a lab/canary instance, verify registration, discovery, `init`/`generate`, diff, and sync on a small app.
4. Confirm identical sources/inputs produce expected output, then migrate apps within the chosen scope.
5. Retain the old image/config and a plan to revert plugin selection if necessary.

Rollback must restore a compatible combination of image, config, and selection. Running `rollout undo` on the Deployment alone may not revert a modified ConfigMap; reverting Git alone may not reload a running process holding old config. Governance sources must record approved states and roll out/refresh the right layers.

If a new plugin renders incorrectly, prevent sync/prune within the relevant scope using permissions and app ownership, determine how far desired output was applied, and remediate. Never return empty output as success as a rollback path, and never call cluster APIs from the plugin to undo side effects itself.

## 15. Troubleshooting by lifecycle

| Symptom | Layer to inspect | Remediation |
| --- | --- | --- |
| `No matches for kind ConfigManagementPlugin` | How config is installed | Place `plugin.yaml` in sidecar/ConfigMap; do not apply as a CRD |
| Container fails to start | Image, interpreter/CRLF, CMP binary, and mounts | Use architecture-matched image/tool and right entrypoint; do not switch to root arbitrarily |
| Permission denied creating socket/tmp | UID/GID, `fsGroup`, volume permissions | Fix lab mounts/ownership properly; do not `chmod 777` |
| Plugin not recognized | Name/version, socket, and config path | Match `learning-renderer-v1.0` against the config loaded by the process |
| Only this app fails to match | Marker/source path/exclusions/discovery | Verify actual file set; do not open globs across the entire repo |
| `find.command` exits 0 but does not match | Discovery stdout | Needs non-empty match output, not merely a successful test |
| `init` fails on profile/namespace | Env prefix and build env | Read `ARGOCD_ENV_RENDER_PROFILE`; distinguish destination namespace from Application namespace |
| `generate` reports YAML parser error | Stdout/logs or renderer output | Keep stdout to manifests only; send non-sensitive diagnostics to stderr |
| `generate` succeeds when renderer failed | Masked pipeline/exit code | Preserve exit status properly; avoid `|| true` or unchecked pipelines |
| ConfigMap edited but old behavior persists | Config loaded at startup and mount/cache | Roll out the right Pod; verify with a fresh render, not just source files |
| Pod restarted yet stale render error remains | Manifest cache | Hard refresh the lab app when needed; restarts do not replace cache invalidation |
| Local passes, Argo CD fails | Different env, source files, UID, timeout/tool version | Reproduce the scoped runtime contract; do not dump all credentials |
| App stays `OutOfSync` | Random/time/mutable dependencies or changed renderer | Pin inputs and verify reproducibility |
| Slow renders / mixed output | Shared tmp/cache or insufficient resources | Isolate per-request data, bound caches, and size resource limits |

When debugging, record the app, revision, plugin, image digest, phase, and a concise error message. If a workspace copy is needed, do it only on fixtures or authorized data, bound its lifecycle/ACL, and clean up per runbook. Never copy entire checkouts or credential-bearing environments into a shared debug directory.

## 16. Completion criteria and lab cleanup

You have met the objective when you can explain the conditions under which a plugin is selected, when `init` runs, what `generate` returns, and how errors reach Argo CD. You must distinguish a `ConfigManagementPlugin` config from a CRD, the sidecar `init` process from an `initContainer`, and rendering from sync/hooks.

For the lab, gather evidence that the sidecar/config is recognized at the right version, the marker matches, the valid profile renders one ConfigMap in the target namespace, sync and readback confirm the fixture data, and errors at each phase are not masked as success. Explicitly distinguish tests run only in a sandbox from observations made through Argo CD.

During cleanup, confirm no other apps use this plugin, sidecar, or config. Clean up the Application and workload ConfigMap according to ownership, finalizers, and cascade rules before removing the plugin selection and dedicated sidecar/config through the platform source. Do not remove shared volumes or `initContainer` components still needed by other renderers.

If keeping the lab plugin for further study, preserve the baseline image digest, config, and ownership info. Never delete `repo-server`/CRDs or restart an entire shared control plane just to finish a lesson. Lab-specific credentials or registry artifacts should be revoked/cleaned per platform retention policy without affecting other releases.
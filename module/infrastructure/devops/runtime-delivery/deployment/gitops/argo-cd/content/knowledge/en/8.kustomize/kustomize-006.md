# Pinning Kustomize Versions and Controlling Build Options

Kustomize build outputs depend on both source code and the execution tool. An unchanged overlay in Git can still produce different manifests after an Argo CD upgrade, a Kustomize binary change, or updates to shared build flags. Therefore, pinning the Git revision alone is not enough to fully describe the environment generating desired state.

This lesson belongs to the **Kustomize** chapter of the `DEVOPS_ARGO_CD` module, focusing on selecting a Kustomize version for an `Application`, provisioning the corresponding binary in Argo CD, and managing build options by blast radius. The goal is reproducible manifests, evidence-backed upgrades, and diagnosing tool errors accurately rather than tweaking overlays by guesswork.

## 1. Version Types That Must Not Be Confused

| Value | Example | What It Determines |
|---|---|---|
| Argo CD version | Installed Argo CD image version | Behavior of the GitOps system and default bundled tools |
| Kustomize version | `v5.7.0` | Binary used to build the overlay |
| Git revision | Commit or tag of the application repository | Manifests, bases, overlays, and patches being read |
| Kustomization `apiVersion` | `kustomize.config.k8s.io/v1beta1` | Schema declaration of the Kustomization document, not the binary version |
| Kustomize embedded in `kubectl` | Depends on `kubectl` version | Tool used when running `kubectl kustomize` locally |

Kustomize version numbers in this lesson only illustrate side-by-side deployment mechanics; substitute versions evaluated by your platform team for your environment.

Argo CD bundles rendering tools inside its image, and `repo-server` is responsible for generating manifests. The Kustomize installed on your laptop does not determine the Kustomize version inside `repo-server`. [Argo CD Custom Tooling](https://argo-cd.readthedocs.io/en/stable/operator-manual/custom_tools/).

The complete set of inputs to record can be expressed as:

```text
Desired Manifests = build(
  Git revision,
  overlay and dependencies,
  Application overrides,
  Kustomize binary,
  build options,
  relevant environment and auxiliary tools
)
```

If any element in this set changes, re-verify the output rather than looking only at the overlay's commit history.

## 2. Choosing the Default Version vs. a Separately Registered Version

If an `Application` does not specify a version, the system uses the default tool per Argo CD configuration and image. This is simple, though applications become coupled to the platform upgrade lifecycle.

Argo CD supports registering multiple Kustomize versions and letting applications select one. The workflow has three distinct steps:

1. **Provide the binary:** the executable file must exist in the `repo-server` environment.
2. **Register:** map the version name to the binary path in `argocd-cm`.
3. **Select:** `Application.spec.source.kustomize.version` references that exact version name.

Merely adding `version` to an Application does not make Argo CD automatically download or install the binary. [Custom Kustomize versions](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

```mermaid
flowchart LR
    A[Application selects version] --> B[argocd-cm registers name and path]
    B --> C[Binary exists in repo-server]
    C --> D[Build with corresponding options]
    D --> E[Desired manifests]
    E --> F[Compare and sync with cluster]
```

If an application requests an unregistered version, fix the tool configuration. Do not expect Argo CD to silently fall back to a similar version. Argo CD source code raises an error for an unregistered version when no matching mapping is found. [Binary selection logic in Argo CD](https://github.com/argoproj/argo-cd/blob/stable/util/settings/settings.go).

## 3. Provisioning Binaries in `repo-server`

There are two common deployment models:

| Provisioning Approach | Benefits | What to Manage |
|---|---|---|
| Custom `repo-server` image | Toolchain packaged with the image; easy to reproduce by artifact | Image build pipeline, base Argo CD release, and publishing new images |
| Init container and shared volume | Injects binaries into custom paths without replacing the whole image | Source artifacts, mounts, executable permissions, and Pod startup readiness |

These are models documented by Argo CD for adding tools. Choose the model fitting your organization's installation and platform management practices. [Adding Tools Via Volume Mounts and BYOI](https://argo-cd.readthedocs.io/en/stable/operator-manual/custom_tools/).

Example target paths after deployment:

```text
/custom-tools/kustomize_5_6_0
/custom-tools/kustomize_5_7_0
```

These paths live **inside the `repo-server` container**, not on your laptop or Kubernetes nodes. Before registering, verify:

- The binary matches the container's OS and architecture.
- The file has execute permissions for the user running `repo-server`.
- The actual version matches the approved artifact.
- Binary contents can be verified via checksum or organizational artifact verification.
- Every `repo-server` replica has the same paths and identical tool contents.

Do not overwrite `kustomize_5_6_0` with a newer binary while keeping the same filename. Doing so makes Applications appear pinned to the old version while the actual tool has changed.

With an init container, use fixed artifacts and stably accessible storage sources. Downloading `latest` on each Pod startup means platform restarts can alter the toolchain with no change to Applications.

## 4. Registering Versions via `argocd-cm`

The relevant configuration looks like:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-cm
    app.kubernetes.io/part-of: argocd
data:
  kustomize.path.v5.6.0: /custom-tools/kustomize_5_6_0
  kustomize.path.v5.7.0: /custom-tools/kustomize_5_7_0
```

This snippet illustrates the keys to manage, not the entire `argocd-cm` of a running system. Integrate these keys into your existing platform configuration source to preserve other settings and avoid being overwritten by an installation controller.

The version string in the registration key and the Application must match. Keep naming conventions consistent, such as uniformly using a `v` prefix.

`kustomize.path.<version>` is the current configuration form for paths. Some older docs or configs show `kustomize.version.<version>`; check documentation for your running version and avoid creating two duplicate registrations for the same version. [argocd-cm configuration example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/).

### Verify the Real File, Not Just the ConfigMap

In a lab environment with appropriate read and `exec` permissions:

```bash
kubectl get configmap argocd-cm -n argocd -o yaml
kubectl get pods -n argocd -l app.kubernetes.io/name=argocd-repo-server
kubectl exec -n argocd POD_NAME -c argocd-repo-server -- /custom-tools/kustomize_5_7_0 version
```

Replace `POD_NAME` with an actual Pod and check each relevant replica. These commands separate three pieces of evidence: the registration exists, the Pod is running, and the binary at that path actually executes.

If you run only `kustomize version` without using the registered path, you may be checking the default binary on `PATH` rather than the version the Application will select.

## 5. Pinning the Version in an Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: refs/tags/payments-config-2026.11.0
    path: apps/payments/overlays/staging
    kustomize:
      version: v5.7.0
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

URL, application, and Git tag are illustrative data. Assume the tag exists, the overlay directory holds a valid `kustomization.yaml`, and the version has been provisioned and registered per previous sections.

The two references in the example serve distinct purposes:

- `targetRevision` selects the application configuration content in Git.
- `kustomize.version` selects the tool that builds that content.

To test changing the tool while keeping application inputs constant for comparison, change only `kustomize.version` in a test instance. To change application configuration, change the Git revision through the review workflow. Separating these two variables makes the cause of differences easier to isolate.

The CLI can also set the version on a lab application:

```bash
argocd app set payments-staging --kustomize-version v5.7.0
```

For Applications managed by Git or ApplicationSet, update the owning manifest or template so the change persists. CLI commands do not replace review history in Git. [Selecting a version for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

## 6. Build Options Are a Separate Configuration Layer

Argo CD provides two key groups in `argocd-cm`:

```yaml
data:
  kustomize.buildOptions: --load-restrictor LoadRestrictionsRootOnly
  kustomize.buildOptions.v5.7.0: --load-restrictor LoadRestrictionsRootOnly
```

`kustomize.buildOptions` configures builds for the default tool; `kustomize.buildOptions.<version>` declares options for a registered version. These are platform-level settings, not arbitrary fields placed in `kustomization.yaml` or `Application.spec.source.kustomize.buildOptions`. [Kustomize build Options/Parameters](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#kustomize-build-optionsparameters).

When standardizing, manage the full flag string required for each version. Do not assume a version-specific string is appended to the default string. Verify the behavior of your exact Argo CD version and inspect actual build command evidence.

For example, if an application needs Helm inflation, do not just add `--enable-helm` and assume other file-loading restriction flags still apply. Specify the full desired options set and verify the output.

### Flag Strings Are Not Shell Scripts

Build options are passed by Argo CD as arguments to the tool; do not treat them like a shell command string with pipes, directory changes, or redirects. Choose exact flags supported by the binary and avoid values dependent on how a laptop shell parses quotes. [Source code invoking Kustomize build](https://github.com/argoproj/argo-cd/blob/stable/util/kustomize/kustomize.go).

Not every valid CLI flag suits `repo-server`. For instance, a flag writing output to a file could disrupt the manifest stream Argo CD needs to read. Platform configuration must serve accurate manifest generation for Argo CD, not merely exit zero during manual tests.

## 7. Understanding `load-restrictor` Correctly

Two values are commonly referenced:

| Value | Meaning to Understand |
|---|---|
| `LoadRestrictionsRootOnly` | Restricts file loading to the root of the Kustomization |
| `LoadRestrictionsNone` | Allows a Kustomization to load files outside that root within environment limits |

Relaxing the load restrictor affects reusability and file-reading boundaries during builds. It does not grant Kubernetes permissions to the application and does not replace Argo CD's own path controls. [Kustomize load restrictor](https://github.com/kubernetes-sigs/kustomize/blob/master/kustomize/commands/build/flagloadrestrictor.go).

Notably, the root of a Kustomization is not identical to the root of the entire Git repository. A file inside Git can still sit outside the root of the Kustomization referencing it.

Example:

```text
apps/payments/
├── shared/
│   └── app.properties
└── overlays/
    └── staging/
        └── kustomization.yaml
```

Overlay directly using a file outside its directory:

```yaml
configMapGenerator:
  - name: payments-config
    files:
      - ../../shared/app.properties
```

If rejected due to file-loading restrictions, first check whether the source can be reorganized. One way is creating `apps/payments/shared/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
configMapGenerator:
  - name: payments-config
    files:
      - app.properties
```

Then have the overlay reference the shared Kustomization:

```yaml
resources:
  - ../../shared
```

This keeps file reading alongside the file itself. Referencing a base/Kustomization via `resources` is a different mechanism from a generator arbitrarily reading files outside its root. Do not conclude that using `../../base` in a standard base/overlay structure always requires `LoadRestrictionsNone`.

If you still must relax the restriction, document the reason, affected applications, and verification steps. Do not change system-wide shared flags just to work around an unanalyzed path.

## 8. Enabling Helm or Plugins Must Be Paired with Toolchain Control

### Helm Inflation

Kustomize can render Helm charts when the corresponding capability is enabled. Illustrative per-version configuration:

```yaml
data:
  kustomize.path.v5.7.0: /custom-tools/kustomize_5_7_0
  kustomize.buildOptions.v5.7.0: --load-restrictor LoadRestrictionsRootOnly --enable-helm
```

Beyond Kustomize, ensure the Helm binary and dependencies used by builds are present, compatible in version, and able to reach chart sources. Pinning Kustomize does not pin Helm, charts, or network-fetched data. Argo CD also documents enabling `--enable-helm` via build options or using a config management plugin. [Kustomizing Helm charts](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#kustomizing-helm-charts).

This illustrates the mechanism, not a requirement to enable Helm for every Kustomize application. Per-version settings still affect every application selecting that version; "per-version" does not mean "single Application only."

### Plugins and Auxiliary Executables

Flags for plugins or external executables can extend build behavior. Before enabling them, identify what code runs, who can change that code, where auxiliary tools live, and what resources `repo-server` allocates to the process.

Permission to sync a Deployment and permission to alter the rendering environment are separate scopes. Keep the platform team managing toolchains and shared flags through a dedicated process, while application teams consume the published set of capabilities.

## 9. Upgrade Workflow Without Changing Multiple Variables at Once

A recommended workflow when moving from an active version to a new one:

1. Record the Git revision, overlay, overrides, old version, options, and dependencies.
2. Provision the new binary side by side, keeping the old binary and registration for rollback.
3. Register the new version and required options without migrating Applications in bulk.
4. Run the same input set through both tools to compare outputs.
5. Use a lab application or narrow rollout batch to verify through Argo CD.
6. Review semantic changes, then migrate applications in batches.
7. Clean up the old version only after verifying zero remaining users and passing the agreed rollback window.

### Compare Outputs of Two Binaries

Assuming you have prepared both tools in CI or a verification environment:

```bash
./tools/kustomize_5_6_0 build apps/payments/overlays/staging --load-restrictor LoadRestrictionsRootOnly > render-old.yaml
./tools/kustomize_5_7_0 build apps/payments/overlays/staging --load-restrictor LoadRestrictionsRootOnly > render-new.yaml
git diff --no-index -- render-old.yaml render-new.yaml
```

These commands are illustrative and require real tool binaries and overlays. Use the same checkout of a single commit and identical remaining inputs. When switching only the binary to measure version impact, do not simultaneously update application images or remote bases.

Differences in YAML presentation order must be separated from semantic differences. Changes to inspect closely include:

- Resource identities: group, kind, namespace, name.
- Selectors and Pod template labels.
- Images, replicas, env, and ConfigMap/Secret references.
- Hash-suffixed generator resource names and related name references.
- Number of generated resources, missing resources, or newly added ones.
- Patch and transformer outputs, plus deprecation warnings for legacy fields.

A successful build still does not guarantee a Deployment has valid selectors, the image exists, or the API server accepts every resource.

### Finalize Options for the New Version

If both version and options must change, split comparisons into two steps where possible: first measure version impact using equivalent options, then measure option impact. When a flag is no longer supported, document the compatibility change and rationale for the replacement.

## 10. Verification via Argo CD and Configuration Lifecycle

After updating platform config sources and the lab Application:

```bash
argocd app get payments-staging --hard-refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Hard refresh forces re-fetching sources and regenerating manifests, avoiding evaluating stale cached output. When diagnosing errors, inspect both Application conditions and manifest generation details in the appropriate `repo-server` logs.

Editing `argocd-cm` does not mean every process has reloaded the new config or Pods already hold the new binary. Argo CD docs note that a restart may be required for build options changes to take effect. If updating an image or volume containing tools, roll out according to your installation mechanism and verify every replica before concluding. [Build options and applying configuration](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#kustomize-build-optionsparameters).

If the same application builds intermittently and fails with file-not-found errors at other times, check consistency across `repo-server` replicas. One Pod having the binary does not prove the entire service has it.

For applications with auto-sync enabled, a tool or options change can generate new manifests on refresh even when application Git commits have not changed. Platform upgrade plans must establish diff inspection windows and coordination with active sync policies.

## 11. Diagnose by Failure Layer

| Symptom | Layer to Check | Concrete Action |
|---|---|---|
| Unregistered version | Version name and `argocd-cm` | Match exact Application version string with registration key |
| Binary does not exist | Image, init container, and mounts | Verify path inside every `repo-server` Pod |
| `permission denied` or exec error | File permissions, architecture, runtime env | Run `version` using exact path and container user |
| `unknown flag` | Version and options pair | Check `--help` of that exact binary, update flag set |
| Kustomization field unrecognized | Tool version or input syntax | Verify active binary before editing source files |
| Error loading file outside root | Paths and load restrictor | Review base/generator layout before relaxing flags |
| Helm inflation reports missing tool | Auxiliary toolchain | Check Helm binary, chart sources, and build environment |
| Local differs from Argo CD | Binary, options, overrides, or dependencies | Compare all inputs instead of Git revision alone |
| ConfigMap edited but output stays stale | Config lifecycle or cache | Confirm process reloaded config, roll out if needed, hard refresh |
| Only some builds fail | Inconsistent replicas | Inspect image, mounts, and checksums across all replicas |
| Builds cleanly but sync rejected | Manifests or Kubernetes policy | Read target resource errors; avoid blindly changing versions |

When reading logs, distinguish source-fetch errors, tool execution errors, build errors, and apply errors. They can surface in the same UI view while requiring entirely different fixes.

## 12. Recovery and Preserving Reproducibility

If a new version causes failures, a recovery plan needs three parts:

1. The old binary remains present and its registration remains valid.
2. The Application or template is reverted to the old version in Git.
3. Build options and related dependencies are restored to the known-good input set.

Then refresh, inspect manifests and diffs, and sync per runbook. Reverting only the version does not automatically undo effects already applied in the cluster; resource or data changes from the prior deployment must be evaluated separately.

For a version name to remain meaningful long term, record the artifact source, checksum, `repo-server` image containing it, options set, list of consuming applications, and key build evidence. During Argo CD upgrades, re-verify custom tool registrations, mounts, configurations, and compatibility rather than assuming they persist intact.

## 13. Lab Exercise

In a lab environment, execute a narrowly scoped version transition:

1. Inventory the default Kustomize version and the version embedded in local `kubectl`; explain why they can differ.
2. Prepare two binaries following your team's artifact workflow and register two distinct paths.
3. Create an Application pinned to a Git tag and selecting the first version.
4. Build the same overlay with both binaries using identical options; classify diffs into identity, content, and formatting.
5. Switch the lab Application to the second version, hard refresh, and compare manifests generated by Argo CD.
6. Test an unregistered version name to observe the error, then restore a valid configuration.
7. Document the steps to revert the application to the older version, including binary, version selector, and build options.

You have completed this lab when you can prove the Application uses the exact expected binary and flag set, and explain every manifest change resulting from the upgrade. Version pinning is valuable when the name in YAML maps to a real, verifiable toolchain managed across the entire GitOps lifecycle.
# Using Patches and Components According to Version Capabilities

Patches modify parts of Kubernetes resources without copying entire manifests. Components package an optional capability consisting of resources and related changes so multiple overlays can reuse them. Both are processed by Kustomize during build; Argo CD uses that output as desired manifests.

To apply them correctly, you need to know the syntax supported by the running Kustomize binary and the integration capabilities of your Argo CD version. An example working on a personal laptop does not confirm `repo-server` will produce the same output.

This lesson builds a Deployment, two patch types, and an `audit` component. Images, repositories, and namespaces are illustrative data; you can verify the build before preparing a real workload.

## 1. Choose Patch or Component by Purpose

| Need | Suitable Representation |
| --- | --- |
| Change a few fields for one environment | Patch in the overlay |
| Change image or replica count | Consider `images` or `replicas` transformers |
| Modify data following standard resource structure | Strategic merge patch |
| Specify an exact path and operation on the document | JSON patch |
| Enable a capability with new resources and patches to existing ones | Component |
| Build a complete deployment target | Overlay selecting base, components, and specific changes |

A patch is an instruction to modify a resource. A component is an organizational unit for reusing a capability. A component can contain patches, but it is not a new patch format.

For example, auditing requires a ConfigMap and updating the Deployment to read that ConfigMap. Packaging both into a component lets overlays opt into them together, instead of each overlay copying both files and having to keep them in sync.

You do not need to turn every single-line patch into a component. Components are useful when a capability is selected independently, has a clear input contract, and is genuinely needed in multiple places.

## 2. Verify Three Layers of Version Capabilities

~~~mermaid
flowchart LR
    A["Syntax in repository"] --> B["Kustomize binary on repo-server"]
    B --> C["Desired manifests"]
    D["Application CRD and Argo CD integration"] --> B
    C --> E["Kubernetes API and admission"]
~~~

There are three independent questions:

1. Does the Kustomize binary understand the fields and file formats in the repository?
2. Do Argo CD and the Application CRD understand the `spec.source.kustomize` fields you use?
3. Does Kubernetes accept the final resources after build?

The official component example requires Kustomize `v3.7.0` or later. Meanwhile, referencing components directly via `Application.spec.source.kustomize.components` was added in Argo CD `v2.10.0`. These two milestones refer to two different capabilities. See [Kustomize component example](https://github.com/kubernetes-sigs/kustomize/blob/master/examples/components.md) and [Argo CD components](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#components).

Reference check commands:

~~~powershell
kustomize version
kubectl version --client
argocd version
~~~

If you have read access to the `repo-server` environment and your installation uses standard names:

~~~powershell
kubectl -n argocd exec deployment/argocd-repo-server -c argocd-repo-server -- kustomize version
~~~

Adjust the namespace, Deployment, and container names to match your actual installation. If an Application selects a custom Kustomize version, identify the exact binary registered for that version; checking only the default binary on `PATH` is not enough.

`kubectl version --client` can show the Kustomize version embedded in `kubectl`. It does not show the Kustomize running inside `repo-server`. See [kubectl version](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_version/).

## 3. Use the Unified `patches` Field

Configuration form used in this lesson:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

patches:
  - path: patch-resources.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
  - path: patch-log-level.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

Each item is an object with `path` or `patch`, optionally accompanied by `target`. Patches can be read from a file or written inline. The `patches` list is processed in declaration order. A `target` can match one or more resources, so scope it accurately. See [Kustomize patches](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patches/).

Do not confuse a patch file with a complete resource. A file containing only the Deployment fields to modify belongs under `patches`, not under `resources` as a second Deployment.

In the example, `target` specifies group, version, kind, and name. With a broader selector, one patch can touch multiple Deployments. During review, count and identify the actual resources modified rather than reading only the patch content.

## 4. Prepare a Self-Contained Base

Lab directory structure:

~~~text
apps/patch-demo/
├── base/
│   ├── kustomization.yaml
│   └── deployment.yaml
├── components/
│   └── audit/
│       ├── kustomization.yaml
│       ├── configmap.yaml
│       └── patch-audit-env.yaml
└── overlays/
    ├── dev/
    │   ├── kustomization.yaml
    │   ├── patch-resources.yaml
    │   └── patch-log-level.yaml
    └── minimal/
        └── kustomization.yaml
~~~

`base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
~~~

`base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
  annotations:
    platform.example.com/config-owner: orders
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.0.0
          env:
            - name: LOG_LEVEL
              value: info
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
~~~

The base intentionally has one `api` container and one `LOG_LEVEL` environment variable. These two preconditions are inputs that the JSON patch later checks.

CPU and memory values illustrate manifest editing, not sizing specifications for every application.

## 5. Strategic Merge Patch Modifies by Resource Structure

`overlays/dev/patch-resources.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: api
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

The patch changes only the `requests` of container `api`. For standard Deployments, Kustomize has merge schema metadata to identify containers by `name`. Unchanged fields like `image`, `env`, and `limits` must still appear in the build output.

Expected output for resources:

~~~yaml
resources:
  requests:
    cpu: 200m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 256Mi
~~~

The convenience of this format is that the patch reads much like the portion of the resource being edited. However, lists do not always merge the way a Deployment's `containers` list does. Behavior depends on the schema and patch strategy of the field type.

For custom resources, do not assume a list with a `name` key automatically merges by that key. Kustomize includes built-in schemas for standard Kubernetes types; custom resources may require supplemental OpenAPI schemas to supply merge keys and strategies. See [Kustomize OpenAPI](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/openapi/).

Without a suitable schema, a JSON patch can express operations more explicitly, though you must still control list positions and input structure.

## 6. JSON Patch Describes Operations by Path

`overlays/dev/patch-log-level.yaml`:

~~~yaml
- op: test
  path: /spec/template/spec/containers/0/name
  value: api
- op: test
  path: /spec/template/spec/containers/0/env/0/name
  value: LOG_LEVEL
- op: replace
  path: /spec/template/spec/containers/0/env/0/value
  value: debug
~~~

The patch uses index `0` to select the first container and first environment variable. Two `test` operations verify the expected names before replacing the value. If the base changes ordering or renames them, the build is meant to fail so the author revisits the intent.

Do not treat list indices as stable identities. Adding a sidecar at the start of the list can shift `containers/0` to point to a different object.

Operations to understand:

| Operation | Semantics to Note |
| --- | --- |
| `test` | Asserts the current value; mismatch causes an error |
| `replace` | Replaces the value at an existing path |
| `add` | Adds a field or element according to JSON patch semantics |
| `remove` | Deletes the target at an existing path |

`add` does not automatically create missing parent objects. When appending to the end of a list with `/-`, the parent list must already have an appropriate structure. Operations are evaluated sequentially per [RFC 6902 — JSON Patch](https://datatracker.ietf.org/doc/html/rfc6902).

A JSON patch can be written in YAML as shown; the name "JSON patch" refers to the operation model, not a requirement that the file carry a `.json` extension.

## 7. Escape Annotation and Label Keys Properly

To add the annotation `platform.example.com/tier` to an object that already has a `metadata.annotations` map, the JSON patch snippet can be:

~~~yaml
- op: add
  path: /metadata/annotations/platform.example.com~1tier
  value: dev
~~~

In JSON Pointer, `/` inside a key name is represented as `~1`, and `~` is represented as `~0`. Writing the annotation's slash literally in the path describes an extra nested object level. See [RFC 6901 — JSON Pointer](https://datatracker.ietf.org/doc/html/rfc6901).

The lesson's base already defines `metadata.annotations`, so the parent map exists. If the parent map does not exist yet, choose an appropriate way to initialize it or use a suitable patch. Do not add a brand-new `annotations` map in a way that accidentally overwrites annotations you meant to keep.

This example is an extra patch to try separately; it is not included in the sample `patches` list. To apply it, declare the file or inline content in the Kustomization.

## 8. Create the `audit` Component with Resource and Patch

The component represents an optional capability: providing ConfigMap `orders-audit` and wiring it into container `api`.

`components/audit/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1alpha1
kind: Component
resources:
  - configmap.yaml
patches:
  - path: patch-audit-env.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

`components/audit/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-audit
data:
  AUDIT_ENABLED: "true"
  AUDIT_FORMAT: json
~~~

`components/audit/patch-audit-env.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: api
          envFrom:
            - configMapRef:
                name: orders-audit
~~~

The component assumes receiving resources include Deployment `orders-api` and container `api`. That is part of the component's contract. It does not create the base Deployment itself and is not meant to be a standalone Application in this lesson.

`kind: Component` with API `v1alpha1` is Kustomize syntax read during the build step. You do not need to install a CRD named Component into the cluster to use this pattern. The output handed to Kubernetes is the combined Deployment and ConfigMap.

The lesson uses a ConfigMap with a stable name for easy observation. With real workloads, how the application picks up configuration changes and rollout triggers must be designed separately; updating a ConfigMap does not by itself prove the process reloaded configuration.

## 9. Overlay Selects the Component and Overlay-Specific Patches

`overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: patch-demo-dev

components:
  - ../../components/audit

patches:
  - path: patch-resources.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
  - path: patch-log-level.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

`overlays/minimal/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: patch-demo-minimal
~~~

Both overlays use the same base, while `minimal` does not include the `audit` component. Differences to verify:

| Attribute | minimal | dev |
| --- | --- | --- |
| Output resources | One Deployment | Deployment and audit ConfigMap |
| `LOG_LEVEL` | `info` | `debug` |
| CPU request | `100m` | `200m` |
| Container `envFrom` | Undeclared | References `orders-audit` |
| Namespace | `patch-demo-minimal` | `patch-demo-dev` |

The path `../../components/audit` is relative to the overlay directory. Patch paths inside the component are relative to the component directory. Do not rewrite all paths relative to the repository root when composing configurations.

Components are selected via `components`, not placed in `resources` like an ordinary base. Kustomize combines the capability during the overlay's build; no separate component apply step is needed.

## 10. Validate Combinations, Not Just Individual Files

From the repository root:

~~~powershell
kustomize build ./apps/patch-demo/overlays/minimal
kustomize build ./apps/patch-demo/overlays/dev
~~~

Or using the Kustomize embedded in `kubectl`:

~~~powershell
kubectl kustomize ./apps/patch-demo/overlays/minimal
kubectl kustomize ./apps/patch-demo/overlays/dev
~~~

Building does not apply resources. Check:

- Expected resource count and identities.
- Container `api` retains `image`, `env`, and `limits` from the base.
- Requests in `dev` are updated without dropping `limits`.
- `LOG_LEVEL` changes to `debug` only in `dev`.
- The audit ConfigMap and `envFrom` reference appear together.
- `minimal` contains neither resources nor references from `audit`.

Do not evaluate a component by building it in isolation alone. Components patch resources supplied by a base, so they must be tested in actual composed combinations.

If you have multiple optional components, build a matrix of combinations supported by your organization. One component working alongside the base does not guarantee all component combinations are compatible.

For instance, two components both setting `serviceAccountName` to different values represent a conflict of intent. The fact that a build order happens to pick one value does not settle the business question of which configuration is right.

## 11. Use Patches and Components in an Application

A clean way to keep local outputs and Argo CD easy to compare is to declare patches and components in the repository and point the Application to the overlay:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: patch-demo-dev
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/argocd-training.git
    targetRevision: main
    path: apps/patch-demo/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: patch-demo-dev
~~~

The destination namespace must be provisioned or have an explicit creation mechanism. The Project must allow the source, destination, and any kinds introduced by components. A component adding a ConfigMap or ClusterRole can alter the required permission scope compared to the base.

Argo CD also supports inline patches under `source.kustomize.patches`. This fits cases where configuration is generated from an ApplicationSet or target metadata, though you must account for that input when comparing against local builds.

Example source snippet adding an annotation via strategic merge:

~~~yaml
kustomize:
  patches:
    - target:
        group: apps
        version: v1
        kind: Deployment
        name: orders-api
      patch: |-
        apiVersion: apps/v1
        kind: Deployment
        metadata:
          name: orders-api
          annotations:
            platform.example.com/validation-channel: lab
~~~

This is an addition inside `spec.source`, not a standalone manifest. Read [Argo CD Kustomize patches](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#patches) to check support in your running version.

Avoid declaring the same change in both the repository and the Application just to "make sure it applies." Choose one place that expresses intent clearly and inspect the actual output.

## 12. Components Directly in an Application and `ignoreMissingComponents`

On supported Argo CD versions, components can be added from the Application:

~~~yaml
spec:
  source:
    repoURL: https://git.example.com/labs/argocd-training.git
    targetRevision: main
    path: apps/patch-demo/overlays/minimal
    kustomize:
      components:
        - ../../components/audit
~~~

Component paths are relative to the Kustomization at `source.path`. The snippet above creates a `minimal` variant with `audit` added; it differs from locally building the `minimal` directory without supplying the extra component.

Use only **one place to select `audit`** per variant: either the repository overlay or the Application. Do not keep references to the same component in both without verifying the effect.

`ignoreMissingComponents` lets you skip missing components or directories lacking a Kustomization per the documented integration behavior. It is meant for intentional optional designs, not as a blanket way to ignore component errors.

If auditing is mandatory for an environment, ignoring a misspelled directory name can produce manifests missing required configuration. In that case, let the build fail and fix the reference. Ignoring missing components also does not make a component containing an invalid patch valid.

Check both the Application CRD and server version. A repository file using `Component` successfully does not prove `source.kustomize.components` exists on an older Argo CD installation.

## 13. Migrate Legacy Patch Syntax with Verification

`patchesStrategicMerge` and `patchesJson6902` were marked deprecated starting in Kustomize `v5.0.0`. Deprecated does not mean every binary removed support immediately. Documentation recommends moving to `patches` and outlines compatibility plans per Kustomization API. See [patchesStrategicMerge](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patchesstrategicmerge/) and [patchesJson6902](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patchesjson6902/).

Legacy example:

~~~yaml
patchesStrategicMerge:
  - patch-resources.yaml
~~~

Migrated form:

~~~yaml
patches:
  - path: patch-resources.yaml
~~~

For JSON patches, preserve the target along with operation content when migrating:

~~~yaml
patches:
  - path: patch-log-level.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

Do not just rename the field and leave all legacy structure untouched. An older file with `patches` as a list of strings also needs to be checked against the syntax supported by the target binary.

`kustomize edit fix` can assist in migrating configurations. Since this command edits source files, perform it in a reviewable change and inspect the diff. After migrating, build every affected overlay with the target version and compare before/after manifests.

If the goal is purely a syntax change, the output resources should preserve deployment semantics. Renamed resources, changed namespaces, or dropped list items are changes that require separate explanation rather than being accepted as default side effects.

## 14. Manage Kustomize Versions in Argo CD

Argo CD allows registering additional Kustomize binaries and selecting them per Application. Putting a version string in an Application does not automatically download or install that binary.

Example configuration prepared by the operations team:

~~~yaml
data:
  kustomize.path.v5.6.0: /custom-tools/kustomize_5_6_0
~~~

Once the corresponding binary is available and registered in `argocd-cm`, an Application can select it:

~~~yaml
spec:
  source:
    kustomize:
      version: v5.6.0
~~~

Version `v5.6.0` only illustrates how names and paths map, not a recommendation for a specific release. Pick versions verified by the operations team against relevant repositories. See [Custom Kustomize versions](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

Global or per-version build options also affect output. Do not change shared options like the load restrictor just to get a failing overlay through before understanding the intended paths and access boundaries.

In environments with multiple `repo-server` replicas, keep binaries and configuration consistent. A single local build on a newer version is not enough reason to skip checking the actual rendering environment.

## 15. Triage Errors Before Fixing

| Symptom | Layer to Check | How to Investigate |
| --- | --- | --- |
| Unknown field or unreadable Kustomization | Syntax and Kustomize binary | Determine the active build version and check field structure |
| Application rejects new `kustomize` field | Argo CD integration or CRD | Inspect server, CRD, and matching-version docs |
| Component not found | Path and component selection | Recalculate path from source/overlay; verify Kustomization file |
| Unique target not found | Identity or patch scope | Check group, kind, name, namespace, and loaded resources |
| JSON `test` fails | Input assumptions changed | Inspect base and pre-patch composition; fix intent or path |
| `replace` reports missing path | Field does not exist at patch time | Check structure and `add`/`replace` semantics |
| List items lost | Merge strategy or schema | Check resource type and OpenAPI; inspect partial outputs |
| Two components create duplicate resources | Composition design | Designate one provider or split responsibilities |
| Local succeeds, Argo CD differs | Revision, binary, options, or Application override | Compare all render inputs |
| Build succeeds but sync rejected | Kubernetes API, policy, or permissions | Read final manifests and apply errors rather than only tweaking patches |

Kustomize patches operate on input manifests at build time. They are not live resource patch commands and cannot read fields that only appear after cluster defaulting or admission mutation.

Thus, a path existing on a live Deployment does not guarantee it exists in the document the JSON patch is processing. This is why it is important to inspect the right stage of the pipeline.

## 16. Lab Exercise and Evidence to Keep

Run against a test repository and Application:

1. Record the local Kustomize version and the `repo-server` environment version.
2. Build `minimal`, noting the resource count and fields inherited from the base.
3. Build `dev`, verifying the strategic merge output and `LOG_LEVEL=debug`.
4. Confirm `audit` produces both the ConfigMap and the `envFrom` reference.
5. Reorder containers on a test branch and observe the JSON `test` operation blocking the invalid edit.
6. Restore the input, then try adding an annotation containing `/` using an escaped JSON Pointer.
7. Compare Argo CD desired manifests with local output at the same revision.
8. Sync only after confirming the resource scope and configuration to be deployed.

Application inspection commands:

~~~powershell
argocd app get patch-demo-dev
argocd app manifests patch-demo-dev
argocd app diff patch-demo-dev
~~~

If a hard refresh is needed, check the auto-sync policy first, as detecting a new diff can trigger a sync under active policies. The example Application in this lesson does not enable auto-sync.

Completion evidence:

~~~text
Argo CD server version:
Application CRD compatibility:
Kustomize binary/version:
Build options:
Repository revision:
Overlay path:
Selected components:
Patch targets:
Expected changes:
Resource identities after build:
Local/Argo CD comparison:
~~~

You have completed this lesson when you can explain which patches rely on schema-aware merging, which depend on list positions, what a component provides, and which tool version actually produced the verified manifests.
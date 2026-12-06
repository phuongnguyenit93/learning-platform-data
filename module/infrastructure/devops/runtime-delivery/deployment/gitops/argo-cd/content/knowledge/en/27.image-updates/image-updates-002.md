# Checking Compatibility and Declaring ImageUpdater by Version

Argo CD Image Updater configuration must match the installed controller and API. A YAML file can be syntactically valid yet use the wrong configuration generation, contain unsupported fields, or rely on defaults that have changed.

What needs checking is not just “which version of Image Updater is running”, but the entire stack of components:

~~~text
Image Updater controller
+ installed CRD and stored CR data
+ Argo CD version/configuration
+ Kubernetes API
+ installation chart or manifests
+ source type and write-back method
~~~

This lesson uses two reference points for illustration: the legacy `0.17` line with annotations on the Application, and CRD configuration checked against tag `v1.4.1`. These are concrete reference points for examples, not a requirement that every system use them or a claim that any arbitrary Argo CD version pair is certified compatible.

## 1. Distinguishing similar-looking version numbers

| Value | What does it represent? | What does it NOT prove? |
|---|---|---|
| Image Updater `v1.4.1` | Release of the updater controller/binary | Not the Argo CD version |
| Argo CD version | Release of Argo CD managing Applications | Does not say the updater CRD is updated |
| Helm chart version | Release of the installation package | Does not guarantee images are not overridden |
| Chart `appVersion` | Metadata about the application in the chart | Not proof of the actual running binary |
| `argocd-image-updater.argoproj.io/v1alpha1` | Kubernetes API group and version | Does not mean the controller is release 1.0 |
| `argoproj.io/v1alpha1` | Application API in the examples | Not the ImageUpdater API |

Two different controller releases can both use `v1alpha1` while their schema or default behaviors have changed. Looking at `apiVersion` alone is not enough to identify which release a configuration belongs to.

Similarly, upgrading a chart version does not prove the CRD in the cluster was upgraded along with it. You must inspect the deployment output and the schema being served by the API server.

## 2. Two main configuration generations

### 2.1. Legacy line: annotations on Application

The [release-0.17 Application documentation](https://argocd-image-updater.readthedocs.io/en/release-0.17/configuration/applications/) describes selecting applications via the `image-list` annotation and configuring images with corresponding annotations.

Illustrative fragment:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-dev
  namespace: argocd
  annotations:
    argocd-image-updater.argoproj.io/image-list: catalog=registry.example.com/team/catalog:~1.4.0
    argocd-image-updater.argoproj.io/catalog.update-strategy: semver
~~~

This is an Application fragment without the full `spec` needed for deployment. It shows where configuration is stored in the legacy model.

Do not create `kind: ImageUpdater` and paste this list of annotations inside `spec`. An old controller does not understand a new CRD just because the tool name stayed the same.

### 2.2. v1.x line: ImageUpdater custom resource

Starting from v1.0.0, the project moved to a CRD model. The [overview documentation](https://argocd-image-updater.readthedocs.io/en/stable/) clearly separates v1.x docs from v0.x docs.

Basic structure:

~~~yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: catalog-dev-updater
  namespace: argocd
spec:
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
~~~

This CR selects an Application and then defines the image to track. It does not replace the Application and does not contain the entire workload deployment configuration.

### 2.3. Do not infer the entire mechanism from “annotations exist”

Some v1.x versions support a bridge to read configuration from annotations via `useAnnotations`. Therefore:

~~~text
Annotations present
  ≠ certainly using a v0.x controller

ImageUpdater CR present
  ≠ certainly all image configuration comes from the CR
~~~

To know which configuration is in effect, you must read the CR, the annotation-reading mode, and the selected Application. A later section uses a concrete example at v1.4.1 to clarify this mechanism.

## 3. Identifying the documentation source for the right release

Documentation URLs carry different meanings:

| Source | What is it used for? |
|---|---|
| Old release branch docs | Reading configuration for the corresponding legacy system |
| `stable` | Referencing documentation for the current stable line |
| `latest` or `master` | Exploring features on the development branch |
| Files at a specific Git tag | Cross-checking schema and configuration of a chosen release |
| Release notes | Finding behavior changes, bug fixes, and migration steps |

Do not use an example from `latest` as proof that a field already exists in the running version. When reproducibility is needed, record the exact tag or commit of the docs/manifests used.

In this lesson, the schema is checked against [CRD v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/config/crd/bases/argocd-image-updater.argoproj.io_imageupdaters.yaml). For another system, replace this reference point with the chosen release for that system.

An Argo CD dependency inside the updater's `go.mod` alone is also not a guarantee matrix certifying every deployment combination as compatible. You must inspect release requirements, the integration style in use, and actual end-to-end test results.

If the release documentation has not confirmed a needed combination, record its status as “unconfirmed” and verify it in a test environment. Do not invent rules such as “every updater 1.x works with every Argo CD 3.x”.

## 4. Recording a compatibility sheet before editing configuration

A short record helps prevent partial upgrades without awareness:

~~~text
Image Updater controller:
  release:
  image reference:
  actual running image digest:
  manifests or chart source:

ImageUpdater CRD:
  release/commit source:
  served versions:
  storage version:
  verified schema:

Argo CD:
  server/controller version:
  namespace holding Applications:
  source type:
  how Applications are managed:

Kubernetes:
  API server version:
  kubectl version:
  controller permissions:

Configuration:
  direct CR or useAnnotations:
  write-back method:
  repository/branch/path written to:
  test image and Application:
~~~

Not every item is available from a single command. The goal is to capture components that can drift apart, not produce a report relying solely on a Helm release name.

### 4.1. Inspecting the actual binary and image

Reference read-only commands:

~~~bash
argocd-image-updater version

kubectl -n argocd get deployments

kubectl -n argocd get deployment argocd-image-updater-controller \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" image="}{.image}{"\n"}{end}'
~~~

The Deployment name here matches the reference line's installation example. If using a chart or custom naming, select the right resource after inspecting the cluster inventory.

The binary on a personal workstation can differ from the controller inside the Pod. When you need to verify the running artifact, read the corresponding Pod and `status.containerStatuses[].imageID`, and confirm the Pod has rolled out to the expected Deployment.

### 4.2. Inspecting Argo CD and Kubernetes

~~~bash
argocd version

kubectl version
~~~

`argocd version` can display both client and server once connected. Distinguish the two values; a newer CLI on a laptop does not upgrade the application controller.

If Argo CD has multiple components at different revisions during a rollout, inspect the corresponding workload configurations. Do not sign off compatibility based on just one container having moved to a new version.

## 5. Checking the served CRD, not just the CR file in Git

### 5.1. Does the CRD exist?

~~~bash
kubectl get crd imageupdaters.argocd-image-updater.argoproj.io
~~~

If not found, determine:

- Are you connected to the right cluster containing the Applications?
- Does the cluster use the CRD model?
- Is the CRD uninstalled or skipped during a chart upgrade?
- Are the context and account read permissions correct?

A missing CRD error is not a reason to arbitrarily change `apiVersion` until `apply` succeeds.

### 5.2. Which API versions are served and stored?

~~~bash
kubectl get crd imageupdaters.argocd-image-updater.argoproj.io \
  -o jsonpath='{range .spec.versions[*]}{.name}{" served="}{.served}{" storage="}{.storage}{"\n"}{end}'
~~~

In the reference schema, the custom resource is namespaced and the API used is `v1alpha1`. This information establishes the API shape, not the release origin of the entire CRD.

If two releases both use `v1alpha1`, you must compare schema, defaulting, and validation on the relevant fields. You cannot read `storage=true` and conclude the cluster already has the v1.4.1 CRD.

### 5.3. Viewing fields currently known to the API server

~~~bash
kubectl explain imageupdater.spec --recursive

kubectl explain imageupdater.spec.applicationRefs --recursive
~~~

Compare against the CRD file pinned in your infrastructure management source. If a field exists in newer documentation but is absent from the cluster schema, that is a sign of version skew to resolve.

Conversely, a field accepted by the schema does not guarantee an older controller implements that field's behavior properly. Schema and binary must be treated as a pair.

### 5.4. Chart upgrade does not automatically prove CRD upgrade

Helm has special handling for CRDs placed in the `crds/` directory and does not manage upgrading or deleting them like regular resources. [Helm's CRD guide](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/) explains this limitation.

A specific chart may include additional mechanisms or procedures. Read and verify how the chart in use manages CRDs, rather than assuming every chart behaves the same way.

Do not delete the CRD to “reinstall cleanly” in a system that already has CRs. The CRD and instances holding configuration data must be managed under a controlled migration plan.

## 6. Declaring the CR directly at the v1.4.1 reference point

The example below is for a Helm Application named `catalog-dev` in namespace `argocd`. The lesson's registry and repository are placeholders; replace them with your lab environment.

Chart assumptions:

~~~yaml
image:
  repository: registry.example.com/team/catalog
  tag: "1.4.1"
~~~

Illustrative CR:

~~~yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: catalog-dev-updater
  namespace: argocd
spec:
  commonUpdateSettings:
    updateStrategy: semver
    allowTags: 'regexp:^1\.4\.[0-9]+$'
  writeBackConfig:
    method: git
    gitConfig:
      branch: main
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
~~~

Points to read accurately:

| Field | Meaning in the example |
|---|---|
| `metadata.namespace` | Namespace of the CR and selected Application |
| `applicationRefs` | List of application selection rules |
| `namePattern` | Selects Applications by name within scope |
| `images` | Structured list of images |
| `alias` | Logical key for the image |
| `imageName` | Image repository with constraint used for selection |
| `manifestTargets.helm` | Mapping to chart parameters |
| `commonUpdateSettings` | Update configuration at the corresponding level |
| `writeBackConfig` | How image changes are stored |

This is only the CR declaration; it does not include controller installation, Git/registry permissions, or the full Application. Applying successfully does not prove those prerequisites are ready.

Do not put:

~~~yaml
spec:
  namespace: catalog-dev
~~~

into this example to specify the workload namespace. That field does not belong to the current reference API. The namespace where the Deployment runs lives in the Application's destination or workload manifest, which is a separate concept.

## 7. Converting legacy annotations to structured fields

The goal of migration is to preserve update intent, not merely rename keys.

Legacy annotations fragment:

~~~yaml
metadata:
  annotations:
    argocd-image-updater.argoproj.io/image-list: catalog=registry.example.com/team/catalog:~1.4.0
    argocd-image-updater.argoproj.io/catalog.update-strategy: semver
    argocd-image-updater.argoproj.io/catalog.helm.image-name: image.repository
    argocd-image-updater.argoproj.io/catalog.helm.image-tag: image.tag
    argocd-image-updater.argoproj.io/catalog.ignore-tags: latest,dev
    argocd-image-updater.argoproj.io/write-back-method: git
~~~

Corresponding CR structure:

~~~yaml
spec:
  writeBackConfig:
    method: git
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          commonUpdateSettings:
            updateStrategy: semver
            ignoreTags:
              - latest
              - dev
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
~~~

This fragment focuses on field mapping; add metadata, branch, and credentials per your specific design before use.

The [migration guide at v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/migration.md) provides conversions for images, strategies, and write-back. Data type mistakes to watch for:

| Data | Common legacy form | CR form to verify |
|---|---|---|
| Image list | Comma-separated string | `images` array |
| Ignore tags | Annotation string | Array of strings |
| Platforms | Annotation string | Array of strings |
| Force update | Annotation value is a string | Boolean |
| Helm parameter | Names in annotation key/value | `manifestTargets.helm` fields |
| Write-back | Application annotation | Write-back configuration fields |

Do not turn a boolean into a string just because the old config lived in an annotation:

~~~yaml
# Boolean type
forceUpdate: false
~~~

differs from:

~~~yaml
# String; not the expected boolean type
forceUpdate: "false"
~~~

Likewise, do not copy `"latest,dev"` verbatim into a field where the schema expects a list. Valid YAML syntax does not prove the data types match the CRD.

### 7.1. Check both alias and rendered output

Aliases can change during conversion. If an old annotation used `catalog` while the new CR mapping describes a different image, behavior can change even though the Application name is right.

Keep a before/after table for each image: repository, constraint, strategy, filters, platforms, mapping, credential reference, and write-back. Then verify the rendered manifest contains the expected full image reference.

Do not add `forceUpdate: true` on your own to mask an image mismatch error. First verify whether the image name, registry, and renderer are correct.

## 8. The useAnnotations bridge in a supporting version

With v1.4.1, you can select an Application via CR while reading image configuration from annotations:

~~~yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: catalog-annotation-bridge
  namespace: argocd
spec:
  applicationRefs:
    - namePattern: catalog-dev
      labelSelectors:
        matchLabels:
          image-updater-mode: legacy-annotations
      useAnnotations: true
~~~

The selected Application must carry the corresponding label and valid image annotations, such as `image-list`.

This is a compatibility mechanism in supporting versions, not the controller automatically scanning every legacy annotation without a selecting CR.

Per [Application configuration at v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/applications.md), when `useAnnotations: true`, CR-level image settings, common settings, and write-back configuration are not used as in direct mode; the controller pulls the corresponding configuration from annotations. Image verification settings follow their own rules in this version.

That creates an easy mistake to make:

~~~yaml
spec:
  writeBackConfig:
    method: git
  applicationRefs:
    - namePattern: catalog-dev
      useAnnotations: true
~~~

Merely seeing `method: git` in the CR is not enough to assert this application will use Git write-back. You must read the effective write-back annotation in bridge mode.

The clear operational approach is to pick one of the two models for an Application during testing:

- Direct CR: declare images and related settings inside the CR.
- Annotations bridge: CR selects the application, corresponding settings live in annotations.

Do not open two different ImageUpdater CRs simultaneously writing to the same Application just to test both approaches.

### 8.1. Do not guess rules of another version

The `useAnnotations` field, validation behavior, and exceptions can vary across releases. A v1.4.1 example is not proof that every v1.x release shares the exact same mechanism.

If a field does not appear in the installed schema, do not use `--validate=false` to force apply. Upgrade the stack according to plan or choose a model that is actually supported.

## 9. Namespace, watch scope, and RBAC are three separate conditions

A CR created in the right cluster but outside the watch scope can still go unprocessed by the controller. A controller watching the right namespace but lacking API permissions also cannot do its job.

### 9.1. Distinguishing the namespaces

| Namespace | Role |
|---|---|
| Controller namespace | Where the Image Updater Deployment/Pod runs |
| CR namespace | Where the ImageUpdater CR is stored |
| Application namespace | Where the Application CR is stored |
| Destination namespace | Where the workload is deployed in the target cluster |

In the reference model, an ImageUpdater CR selects Applications in the CR's own namespace. The controller may need to watch that namespace if it is installed in a different namespace.

Example:

~~~text
controller: updater-system
ImageUpdater CR: team-a
Application: team-a
workload: catalog-runtime
~~~

Merely setting a namespace field in a CR does not automatically grant permissions or expand the controller's watch scope.

### 9.2. Default watch scope can change on upgrade

The [installation guide at v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/install/installation.md) describes watching the controller's own namespace by default, along with options to configure a list of namespaces or cluster-wide scope.

If a system previously relied on cluster-wide watching by default, upgrading manifests can drop the scope the team expects.

Conditions that must all hold together:

~~~text
Controller configured to watch the namespace
  + ServiceAccount has permissions in that namespace
  + CR lies within the watch scope
  + Application lies within the CR's selection scope
~~~

Do not use `--watch-namespaces="*"` as a default fix for every application-not-found error. Pick the needed scope and grant corresponding RBAC.

### 9.3. Checking permissions using the exact identity

Example in an environment permitting impersonation:

~~~bash
UPDATER_SA="actual-service-account-name"

kubectl auth can-i list applications.argoproj.io \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$UPDATER_SA"

kubectl auth can-i list imageupdaters.argocd-image-updater.argoproj.io \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$UPDATER_SA"
~~~

Adjust the namespace and ServiceAccount name to match your installation. Whoever runs impersonation commands also needs appropriate permissions; an impersonation error differs from the ServiceAccount lacking list permissions.

This only exemplifies read-permission checks. Write-back has separate Application or Git write requirements. Do not infer from one `can-i list` command that the entire flow has sufficient permissions.

### 9.4. Applications in any namespace requires support on both sides

Release-0.17 documentation had specific limitations for Applications outside the control plane namespace. The newer model has different watch scope and namespace selection, yet Argo CD must still be configured to manage Applications in that namespace.

Consult [Argo CD's Applications in any namespace guide](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/) along with AppProject, controller, and RBAC requirements. Enabling a capability in the updater does not automatically enable it in Argo CD.

In a multi-cluster architecture, the CR needs to reside in the cluster managing Applications per the current controller model, rather than placing it in a workload cluster and expecting the control plane updater to see it.

## 10. Checking defaulting and inheritance when upgrading to v1.4.0 or later

A notable compatibility change resides in already-stored data, not just new manifest files.

The [defaulting migration note at tag v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/index.md) states that CRDs from v1.0.0 through v1.3.x could default and store:

~~~yaml
updateStrategy: semver
forceUpdate: false
~~~

inside existing `commonUpdateSettings` objects that omitted those fields. Values at a child level can block inheritance from a parent level.

### 10.1. Example where intent and stored data diverge

Original intent:

~~~yaml
spec:
  commonUpdateSettings:
    updateStrategy: newest-build
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog
          commonUpdateSettings:
            allowTags: 'regexp:^build-[0-9]+$'
~~~

The author wanted the image to inherit `newest-build`, adding only a tag filter at the image level.

A CR created under the older schema may already have stored the following data at the image level:

~~~yaml
commonUpdateSettings:
  allowTags: 'regexp:^build-[0-9]+$'
  updateStrategy: semver
  forceUpdate: false
~~~

At this point the child level no longer “omits strategy” in the data the controller reads. It already holds a concrete value.

### 10.2. Upgrading the CRD does not automatically erase old stored data

Release v1.4.0 introduced the change removing these defaults at the CRD level, documented in the [v1.4.0 release notes](https://github.com/argoproj-labs/argocd-image-updater/releases/tag/v1.4.0). However, values already stored on older CRs must be reviewed separately.

Two CRs whose source files look identical but were created under different schemas can hold different live data. You therefore must read the live object:

~~~bash
kubectl -n argocd get imageupdater catalog-dev-updater -o yaml
~~~

Compare the global, ApplicationRef, and image levels. Remove only overrides confirmed to be unintended defaults; keep values that operators genuinely intended to declare.

Do not strip out every `forceUpdate: false` or `updateStrategy: semver` in bulk. They may be intentional choices for an application.

### 10.3. Distinguishing absent from false

In a system with inheritance:

~~~text
forceUpdate omitted
  → can inherit from parent level

forceUpdate: false declared
  → holds an explicit value at that level
~~~

The two states are not equivalent. Likewise, `semver` at the image level can actively override `newest-build` at the global level.

According to the [strategy docs at v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/basics/update-strategies.md), configuration levels follow a precedence order. To confirm migration, verify behavior after live data has been normalized to match intent.

Do not assume a single re-apply from Git automatically removes all old defaults. The update method, field ownership, and managed fields can affect the outcome. Readback is a required step.

## 11. Multi-layer manifest validation

A workflow can use:

~~~mermaid
flowchart LR
    A[Select release] --> B[Verify schema and binary]
    B --> C[Check YAML and data types]
    C --> D[Server dry-run]
    D --> E[Read object after defaulting]
    E --> F[Test controller with lab app]
    F --> G[Verify write-back]
    G --> H[Check Argo CD render and sync]
~~~

### 11.1. Local checks have limits

A YAML parser only validates syntax. A validator lacking the ImageUpdater schema may skip custom resources or report a missing schema.

If using an offline schema, pin the exact CRD/schema file for the release under check. A schema pulled from a newer branch may accept fields the current cluster does not understand.

Do not enable an option to skip all custom resources and then report “manifest validated”.

### 11.2. Using server-side dry-run in a test environment

Once the right CRD is installed in the validation cluster:

~~~bash
kubectl --context validation-cluster \
  apply --dry-run=server \
  --validate=strict \
  --filename imageupdater.yaml \
  --output=yaml
~~~

This command does not persist the CR, yet sends a request to the API server. It checks against that cluster's schema and admission; it does not run the Image Updater reconcile loop.

The [kubectl apply documentation](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) describes strict validation and dry-run. Server-side field validation capability also depends on the API server; understand the fallback behavior of your tooling.

Do not use `--validate=false` to “fix” unknown fields. That can hide configuration being silently dropped or pruned.

### 11.3. Dry-run does not simulate the registry and Git

A successful dry-run does not confirm:

- The controller is watching that namespace.
- The ServiceAccount has required permissions.
- The Application is matched by selectors.
- Credentials can read the registry.
- Helm/Kustomize/plugin mapping is right.
- The bot can push to Git.
- Argo CD can read the change and deploy it.

[Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run) describes dry-run as sending a request through API processing without persisting the object. It does not replace a full controller test.

### 11.4. Readback after real apply in the lab

After creating the CR in an authorized environment, read it back:

~~~bash
kubectl -n argocd get imageupdater catalog-dev-updater -o yaml
~~~

Check whether fields were altered by defaulting, whether they remain as expected, and whether controller status reflects observing the object. When errors involve types or unknown fields, examine apply warnings as well, not just the exit code.

## 12. Hands-on exercise comparing the two declaration models

The exercise uses an isolated environment and does not require installing two controllers writing to the same application.

### 12.1. Preparing the inputs

Set up a lab Application named `catalog-dev` with a known image, a set of test tags, and a dedicated Git repository. Define upfront:

~~~text
Current image: 1.4.1
Desired valid candidate: 1.4.3
Out-of-scope tag: 1.5.0
Prerelease tag: 1.4.4-rc.1
Expected write-back: Lab Git repo
Initial sync: manual
~~~

The registry and tag names must actually exist if you test registry behavior. You cannot prove candidate selection using a placeholder URL.

### 12.2. With a legacy system kept for testing

Read the documentation for that exact release, create Application annotations per that system's configuration, and verify the controller picks up the right application.

Do not put a v1.4.1 CR into a cluster running only controller 0.17 and treat an unrecognized Kind error as an image registry bug.

### 12.3. With the reference CRD system

1. Confirm binary, CRD, and watch scope.
2. Check the direct CR from the example section via server dry-run.
3. Create the CR selecting strictly one lab Application.
4. Read back live data.
5. Verify the selected candidate is `1.4.3`.
6. Inspect the commit or override actually written.
7. Render the desired state and check the full image reference.
8. Only sync after review if the exercise requires running the workload.

Keeping automated sync off on the first run helps distinguish “updating configuration” from “deploying”. It does not stop the updater from writing to Git, as that is a separate step.

### 12.4. Testing the annotations bridge as a separate branch

Transfer management of the lab Application to a CR using `useAnnotations` per your test environment's procedure. Ensure no two CRs process the application simultaneously during the transition.

Valuable experiments:

- Change the strategy in the CR while keeping other annotations.
- Observe which configuration takes effect under bridge mode.
- Check where the write-back method is actually taken from.
- Record the differences compared to direct CR mode.

The goal is to understand configuration sources, not to create a multi-writer mix and guess precedence.

## 13. A reviewable migration process

A plan to move from annotations to CRD should produce concrete deliverables:

| Step | Required outcome |
|---|---|
| Inventory | List of Applications, images, and current config locations |
| Release selection | Pinned controller, CRD, chart/manifests |
| Conversion | Before/after table of selectors, mappings, and policies |
| Permission prep | Appropriate watch scope, RBAC, Git/registry credentials |
| Schema check | Field/type/defaulting issues resolved |
| Single-Application pilot | Correct candidate and write-back |
| Write ownership handoff | One clear owner per Application/image |
| Readback | Live data and rendered output match intent |
| Expansion | Group-by-group rollout with observability and stop controls |
| Closure | Old configuration no longer causes confusion or conflict |

Do not back up only Deployment manifests. Keep updater configurations, related annotations, live CR data, release manifests, and generated write-back commits, stored appropriately when sensitive data is involved.

If an Application is generated by an ApplicationSet, migrate annotations at the corresponding template source. Deleting annotations on the child while leaving the old template can cause them to reappear.

If the ImageUpdater CR is managed by GitOps, update the Git source rather than only patching live and letting Argo CD restore the old value.

### 13.1. Preparing rollback before changing the stack

Rollback planning may need to examine:

- Can the old binary read the new CR schema?
- Did old CRs gain new fields that the old binary ignores?
- What data did defaulting alter?
- Which commits did the bot write during the upgrade?
- Where is the Application reading overrides from?
- Do we need to preserve an already-approved desired image?

Rolling the controller image back to an old tag does not automatically revert Git commits the updater made. Downgrading a CRD should also not be treated as equivalent to rolling back a Deployment.

If migration fails, isolate the writing actor according to the designed procedure and determine the effective desired state before restoring. Do not run old and new controllers concurrently on the same Application to see “whichever works”.

## 14. Common compatibility errors

| Symptom | Cause to examine | Next check |
|---|---|---|
| `no matches for kind ImageUpdater` | Missing CRD, wrong context, or wrong API | Cluster, CRD, and served versions |
| Unknown field `spec.namespace` | Example doesn't match current schema | Release docs and metadata namespace |
| Wrong boolean/list type | Copied annotation string verbatim into CR field | Schema and migration mapping |
| CR created but unprocessed | Watch scope, RBAC, or controller version mismatch | Logs, args/env, ServiceAccount |
| No Applications matched | Wrong namespace, pattern, or labels | Application inventory and selectors |
| Edited CR but behavior follows annotations | `useAnnotations: true` | Selected configuration source |
| Global strategy has no effect | Child override or old stored defaults | Live CR at each level |
| Field passes validation but does nothing | Newer schema, older controller, or inapplicable code path | Binary and activation conditions |
| Bot writes Git but Argo CD stays old | Wrong branch/path/revision or another override | Write-back diff and desired render |
| Forbidden error after namespace change | RoleBinding or permission scope mismatch | Controller identity and RBAC |

Registry or Git authentication errors can also surface after an upgrade due to changes in credential sources or Secret read permissions. Do not attribute every post-upgrade failure to semver selection; check which layer actually failed.

For strategies, current names and legacy aliases must be checked in the exact release. Do not guess that a new name will be understood by an older binary, nor assume every legacy alias is kept forever.

## 15. Reporting compatibility results by evidence level

A report can be written as:

~~~text
Reference release:
  Image Updater: <chosen release>
  CRD source: <tag or commit>
  Argo CD: <actual running version>
  Kubernetes: <actual running version>

Configuration:
  mode: direct CR or annotations bridge
  namespace: <Application/CR namespace>
  watch scope: <verified scope>
  write-back: <method and target>

Checks:
  schema validation: PASS/FAIL
  live readback: PASS/FAIL
  controller observation: PASS/FAIL
  Application selection: PASS/FAIL
  registry candidate selection: PASS/FAIL
  write-back: PASS/FAIL
  desired render: PASS/FAIL
  deployment/runtime: PASS/FAIL/NOT_RUN

Unconfirmed:
  <unverified features or combinations>
~~~

Do not write “fully compatible” if you only ran a dry-run on one CR. A successful test with a single Helm source also does not automatically prove multi-source, plugins, PR mode, and every credential type work.

When placing configurations into a shared repository, record the target release alongside usage notes or in the appropriate deployment record. Examples must be specific enough for future readers to know which schema to check.

This lesson meets its goal when you can identify the effective configuration source, cross-check it against the running binary and CRD, and prove an image update flows through the right selector, mapping, and write-back. Choosing the right declaration generation is the starting point; live data and controller behavior are the final proof for that configuration.

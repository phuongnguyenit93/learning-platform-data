# Dedicated Role and Scope of Argo CD Image Updater

Argo CD Image Updater adds one specific task to the delivery flow: finding an image that matches the declared policy and recording that choice so Argo CD can use it. It is useful when a registry continuously receives new versions while deployment configuration still needs a controlled image update mechanism.

To understand the tool accurately, separate three questions:

1. Which image should become the next deployment candidate?
2. Where must the desired state be updated to represent that choice?
3. Who brings the desired state into the cluster and verifies that the application works?

Image Updater mainly handles the first two questions. Argo CD performs reconciliation and synchronization according to the Application configuration; Kubernetes and operational observability steps continue to handle the final question.

## 1. The gap between “image built” and “desired state changed”

Suppose a Deployment is using:

~~~yaml
containers:
  - name: catalog
    image: registry.example.com/team/catalog:1.4.1
~~~

CI builds and pushes `1.4.2` to the registry. In Git, the configuration is still `1.4.1`.

Without a component that updates the desired state, Argo CD may continue confirming the application as Synced against the old configuration. A new tag in the registry does not automatically change the image line in the repository.

There are several ways to bridge this gap:

- An operator edits the image in Git.
- CI creates a commit or pull request updating the newly built image.
- An automated tool checks the registry and updates the configuration according to policy.
- A promotion workflow takes an approved artifact and moves it to the next environment.

Argo CD Image Updater belongs to the third group. It is not a mandatory component for using Argo CD. If CI already updates the image properly, you may not need another automation tool writing to the same field.

The [Argo CD CI documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/) describes updating configuration in Git after building an image. Image Updater is one option for automating image selection and write-back; the decision to use it must fit how the organization manages artifacts and reviews.

## 2. Which components are involved?

~~~mermaid
flowchart LR
    A[CI builds and tests] --> B[Container registry]
    B --> C[Image Updater reads candidates]
    D[Update policy] --> C
    C --> E{How the choice is recorded}
    E --> F[Git write-back]
    E --> G[Application parameters]
    F --> H[Argo CD renders and compares]
    G --> H
    H --> I[Sync per policy]
    I --> J[Kubernetes runs workload]
    J --> K[Health and runtime checks]
~~~

Responsibility breakdown table:

| Component | Primary responsibility in the example | Typical evidence |
|---|---|---|
| CI | Build, test, produce, and publish artifact | Build record, digest, test results |
| Registry | Store images, tags, manifests, and metadata | Image reference, tag, digest |
| Image Updater | Select candidate per config and write back | Controller status, commit, or parameter change |
| Git and review process | Store desired state and decide change approval | Commit, PR, approval, branch policy |
| Argo CD | Render, compare, and sync resources | Revision, diff, operation, health |
| Kubernetes | Create Pods, pull images, run controllers | Deployment, ReplicaSet, Pod, events |
| Application observability | Confirm the service works properly | Successful requests, metrics, SLOs |

The name “Image Updater” can easily create the impression that it directly replaces the image of every Pod in the cluster. The core model to remember is that it updates the input to the deployment process managed by Argo CD. It does not replace the Deployment controller or kubelet.

## 3. Version scope: v1.x differs significantly from v0.x guides

The project underwent a major change in version 1.0: the modern line uses the `ImageUpdater` custom resource, whereas many older guides configure it primarily with annotations on the Application.

The [official overview](https://argocd-image-updater.readthedocs.io/en/stable/) distinguishes v1.x documentation using the CRD from legacy v0.x documentation. Therefore, before copying an example, you need to know:

- The Image Updater controller version.
- The installed CRD version.
- The compatible Argo CD version.
- The configuration documentation for the matching version line.
- Your organization's current configuration management mechanism.

Having “Argo CD” in the name does not mean the Image Updater controller and Argo CD share the same version or release cycle.

### 3.1. Example to recognize the CRD model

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

This is a structural example for reading comprehension, not sufficient information for safe deployment. Strategy selection, write-back, mapping, and credential sections will determine actual behavior.

In the current model, the CR's namespace is the namespace where Applications are looked up, not the namespace running the application's Pods. Do not add `spec.namespace` from another example: current documentation has removed that field. Checking the schema installed in the cluster helps avoid confusion across API versions.

### 3.2. Checking the capabilities of the system in use

Reference read-only commands:

~~~bash
argocd-image-updater version

kubectl get crd imageupdaters.argocd-image-updater.argoproj.io

kubectl explain imageupdater.spec --recursive
~~~

The first command reads the version of the binary being invoked, which is not necessarily the binary inside the controller Pod. Cross-check the controller workload's image and deployed release when you need to determine the actual running version.

If the cluster does not have the CRD, do not conclude that the v0.x controller is broken. The system may be using a legacy configuration model. When upgrading, follow the [project's migration guide](https://argocd-image-updater.readthedocs.io/en/stable/configuration/migration/) rather than mixing annotations, CRD fields, and defaults from multiple versions.

## 4. What does Image Updater actually do during a check cycle?

A cycle can be broken down into these steps:

1. Read the configuration that selects Applications and images.
2. Identify which applications fall within the management scope.
3. Identify the current image and updatable inputs.
4. Query the registry to find candidates.
5. Apply strategy, version constraints, tag filters, and platform filters.
6. Record the change using the chosen write-back method.
7. Record the result or error for continued reconciliation.

The [Updating images documentation](https://argocd-image-updater.readthedocs.io/en/stable/basics/update/) describes the control loop based on the `ImageUpdater` CR and registry querying. It also shows that an image is not identified by a short name alone: the registry and repository path are essential parts of its identity.

In operations, these should be viewed as multiple conditions that can fail independently. For example:

~~~text
New tag found
  ≠ tag allowed by policy
  ≠ Git write succeeded
  ≠ Argo CD read the new commit
  ≠ sync succeeded
  ≠ Pod runs the new image
  ≠ service meets requirements
~~~

A controller with no registry connection errors can still update nothing because there is no valid candidate. Conversely, it can write to Git successfully while Argo CD is waiting for a manual sync.

## 5. “Latest” is a policy, not a single concept

Given these tags:

~~~text
1.4.1
1.4.3
1.5.0
1.4.4-rc.1
latest
build-820
~~~

There is no single “latest” answer that is right for every environment. One team wants the newest patch in the 1.4 branch; another wants the most recent build; a production environment may only accept a digest that has passed staging.

Common selection types:

| Strategy | Selection basis | Questions to clarify |
|---|---|---|
| `semver` | Semantic version ordering and constraints | Which patch, minor, major, or prereleases are allowed? |
| `newest-build` | Build timestamp metadata | Is the build time reliable and aligned with the workflow? |
| `digest` | Digest of a tracked tag | Are you intentionally tracking a mutable tag? |
| `alphabetical` | Tag name ordering | Does the naming convention guarantee the desired order? |

The [update strategies documentation](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/) describes these mechanisms; newer versions may also add other strategies. Do not use legacy names like `latest` or `name` from an old guide without checking the current version and strategy names.

At the role level, the key point is: Image Updater enforces the criteria you declare. It does not inherently know which versions have been approved by the business.

### 5.1. Decision example for the 1.4 branch

Learning policy:

~~~text
Image: registry.example.com/team/catalog
Current version: 1.4.1
Only accept stable releases in 1.4.x
Do not accept prereleases
~~~

Under that policy:

| Tag | Expected conclusion |
|---|---|
| `1.4.1` | Current state |
| `1.4.3` | Suitable candidate |
| `1.5.0` | Out of scope |
| `1.4.4-rc.1` | Does not match the stable release rule |
| `latest` | Does not represent a version under the rules above |
| `build-820` | Does not match the selected format |

This table is the design requirement for the example. When configuring the tool, you must verify that the actual constraints and filters produce this exact outcome.

An increasing version number does not guarantee application compatibility. A patch can still cause a regression; semver is a release convention, not a runtime check.

## 6. Write-back determines where changes are stored

Image Updater needs a place to record the selected image. The two main methods are `argocd` and `git`.

### 6.1. Writing directly to Application parameters

The `argocd` method updates the source/parameter configuration of an existing Application. The method name does not mean it directly modifies the Deployment in the target cluster.

In the current CRD model, the [write-back documentation](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/#argocd-write-back-method) describes modifying the Application via the Kubernetes API. Do not carry over credential and API invocation assumptions from an older version to a newer one.

What needs to be evaluated is the durability of the change. If the Application is recreated from Git or another controller reapplies the old configuration, the updated parameter can be lost or overwritten.

Example:

~~~text
Application in Git:
  image.tag = 1.4.1

Image Updater modifies Application in cluster:
  image.tag = 1.4.3

Controller managing Application reapplies Git:
  image.tag may revert to 1.4.1
~~~

That is a conflict over write ownership of the desired state. You must identify which component owns the field being updated, rather than just increasing reconciliation frequency so the two sides overwrite each other faster.

### 6.2. Writing changes to Git

The `git` method creates a change in the repository. The write target can be a parameter file for Argo CD or a Helm/Kustomize configuration, depending on the version and write-back target configuration.

Do not assume it always edits `deployment.yaml` directly or always changes the `values.yaml` you are looking at. Inspect the file that actually changes and the rendered manifests.

A Git-based design generally helps:

- Keep a history of selected images.
- Trace the person or bot that created the change.
- Run PR checks if the write-back flow uses review.
- Recreate the desired state when reinstalling the Application.
- Revert cleanly at the exact place where the image is represented.

These are benefits of storing desired state in Git; they only have value if Argo CD actually reads the updated repository, branch, and file.

A commit to the `image-bot` branch does not automatically affect an Application tracking `main`. For an Application pinned to an old commit, pushing more commits to the same repository also does not automatically change `targetRevision`.

### 6.3. A Git commit does not equate to having been reviewed

There are two different models:

~~~text
Bot pushes directly to the deployment branch
  → Argo CD can read the change immediately

Bot creates a branch and pull request
  → checks and review
  → merge into the deployment branch
  → Argo CD reads the change
~~~

Current documentation describes a Git pull request mode, but you need to verify the features, provider support, and CRD of the version in use before configuring it. If suitable native support is unavailable, you can arrange an external PR creation system. Do not call every Git write-back “reviewed”.

If branch protection requires a PR, grant the bot permissions that fit that workflow; do not disable branch protection by default just to make a direct push succeed.

## 7. What Image Updater does not replace

### 7.1. CI builds and artifact testing

Image Updater is not a pipeline that compiles source code, runs unit tests, and builds containers for every commit. It typically works with images that already exist in the registry.

If CI pushes both untested images and approved images into the same set of tags that the updater tracks, the “newer” selection may include unwanted artifacts. Repository/tag promotion design must clearly express the allowed state.

### 7.2. Change approval processes

A bot picking a syntactically valid tag does not prove the change has been approved by the business owner or operations team. If the organization requires approval, that gate must be represented in Git, promotion, or deployment controls.

Automation does not have to mean automatically pushing every new image to production. You can allow dev to update automatically within a narrow scope, while production only receives artifacts that have passed through staging.

### 7.3. Argo CD sync and Kubernetes rollout

Image Updater does not replace Argo CD sync policies, sync windows, deployment permissions, or apply mechanisms. Nor does it perform kubelet's Pod scheduling and image pulling work.

When automated sync is disabled, write-back can still cause the desired state to change. The Application may need a manual sync before the workload changes images.

When automated sync is enabled, that still does not guarantee an update will succeed: there can be manifest, admission, quota, registry, or application errors.

### 7.4. Managing all dependencies

Image version, chart version, and application version are different axes. Changing an image tag in values does not mean the chart has been upgraded. Changing a chart version does not necessarily change the image if the chart pins a fixed tag or is overridden.

Image Updater should not be understood as a general-purpose bot that automatically upgrades Kubernetes, CRDs, database schemas, chart dependencies, and all application libraries.

### 7.5. Supply chain security and application correctness

You should not infer that “image selected by updater” equals “safe image”. Scanning, provenance checks, signature verification, admission policies, and runtime testing serve different purposes.

Some current versions support image signature verification when configured. The [images documentation](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#image-signature-verification) describes this capability. Availability does not mean every default installation has verification enabled or has configured the right trust policy.

A valid signature also does not by itself prove the image has no vulnerabilities or will not cause business logic errors.

## 8. Application scope and mapping paths must be clear

According to the [Application configuration documentation](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/), the current CR selects Applications in its own namespace through criteria such as name or labels. Only Applications meeting support requirements fall within the update scope.

This leads to three layers of mapping:

~~~text
ImageUpdater
  → Which Application is selected?
  → Which image inside the Application?
  → Which parameter actually produces the image in the manifest?
~~~

An error at any layer can result in no changes or changing the wrong scope.

### 8.1. Application namespace differs from workload namespace

Example:

~~~text
ImageUpdater: argocd/catalog-dev-updater
Application: argocd/catalog-dev
Deployment: catalog-dev/catalog
~~~

The first two objects share the control plane namespace. The Deployment resides in the target namespace.

Do not move ImageUpdater to `catalog-dev` just because Pods run there, unless your Application and management architecture are also properly placed within that namespace scope.

### 8.2. Image alias is not necessarily the container name

An alias is the logical configuration key for an image in the updater. Do not treat the alias as identical to the container name, Helm parameter, or registry repository in every case.

Example:

~~~text
alias: catalog
container name: web
registry repository: registry.example.com/team/catalog
Helm repository parameter: workload.image.repository
Helm tag parameter: workload.image.tag
~~~

Different values can still be valid as long as the mapping is correct.

### 8.3. Renderer support depends on version

Current documentation lists Helm, Kustomize, and Config Management Plugins with their respective integration approaches. Do not apply the limitation from older versions that only Helm/Kustomize exist for all versions.

Even when a renderer is supported, the updater still needs a controllable input. For Helm, the chart must actually use the corresponding image parameters. For a plugin, you need to understand which environment variables or configuration files the plugin reads from.

A plain YAML file with a hardcoded image string does not automatically become an updatable template just by adding an alias.

## 9. Narrow configuration example for a dev Application

Example goal:

~~~text
Select only Application catalog-dev.
Track only image registry.example.com/team/catalog.
Select stable releases in the 1.4 branch.
Write changes to the lab Git repo.
Let Argo CD handle deployment.
~~~

This is an example for reading comprehension and hands-on practice in an isolated environment. The `example.com` URLs are placeholders; no real registry or repository is included.

Assumptions for Application `catalog-dev`:

- Located in namespace `argocd`.
- Uses a Helm chart hosted in a lab Git repository.
- Tracks branch `main`.
- Chart uses `image.repository` and `image.tag`.
- Current image already appears in the manifest/application status.
- Updater Git and registry credentials have been granted with proper scope.
- Controller and CRD are compatible with the structure below.

### 9.1. Chart inputs

Illustrative values:

~~~yaml
image:
  repository: registry.example.com/team/catalog
  tag: "1.4.1"
~~~

The template snippet must actually use them:

~~~yaml
containers:
  - name: catalog
    image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
~~~

If the chart instead reads `workload.image.tag`, the mapping in the updater must change accordingly. Checking the rendered output is more important than merely seeing a key named `image.tag` in values.

### 9.2. Illustrative ImageUpdater CR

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

These constraints are declared intentionally:

- The exact Application name avoids accidentally selecting production.
- The constraint expresses the allowed version branch.
- The tag filter represents the lab's stable release format.
- The Helm mapping specifies the two parameters to control.
- Write-back is declared as Git to avoid relying on unnoticed defaults.

Per the [Image Updater Helm mapping documentation](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#specifying-helm-parameter-names), you must declare the exact parameter names when the chart does not use the expected structure. Do not change the tag in config while overlooking a higher-priority values/parameter override that keeps the rendered output old.

This CR does not yet declare PR mode or choose a separate write-back target for values. With the default Git mechanism in the corresponding supported line, you may see a `.argocd-source-catalog-dev.yaml` file created or updated. It can contain overrides that Argo CD uses even though the original values file still keeps the old tag. You must read the actual commit to know what changed.

### 9.3. Meaning of the result, not just CR apply status

The API server accepting the CR only confirms one configuration layer. To prove the flow works, check further:

~~~text
Valid CR
  → selects exactly 1 Application
  → identifies the right image
  → candidate matches policy
  → write-back succeeds
  → renders the new image
  → Argo CD compares the right revision
  → sync is permitted and completes
  → runtime meets conditions
~~~

If your goal is solely to learn the updater's role, you can keep automated sync off and stop at observing the desired diff. This cleanly separates source updates from workload deployment.

Do not create the CR in a real environment until you know where write-back will write and what permissions the bot has. Applying a CR is an action that activates a controller capable of writing changes, not just storing a passive description.

## 10. Tags, digests, and what actually makes a workload change

A tag is a reference name in a registry; a digest identifies content via content addressing. With mutable tags, the same tag string can point to different content at different times.

[Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) explains referencing images by tag or digest and image pull policy behavior. In an update flow, distinguish:

| Scenario | Does the desired manifest necessarily change? |
|---|---|
| Tag `1.4.3` exists, but manifest still has `1.4.1` | No |
| Tag `latest` is overwritten, manifest still has string `latest` | No |
| Desired image changes from `1.4.1` to `1.4.3` | Yes |
| Desired image changes from digest A to digest B | Yes |

`imagePullPolicy: Always` does not by itself trigger a periodic rollout for running Pods. It affects image pulling/resolution when a container starts under Kubernetes mechanics, rather than replacing a desired state update.

With a digest-based strategy, the goal can be to write a different image reference when the content of a tracked tag changes. That helps represent content changes as observable desired state, though renderer and write-back configuration must still be right.

A digest also does not prove an artifact is safe. It helps identify content; trust and quality decisions still require other evidence.

For multi-architecture images, the image index digest and the manifest digest for a single platform can differ. When verifying runtime, do not draw wrong conclusions just because every image ID field does not identically match a digest string at another layer; you must understand which object the registry and runtime are representing.

## 11. Permissions and credentials belong to different domains

A configuration typically involves at least three permission paths:

| Permission path | Task to perform | Should not be confused with |
|---|---|---|
| Registry read | List tags, read appropriate manifests/metadata | CI's image push permission |
| Kubernetes/control plane | Read Applications, manage updater data, write per method | Permission to act on all workloads in all clusters |
| Git or SCM write | Push commits, create branches/PRs if configured | Argo CD's read-only repository credential |
| Runtime image pull | Kubelet reads images when running workloads | Updater's separate registry credential |

The [Image Updater authentication documentation](https://argocd-image-updater.readthedocs.io/en/stable/basics/authentication/) describes the ServiceAccount and registry credential sources. Default configuration and Secret read scope must be checked on the actual installation.

Operational checks derived from this table:

- Updater reading the registry does not prove nodes can pull the image.
- Argo CD cloning Git does not prove the bot can push commits.
- The bot pushing a branch does not prove it is allowed to merge into the deployment branch.
- A Secret existing in the target cluster is not automatically present where the updater runs.

Credentials should match the assigned task. A registry reader does not need permission to delete repositories; a bot writing to one config repo does not need administrative rights over all repositories.

In multi-team systems, narrow Application selection and narrow RBAC are two complementary layers. A name pattern in the CR expresses intent; API permissions represent the actual enforcement boundary. Do not treat a selector as a substitute for RBAC.

## 12. Who gets the final write to the image?

A system easily runs into conflicts when multiple actors update the desired image concurrently:

~~~text
CI writes a new tag into values
Image Updater writes a different override
ApplicationSet recreates the Application from template
Operator edits the Application via CLI
~~~

There is no universal precedence order resolving every combination of these. You must examine each write location, renderer, and managing controller.

Example of a subtle bug:

~~~text
values-prod.yaml:
  tag = 1.4.1

.argocd-source-catalog-prod.yaml:
  override tag = 1.4.3

Operator reverts values to 1.4.0.
Rendered output may still use override 1.4.3.
~~~

The lesson is not to always forbid overrides, but to know where the effective desired state lives.

A useful design rule is to choose one clear owner for each field in each environment:

| Environment | Suggested image owner in an illustrative model |
|---|---|
| Dev | Image Updater within allowed scope |
| Staging | PR promotion or a separately configured updater |
| Production | Promotion of an approved artifact |

This is an example of organizing work, not a tool default. Another organization might automate production, yet still must explicitly represent approval policies and write permissions.

### 12.1. ApplicationSet and App of Apps

When an Application is output by an ApplicationSet or managed by a parent Application from Git, updating the child Application directly can compete with the source controller.

Git write-back is usually a better fit if changes need to persist in a reproducible desired state. Still, it must write to the exact repository/path that the workflow actually reads. Writing to somewhere “in Git” that is outside the rendering path will not resolve the conflict.

Do not use two ImageUpdater CRs managing the same image of the same Application without understanding how they coordinate. Each controller can have valid intent on its own yet produce a hard-to-explain chain of changes.

## 13. Observing and diagnosing along responsibility boundaries

Read commands for the CRD model:

~~~bash
kubectl -n argocd get imageupdaters

kubectl -n argocd get imageupdater catalog-dev-updater -o yaml

kubectl -n argocd get application catalog-dev -o yaml
~~~

Check the logs of the Image Updater controller workload by the actual name and labels in your installation, then inspect Argo CD in the next step. Do not assume Deployment names or labels are identical across all charts.

Questions to check in order:

| Question | Evidence to look for |
|---|---|
| Has the controller seen the CR? | Image Updater status and logs |
| Did it select the right Application? | Namespace, name/labels, matched application count |
| Did it recognize the image? | Full image name, application status, mapping |
| Are there valid candidates? | Tags, constraints, filters, platforms, registry response |
| Was the change written? | Commit/diff or Application parameters |
| Has Argo CD read it? | Compared revision and desired manifests |
| Has it synced? | Operation, sync status, apply errors |
| Has the workload changed? | Deployment template, ReplicaSet, Pod |
| Is the service running properly? | Runtime checks and application signals |

An updater's `Ready` status cannot serve as substitute evidence for the application's `Healthy` status, and `Healthy` itself must be understood within the scope of existing health checks.

### 13.1. Having no candidates is not necessarily an error

If all new tags are outside the 1.4 branch, not updating is the correct outcome. Reporting must distinguish “no candidates” from “cannot read registry”.

Conversely, a matched Application count of 0 can be a configuration error even though the controller continues running normally.

### 13.2. Git write succeeded, but workload is still old

Check the branch written to, the revision the Application tracks, the file Argo CD reads, override sources, refresh state, and sync policy. Do not start by deleting Pods: that does not fix a desired state pointing to the wrong place.

### 13.3. New image applied, but Pod is not running

Shift focus to pull permissions in the target cluster, platform, image existence, admission, scheduling, and application errors. This may be a failure past the write-back boundary; do not equate all deployment failures with tag selection errors.

### 13.4. Check interval and webhooks are two different systems

The updater has its own registry polling mechanism. A registry webhook to the updater, if supported by the version in use and configured, is not a Git webhook to Argo CD.

The [Image Updater webhook documentation](https://argocd-image-updater.readthedocs.io/en/stable/configuration/webhook/) describes a separate event ingestion path. Even when an event helps the updater detect an image sooner, write-back and Argo CD change detection still need to work.

## 14. Practice defining roles before automating

You can start with an exercise that does not let the bot write to production.

### 14.1. Build an update contract table

Fill it in with details from a lab application:

| Item | Sample answer |
|---|---|
| Application | `catalog-dev` |
| Application namespace | `argocd` |
| Workload namespace | `catalog-dev` |
| Image repository | `registry.example.com/team/catalog` |
| Current version | `1.4.1` |
| Allowed scope | Stable 1.4.x |
| Write-back destination | Lab Git repo, designated branch |
| Image field owner | A single bot in the lab |
| Sync mode | Manual on first learning run |
| Success criteria | Correct selection, correct write, correct render |
| Deployment success criteria | Separate sync and runtime evidence |

If you cannot yet answer where write-back goes or who manages the Application, you should not enable automatic writes.

### 14.2. Test registry reading and candidate selection separately

The binary has a test command to check the registry and image selection behavior:

~~~bash
argocd-image-updater test --help

argocd-image-updater test registry.example.com/team/catalog
~~~

Replace the placeholder with your lab image and configure appropriate credentials. The test command may require registry access; if using a Kubernetes Secret, it may require Kubernetes connectivity.

According to the [project's testing guide](https://argocd-image-updater.readthedocs.io/en/stable/install/testing/), this step can run without modifying the Application. However, the basic command above does not automatically apply the entire CR policy. Match binary options and configuration with the strategy/constraints when testing a specific decision.

A registry test result does not prove Git write-back or Argo CD sync will succeed.

### 14.3. Test the write-back flow in the lab

Once a compatible controller/CRD and scoped credentials are in place:

1. Prepare the Application with a known initial image.
2. Select only the lab Application.
3. Keep automated sync disabled to separate the two stages.
4. Produce a new candidate tag using the lab build flow.
5. Observe the updater decision and write-back change.
6. Render the modified configuration and inspect the full image reference.
7. Confirm the Application shows the expected desired diff.
8. Review and then manually sync if the exercise goal includes deployment.
9. Check Pods and runtime after sync.

Record the result across three separate lines:

~~~text
IMAGE_SELECTION=<candidate and reason>
WRITE_BACK=<commit or parameter change>
DEPLOYMENT=<not synced / sync failed / runtime verified>
~~~

This recording style avoids a generic “update succeeded” report where no one knows which step succeeded.

## 15. Rollback must account for the automation still writing images

Suppose the updater selected `1.4.3`, and then the application experienced errors. The operator wants to revert to `1.4.1`.

If policy still treats `1.4.3` as an allowed candidate and the updater still has write access, it can propose or rewrite the very image you are trying to leave behind. A Git revert alone does not necessarily prevent the next selection cycle.

A procedure must address these questions:

- Who is writing the desired image?
- Within what scope must new proposals be temporarily halted?
- Has the faulty version been excluded from the candidate set?
- In which file/override must the rollback value be written?
- Does the current sync policy permit the intended action?
- How do you confirm runtime has returned to the desired artifact?

Example sequence in a Git-based model:

~~~text
Isolate the writing actor
  → prevent unintended updates using a supported mechanism
  → locate and fix the effective desired state to the good artifact
  → exclude the faulty candidate from policy if needed
  → review and sync per process
  → verify runtime
  → restore automation once policy is appropriate
~~~

This is an operational framework, not a universal pause command applicable to every version.

Disabling Argo CD automated sync does not automatically stop a Git-writing bot. Conversely, stopping the updater does not cancel an Argo CD operation already in progress. Both components must be controlled within their respective scopes of work.

Do not automatically delete old tags or artifacts to “clean up a rollback”. Keeping redeployable artifacts must be coordinated with registry retention and recovery requirements.

## 16. When should you use it, and when don't you need to add it yet?

| Situation | Assessment |
|---|---|
| Dev needs to track new patches of an existing image | Suitable to try with narrow scope |
| Multiple Applications repeat the same registry check rules | Can reduce manual work |
| CI already opens accurate PRs for newly built images | Consider keeping a single write stream |
| Production only accepts promoted digests | Updater must integrate proper gates; do not default to tracking new tags |
| Workloads not managed by Argo CD | Outside the tool's main target |
| Renderer hardcodes images with no suitable mapping | Fix the input contract or choose another approach |
| Write permissions and rollback are still unclear | Finalize design before expanding |
| Need canary or percentage traffic splitting | Need appropriate rollout/traffic mechanisms at the deployment stage |

There is no need to add an updater just because the system uses Argo CD. Its value lies in a specific need: automatically selecting images within an allowed scope and recording that selection through a controllable path.

Before scaling from one lab Application to an entire team, you must prove four things: selecting the right target, selecting the right artifact, writing to the right place, and preserving the boundary with the deployment process. When those four things are clear, Image Updater becomes a component with well-defined accountability in the GitOps flow rather than an unpredictable autonomous actor.

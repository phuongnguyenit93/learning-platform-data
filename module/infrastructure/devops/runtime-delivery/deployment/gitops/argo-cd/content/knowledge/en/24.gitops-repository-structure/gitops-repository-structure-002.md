# Organizing Paths by Application, Environment, or Cluster

In a GitOps repository, paths do more than help locate files. They often become inputs to `Application.spec.source.path`, ApplicationSet generation rules, CI checks, and review workflows. A single directory tree change can alter the set of Applications or resources deployed.

The three common organizational axes are application, environment, and cluster. Choose the primary axis based on how teams modify and operate the system, then clearly define which paths are rendered, which Application owns the output, and which destination receives it.

This lesson compares the three approaches, builds a hybrid structure with Kustomize, and covers how to validate, automate, and migrate paths while preserving desired state.

## 1. Start with the Deployment Mapping, Not Just the Directory Tree

For a Git source, a deployment requires at least:

~~~text
Repository + revision + path + rendering tool/parameters
    → desired manifests
    → responsible Application
    → target cluster + namespace
~~~

Example:

| Application | Git path | Destination | Namespace |
|---|---|---|---|
| `payments-dev` | `apps/payments/overlays/dev` | Cluster dev | `payments-dev` |
| `payments-prod-eu` | `apps/payments/overlays/prod` | Cluster prod-eu | `payments` |
| `payments-prod-us` | `apps/payments/overlays/prod` | Cluster prod-us | `payments` |

Two Applications can use the same path if they deploy to two appropriate targets. Conversely, two different paths can render the same resource and cause contention if two Applications apply to the same target.

Five questions need answers:

1. Which path is a reusable source and which path is the final render target?
2. Who owns the content and reviews changes at that path?
3. Which environments/clusters do changes there affect?
4. Where do Application names and destinations come from?
5. When a path disappears, becomes empty, or is renamed, what will the controller do?

A folder named `prod` does not by itself make configuration production. The Application's destination, cluster registration, and active policies determine where it deploys. [Application specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 2. Choose the Primary Axis by Unit of Change

| Primary axis | Easy-to-answer question | Fits when | Common costs |
|---|---|---|---|
| Application | "Where is all of payments' configuration?" | App teams manage service lifecycle across environments | Auditing a single environment requires traversing many apps |
| Environment | "What is running in production?" | Environment promotion and review are the main coordination unit | Config for the same app is easily duplicated across environments |
| Cluster | "Which components does this cluster need?" | Platform manages bootstrap, addons, and cluster differences | Many clusters easily repeat the same app configuration |
| Governed hybrid | "Where are shared sources, environment policy, and target exceptions?" | Both application changes and significant infrastructure differences exist | Must explicitly manage dependencies and override order |

Do not use the fewest number of folders as the sole criterion. A shallow structure where every change touches hundreds of targets can be harder to operate than a structure with a few clear layers.

Nor do all resource types have to follow the exact same axis. Business applications can be organized by application; cluster addons can be organized by cluster; bootstrap Applications/AppProjects can have a dedicated platform area.

## 3. Organizing by Application

Example:

~~~text
gitops/
├── apps/
│   ├── payments/
│   │   ├── base/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── kustomization.yaml
│   │   └── overlays/
│   │       ├── dev/
│   │       ├── staging/
│   │       └── prod/
│   └── catalog/
│       ├── base/
│       └── overlays/
│           ├── dev/
│           └── prod/
└── argocd/
    └── applications/
~~~

Applications point to the final overlay, such as `apps/payments/overlays/prod`. Do not by default create an extra Application deploying `base` to the same target.

### Strengths

- The payments team sees its base and variants in one area.
- API changes, probes, resource requests, and service configuration are easy to review together.
- A single production overlay can serve multiple clusters if they share the same configuration.
- Adding a new service following the same pattern is predictable.

### Points to Control

- Changing `base` can affect every overlay that references it.
- A PR editing only `apps/payments/base` can affect production without touching any path containing `prod`.
- Differences across multiple production clusters can turn the `prod` overlay into a confusing mix of conditionals.
- Reporting "all apps in staging" requires an inventory or querying Applications rather than inspecting a single folder.

### When to Add a Cluster Layer?

If two production clusters differ only in destination, there is no need to create two copies of the manifests. If they differ in storage class, network annotations, or required topology, you can add a cluster-specific layer while keeping shared parts at the app/environment level.

Do not put the cluster ID into resource names just to make them look different when the resources already reside in separate clusters. Changing `metadata.name` can be a lifecycle change, not just a display label.

## 4. Organizing by Environment

Example:

~~~text
gitops/
├── environments/
│   ├── dev/
│   │   ├── payments/
│   │   ├── catalog/
│   │   └── reporting/
│   ├── staging/
│   │   ├── payments/
│   │   └── catalog/
│   └── prod/
│       ├── payments/
│       ├── catalog/
│       └── reporting/
├── components/
│   ├── payments/
│   └── catalog/
└── argocd/
    └── applications/
~~~

`components` here is just a repository naming convention. It does not automatically turn every folder into a Kustomize Component; if using the actual `Component` kind, it must have the proper definition.

### Strengths

- Production managers can easily inventory the environment's configuration.
- Promotion can be represented by explicit changes in a single environment area.
- Environment reviews and policy checks are easy to organize.
- Services can stay on different releases between dev and prod.

### Points to Control

- If entire manifests are copied into every environment, copies easily drift over time.
- "Copying dev to prod" can carry over inappropriate domains, credential references, replica counts, or debug flags.
- Multiple clusters in the same environment still need explicit destination mappings.
- A large environment folder is not automatically an appropriate sync unit for every service.

Promotion should transfer the exact artifact identifiers and approved settings, not blindly sync every file regardless of meaning. A change increasing production replicas does not necessarily accompany a new code version.

### Directories and Branches Are Two Separate Decisions

You can organize `environments/dev` and `environments/prod` on the same branch or choose a different revision strategy. Do not conclude "different environments must be different branches."

If using per-environment branches, additional process is needed to keep layout, dependencies, and commit history consistent. If using per-environment paths on the same branch, you must evaluate shared bases and review permissions because one commit can affect multiple environments.

## 5. Organizing by Cluster

Example:

~~~text
gitops/
├── clusters/
│   ├── dev-eu-1/
│   │   ├── platform/
│   │   │   ├── ingress/
│   │   │   └── monitoring/
│   │   └── apps/
│   │       ├── payments/
│   │       └── catalog/
│   ├── prod-eu-1/
│   │   ├── platform/
│   │   └── apps/
│   │       ├── payments/
│   │       └── catalog/
│   └── prod-us-1/
│       ├── platform/
│       └── apps/
│           └── payments/
├── library/
│   ├── platform/
│   └── apps/
└── argocd/
~~~

### Strengths

- Shows the desired components of a single cluster.
- Suits bootstrap, addons, topology, and infrastructure differences.
- Easy to tie certain per-cluster inventory/offboarding workflows.
- Can selectively roll out per cluster via changes in individual leaves.

### Points to Control

- Copying applications into multiple clusters causes duplication.
- Finding everywhere payments runs requires an inventory or query.
- Renaming a cluster can change both paths and Application names if a generator derives names from paths.
- Storing all manifests under a cluster tree does not mean a single Application should scan the entire tree.

A Cluster ID should be a stable identifier, not a personal kubeconfig context or a changeable IP address. It requires a reviewed mapping from ID to cluster registration/destination.

When offboarding, deleting a folder can stop a Git generator from generating an Application. If policy permits deletion, this is a lifecycle operation that can delete the Application and related resources. Do not treat `git rm clusters/prod-eu-1` as pure file cleanup.

## 6. Hybrid Structure: Bounded Reuse, Explicit Deployment Leaves

A hybrid structure may have three layers:

~~~text
apps/<app>/base
    → environments/<environment>/<app>
    → clusters/<cluster-id>/<app>
~~~

Not every application needs all three layers. Only add the cluster layer when there is cluster-specific information or when you want that leaf to serve as a deployment control point.

Full example:

~~~text
gitops/
├── apps/
│   └── payments/
│       └── base/
│           ├── configmap.yaml
│           └── kustomization.yaml
├── environments/
│   ├── dev/
│   │   └── payments/
│   │       └── kustomization.yaml
│   └── prod/
│       └── payments/
│           └── kustomization.yaml
├── clusters/
│   ├── prod-eu-1/
│   │   └── payments/
│   │       └── kustomization.yaml
│   └── prod-us-1/
│       └── payments/
│           └── kustomization.yaml
└── argocd/
    ├── projects/
    ├── applications/
    └── applicationsets/
~~~

Responsibility rules:

| Area | Should contain | Should not turn into |
|---|---|---|
| `apps/payments/base` | Reusable application resources and defaults | A hiding place for single-cluster exceptions |
| `environments/prod/payments` | Environment policy/release settings | A full copy disconnected from base |
| `clusters/prod-eu-1/payments` | Target-specific adjustments | An accidental independent copy of app source |
| `argocd` | Governed Applications, ApplicationSets, AppProjects | A folder mixed into workload Application scans |
| Secret system | Real credentials via an appropriate mechanism | Plaintext tokens across every overlay |

Dependency diagram:

~~~mermaid
flowchart TD
    B["apps/payments/base"] --> D["environments/dev/payments"]
    B --> P["environments/prod/payments"]
    P --> E["clusters/prod-eu-1/payments"]
    P --> U["clusters/prod-us-1/payments"]
    D --> AD["Application payments-dev"]
    E --> AE["Application payments-prod-eu-1"]
    U --> AU["Application payments-prod-us-1"]
~~~

The arrows represent reuse for rendering. They do not establish a sync order between Applications. Deployment ordering is a separate decision.

## 7. Renderable Kustomize Example to Understand the Layers

The example uses a ConfigMap to focus on paths, namespaces, and data overrides; no images or runtime workloads are needed to test the structure. Do not put real secret values in ConfigMaps.

### 7.1. Shared Base

`apps/payments/base/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payments-settings
  labels:
    app.kubernetes.io/name: payments
data:
  release: "release-one"
  featureMode: "standard"
  logLevel: "info"
~~~

`apps/payments/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
~~~

The base does not attach a specific namespace or target. It is a reusable source, not a deployment by itself.

### 7.2. Dev Environment

`environments/dev/payments/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments-dev
resources:
  - ../../../apps/payments/base
patches:
  - target:
      group: ""
      version: v1
      kind: ConfigMap
      name: payments-settings
    patch: |-
      apiVersion: v1
      kind: ConfigMap
      metadata:
        name: payments-settings
      data:
        release: "release-two"
        logLevel: "debug"
~~~

The path `../../../apps/payments/base` is resolved relative to the folder containing this kustomization file. It is not resolved relative to the working directory of the user running the command.

Dev selects a different release and a different log level; `featureMode` continues to be inherited from base.

### 7.3. Prod Environment

`environments/prod/payments/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments
resources:
  - ../../../apps/payments/base
patches:
  - target:
      group: ""
      version: v1
      kind: ConfigMap
      name: payments-settings
    patch: |-
      apiVersion: v1
      kind: ConfigMap
      metadata:
        name: payments-settings
      data:
        release: "release-one"
        logLevel: "info"
~~~

Even though base currently also has `release-one`, prod explicitly records its own release selection. This illustrates keeping release selection at the environment layer; do not repeat every field from base if there is no ownership reason to do so.

In real applications, the release identifier is typically an image digest, chart version, or selected parameter set. Merely writing a release string in a ConfigMap does not deploy a new artifact; the lab uses it to observe the override mechanism.

### 7.4. Cluster prod-eu-1

`clusters/prod-eu-1/payments/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../../environments/prod/payments
commonAnnotations:
  platform.example.com/cluster-id: prod-eu-1
  platform.example.com/region: eu-1
~~~

### 7.5. Cluster prod-us-1

`clusters/prod-us-1/payments/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../../environments/prod/payments
commonAnnotations:
  platform.example.com/cluster-id: prod-us-1
  platform.example.com/region: us-1
~~~

Both prod leaves share the environment selection while adding target-specific metadata. `commonAnnotations` does not configure region, scheduling, or networking; here it is purely data to verify output.

### 7.6. Render Each Leaf

From the repository root:

~~~bash
kubectl kustomize environments/dev/payments
kubectl kustomize clusters/prod-eu-1/payments
kubectl kustomize clusters/prod-us-1/payments
~~~

Results to verify against:

| Leaf | Namespace | release | logLevel | cluster-id annotation |
|---|---|---|---|---|
| dev | payments-dev | release-two | debug | None |
| prod-eu-1 | payments | release-one | info | prod-eu-1 |
| prod-us-1 | payments | release-one | info | prod-us-1 |

Kustomize allows base/overlay composition and structured patching. Compare your local Kustomize version with the version Argo CD uses when features/options differ. [Kubernetes Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/), [Argo CD Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

## 8. Attach Leaves to Applications

A mapping for the structure above:

| Application | Source path | Target registration | Namespace |
|---|---|---|---|
| `payments-dev` | `environments/dev/payments` | `dev-1` | `payments-dev` |
| `payments-prod-eu-1` | `clusters/prod-eu-1/payments` | `prod-eu-1` | `payments` |
| `payments-prod-us-1` | `clusters/prod-us-1/payments` | `prod-us-1` | `payments` |

Example Application for prod-eu-1:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-prod-eu-1
  namespace: argocd
spec:
  project: payments-lab
  source:
    repoURL: https://github.com/example/payments-gitops.git
    targetRevision: "<CONFIG_COMMIT_SHA>"
    path: clusters/prod-eu-1/payments
  destination:
    name: prod-eu-1
    namespace: payments
~~~

Repo and SHA are placeholders that must be replaced with real lab data. Cluster registration `prod-eu-1` must exist; the AppProject must allow the exact source/destination/kind; the namespace must already be bootstrapped, and the target credential must have the necessary ConfigMap permissions.

Do not assume cluster folder IDs equal registration names. In the example they were chosen to match for simplicity; real systems need an explicit mapping contract or inventory.

Do not simultaneously create the following Applications pointing to the same target/namespace:

~~~text
payments-base-prod-eu-1        → apps/payments/base
payments-env-prod-eu-1        → environments/prod/payments
payments-prod-eu-1            → clusters/prod-eu-1/payments
~~~

They can all render `ConfigMap/payments-settings` and try to manage the same object. Dependency structure in Git does not mean every layer becomes an Application.

Argo CD tracking identifies which resources belong to an Application according to the configured mechanism. Renaming an Application or creating an additional Application is not a safe automatic ownership transfer. [Resource tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

## 9. Testing the Blast Radius of a Shared Base

Run two experiments on a lab branch, re-render every leaf, and inspect the differences; no cluster apply is needed yet.

### Experiment A — Change Only Dev

Change `release` in the `environments/dev/payments` patch from `release-two` to `release-three`.

Expected:

~~~text
dev: changed
prod-eu-1: unchanged
prod-us-1: unchanged
~~~

This change resides in the dev layer and is not referenced by prod.

### Experiment B — Change Base

Change `featureMode` in `apps/payments/base/configmap.yaml` from `standard` to `enhanced`.

Expected:

~~~text
dev: featureMode changed
prod-eu-1: featureMode changed
prod-us-1: featureMode changed
~~~

Prod keeps its own release but inherits the new `featureMode`. The production paths did not change, yet production output still changed.

Operational takeaways:

- File-level Git diffs are not enough to infer deployment blast radius.
- Reviews must trace dependencies down to the render points.
- A shared base is a shared input with a broad blast radius.
- If an Application pins an older revision, it will not pick up the base at the new commit; if it tracks a branch, it may pick it up as the branch advances.

Pinning a root Git commit also does not guarantee all external inputs are immutable. Remote bases tracking branches, mutable image tags, or dynamically fetched dependencies must all be controlled separately. Argo CD recommends managing manifest immutability by revision. [Best practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

Do not move all information into a shared base just to avoid repeating a single line. A field intentionally repeated so each environment owns its choice can be easier to control than a shared default changing unexpectedly.

## 10. Paths and ApplicationSet Form a Schema Contract

If a Git directory generator uses:

~~~yaml
directories:
  - path: clusters/prod-*/payments
~~~

It does not "understand production semantics." It selects directories matching the pattern per generator semantics. Renaming a folder or adding a matching folder can alter the set of Applications.

Illustrative example with Go Template:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: payments-prod
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://github.com/example/payments-gitops.git
        revision: "<CONFIG_COMMIT_SHA>"
        directories:
          - path: clusters/prod-*/payments
  syncPolicy:
    applicationsSync: create-update
  template:
    metadata:
      name: 'payments-{{ index .path.segments 1 }}'
    spec:
      project: payments-lab
      source:
        repoURL: https://github.com/example/payments-gitops.git
        targetRevision: "<CONFIG_COMMIT_SHA>"
        path: '{{.path.path}}'
      destination:
        name: '{{ index .path.segments 1 }}'
        namespace: payments
~~~

The example assumes the second path segment is a verified registration name. `clusters/prod-eu-1/payments` splits into:

~~~text
segment 0 = clusters
segment 1 = prod-eu-1
segment 2 = payments
~~~

Changing the structure to `regions/eu/clusters/prod-eu-1/payments` breaks this index. That is a schema change, not merely moving files.

In the example, both the generator and Application source pin the same commit so inventory and source path are evaluated against the exact expected content. While the pin is unchanged, adding a folder in a new commit is not picked up automatically. If choosing to track a branch for automatic discovery, you must evaluate branch progression, reviews, and changes to the generated set.

### What to Check

- Does the pattern select only leaves, avoiding bases, templates, or documentation folders?
- Does each path have valid renderable configuration?
- Are Application names unique?
- Is the cluster mapping accurate and permitted by the project?
- Are new folders being matched unintentionally?
- Do disappearing folders make Applications candidates for deletion?
- Is the `create-update` policy actually in effect according to controller configuration?

Excludes in the Git directory generator may take precedence over includes; do not assume "an include rule written later wins." Verify the actual match set in your version. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

If you want to change layout frequently, you can use an explicit inventory to decouple identity from location:

~~~yaml
applicationName: payments-prod-eu-1
clusterRegistration: prod-eu-1
namespace: payments
sourcePath: clusters/prod-eu-1/payments
~~~

An inventory is not automatically safer. Fields fed into project/destination/source need an owner, schema, and scope checks; the template project should be fixed when inventory editors do not have authority to choose projects.

## 11. Do Not Implicitly Scan the Entire Repository

A repository may contain:

~~~text
apps/                  # reusable workload sources
environments/          # overlays
clusters/              # leaves
argocd/                # Applications/AppProjects/ApplicationSets
inventory/             # generator data
docs/                  # documentation
ci/                    # pipeline configuration
~~~

These files are not all workload resources to be applied to a target.

### Directory Sources Differ from Kustomize Sources

With plain directory sources, Argo CD has recurse and include/exclude options. Per documentation, recurse is not enabled by default for all subfolders; it must be enabled via configuration. A directory source also does not replace Kustomize/Helm when the tree contains formats for those tools. [Directory applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

A configuration like:

~~~yaml
source:
  path: .
  directory:
    recurse: true
~~~

needs careful evaluation. If the repository contains Applications, inventory YAML, charts, Kustomizations, and workloads, scanning the root is not the right way to combine them into one application.

An explicit Kustomize render point is better than "deploy whatever YAML exists" when directories serve multiple roles. With Helm, charts and values have distinct semantics; a folder containing `values.yaml` is not by itself a Kubernetes manifest.

### Keep Resource Boundaries Clear

Separate cluster-level platform components from namespaced workloads when permissions and lifecycles differ. For example:

~~~text
platform/crds/
platform/controllers/
apps/payments/
~~~

Do not let a workload Application accidentally include CRDs or ClusterRoles just because the root source was too broad. Conversely, multiple AppProjects/Applications should not jointly manage the same namespace or CRD from different copies.

## 12. Review and Authorization Do Not Rely Solely on Folder Names

A structure can support review with CODEOWNERS:

~~~text
/apps/payments/base/      @payments-team
/environments/prod/      @release-team
/clusters/               @platform-team
/argocd/                 @gitops-admins
~~~

This is an example of review responsibilities. On GitHub, code owner approval requirements must be paired with proper branch protection/rules to become a merge gate. CODEOWNERS is not Kubernetes access control and does not automatically compute Kustomize dependencies. [GitHub code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

For example, the `/environments/prod/` rule does not automatically request `@release-team` when a PR only changes a base referenced by production. Dependency-aware checks or review procedures are needed for shared sources. If multiple teams must all approve, do not assume listing multiple owners on one line requires "all teams to approve"; check your platform's semantics and actual gates.

Layers to combine:

| Layer | Purpose |
|---|---|
| Git review and merge permissions | Who can alter desired state |
| CI/policy | Whether the change matches schema, scope, and expected output |
| Argo CD RBAC | Who can edit Applications or request syncs |
| AppProject | Allowed sources/destinations/kinds per Argo CD policy |
| Target RBAC/admission | What credentials and manifests are actually permitted to do |

A subdirectory is not an independent authorization boundary merely because an Application points to it. Repository read credentials may have a different scope than the render path; shared bases and remote dependencies also introduce relationships outside the leaf. If strong isolation between tenants is needed, choose appropriate repositories/instances/credentials and policies, then verify them.

Argo CD documentation recommends separating configuration repositories from source code in many scenarios to clarify lifecycles and change control. That is a repository decision; within a config repository, paths still need clear organization. [Argo CD best practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

## 13. Run CI Checks by Render Point and Dependency

CI should know the list of leaves, rather than just listing every folder containing YAML.

A check inventory might look like:

~~~text
environments/dev/payments
clusters/prod-eu-1/payments
clusters/prod-us-1/payments
~~~

For each leaf, check:

1. Renders successfully using the appropriate tool/version/options.
2. Namespaces and kinds stay within scope.
3. Resource identities are valid, with no duplicates in output.
4. Destination mapping and Application name are correct.
5. No resources disappear unexpectedly.
6. No plaintext Secrets outside policy.
7. No unintended name/namespace changes.
8. Leaves depending on shared sources are included in the check set.

When comparing output, for namespaced resources examine at least:

~~~text
target cluster + API group/kind + namespace + name
~~~

API versions should also be checked for compatibility, though changing the version of the same resource should not naively be treated in every case as a brand-new business object. For cluster-scoped resources, namespace is not an isolation layer.

CI rendering does not prove the target will accept every manifest. RBAC, admission, quotas, API availability, and runtime dependencies still require appropriate verification in later stages.

Do not use a path glob in place of a complete dependency graph and then claim every consumer was checked. You can start by rendering all leaves when the count is small; when optimizing, ensure optimizations do not miss consumers of a base.

## 14. Restructuring Repositories While Preserving Ownership

Moving `apps/payments/overlays/prod` to `clusters/prod-eu-1/payments` can be done without changing runtime resources if the rendered output and corresponding Applications are preserved. However, explicit intermediate steps are required.

### Step 1 — Document Consumers

List:

- Applications / source paths / revisions / destinations.
- ApplicationSet patterns and naming formulas.
- Bases/overlays/remote dependencies referencing the old path.
- CI, review rules, and operational docs.
- Current resource identities and tracking.
- Related sync/prune policies, finalizers, and auto-sync settings.

Do not just grep for a folder name string in one Application file and assume all consumers are found.

### Step 2 — Add the New Path Without Removing the Old Path

Create the new layout in Git while keeping the paths currently used by Applications valid. Do not yet create a second Application managing the same resources.

Render the old and new paths against the expected content. Compare namespaces, names, selectors, sensitive annotations/labels, and resource sets. If intentional differences exist, document them separately rather than bundling them into a "directory move only" PR.

### Step 3 — Switch Consumers in a Controlled Way

Update `source.path` on the same Application or update inventory/templates so the expected Application name/identity is preserved. For ApplicationSets deriving names from paths, adjust the naming rule or inventory before moving files causes the controller to generate different names.

Preview the ApplicationSet output before/after. Check:

~~~text
Which names are preserved?
Which names are new?
Which names disappear?
Which destinations change?
Which resources might be pruned?
~~~

Keep appropriate safeguards in place and confirm policies are actually enforced. `create-update` may retain the old Application while still creating a new one; if names change unintentionally, it does not automatically prevent two Applications from contending over resources.

### Step 4 — Canary Sync and Verify

Review the diff, sync within an appropriate scope, and verify resource UIDs/identities and tracking. The goal of a pure path move is usually zero unexpected creation/deletion of runtime resources.

If the diff shows a new Namespace, renamed Deployment, or deleted PVC, stop and find the cause. A name, namespace, or prefix may have changed when building the overlay.

### Step 5 — Remove the Old Path Once No Consumers Remain

Delete the old path only after all consumers have migrated and new checks are updated. Deleting early can cause render errors or cause generators to return an incomplete/empty set. Do not rely on render errors as an intentional safety mechanism.

Moving a path in Git with rename tracking does not mean Argo CD automatically understands an ownership transfer. The controller looks at desired inputs and managed objects according to its own mechanism.

## 15. Common Structural Mistakes

| Mistake | Consequence |
|---|---|
| Copying app manifests into every cluster | Config drift and repeated bug fixes across places |
| Everything inside one giant base | Small changes have wide impact, hard to review |
| Too many override layers without owners | Impossible to tell where a final field came from |
| One Application per Kustomize layer on same target | Overlapping resource ownership |
| Application names derived solely from app basename | Name collisions across multiple environments/clusters |
| Inferring destination from folder without checking registration | Deploying to wrong target or nonexistent mapping |
| Recursively scanning repository root | Mixes workloads, bootstrap, inventory, and tool configs |
| Isolating a prod folder and assuming permission isolation | Overlooks shared bases, Git permissions, and target credentials |
| Renaming folders while also changing replicas, images, namespaces | Hard to distinguish migration from behavioral changes |
| Deleting folders to "pause" | Can become a decision to delete Applications/resources |
| Embedding endpoints/IPs in long-lived paths | Infrastructure changes force unnecessary renames |
| Checking only directly modified files | Misses all leaves depending on a base |

The number of reuse layers should be enough to explain responsibilities, not so deep that tracing a field's origin takes multiple hops. This is a team design convention, not a default technical limit of Argo CD.

## 16. How to Decide for a New System

You can start from these questions:

| Question | Design suggestion |
|---|---|
| Which team owns releases and app configuration? | Give them a clear app area, separate from platform parts |
| Does promotion happen by environment? | Keep environment release/config selections explicit |
| How much real difference exists between clusters? | Add cluster leaves only when they provide meaningful control |
| Are multiple apps sharing targets? | Choose Application boundaries and avoid overlapping shared resources |
| Is automated onboarding/offboarding needed? | Define inventory/path schema and deletion semantics |
| Who is allowed to change destination/project? | Keep sensitive fields in a governed area |
| Who must review a shared change? | Enforce by dependency and output blast radius |
| Which inputs do we need to roll back to? | Record revisions and selected artifacts/dependencies |

A small design may only need `apps/<app>/overlays/<env>` and a few explicit Applications. When real target differences arise, expand deliberately. There is no need to build out every axis before the system needs it.

## 17. Practice Exercise and Pass Criteria

Carry out on a lab repository:

1. Create the Kustomize structure from Section 7.
2. Render all three leaves and verify against the namespace/release/annotation table.
3. Modify dev alone and verify prod output is unchanged.
4. Modify the shared base and identify every impacted leaf.
5. Write the leaf → Application → destination mapping.
6. If you have an Argo CD lab, prepare project/target namespaces/permissions and sync one leaf using a manual Application.
7. Prepare a layout change keeping old/new output equivalent, without creating a second Application.
8. Preview ApplicationSet rules if using a path-based generator.
9. Document steps to switch consumers and clean up the old path.

Pass criteria:

- Each deployment has a single final render point and clear resource owner.
- Environment/cluster folders are not confused with actual target permissions.
- The blast radius of a base can be explained using rendered output.
- Application names are stable and unique across expected environments/clusters.
- CI/review does not miss dependencies.
- Plans exist for missing/empty paths and migrations.
- No real credentials appear in the illustrative overlays.
- An operator can answer "where is this app running and from which inputs?" without guessing.

## 18. Self-Check Questions

1. When is organizing by application easier to manage than organizing by cluster?
2. Why can a change that never touches the prod folder still change production?
3. How can one path serve two clusters without copying manifests?
4. Why do three Kustomize layers not mean three Applications on the same target?
5. How does changing a path differ from renaming an Application/resource?
6. Does folder-based CODEOWNERS automatically inspect base dependencies?
7. Why shouldn't `directory.recurse` at the root be used to merge a mixed repository?
8. What breaks if a generator uses `path.segments` and the layout depth changes?
9. Why is `create-update` not enough to prevent contention when an Application naming formula changes?
10. What evidence must be preserved to call a migration a pure structural change?

## References

- [Argo CD Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/): configuration repositories and input immutability.
- [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/): source path, revision, and destination.
- [Kustomize with Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/), [Kubernetes Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): base/overlay composition and rendering.
- [Directory Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/): recurse and include/exclude for plain manifest sources.
- [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/): path parameters, directory matching, and excludes.
- [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/): resource ownership by Application.
- [GitHub Code Owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners): path-based reviews and enforcement conditions.
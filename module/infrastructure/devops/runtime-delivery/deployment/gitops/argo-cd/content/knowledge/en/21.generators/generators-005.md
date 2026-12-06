# Combining Parameter Sources with the Matrix Generator

## Objective and Opening Scenario

A team has two services, `catalog` and `orders`, that need to be deployed to two environments, `dev` and `test`. Each service has its own source path; each environment has its own namespace. Writing each Application manually requires four configuration files with many repeated fields.

The Matrix generator combines parameter sets from two child generators. With two independent sources, it generates combinations across the two input sets. The template then uses parameters from both dimensions to generate Applications.

This lesson falls within the scope of DEVOPS_ARGO_CD: Git as the source of desired state, ApplicationSet generating Applications, and Argo CD reconciling workloads against Kubernetes. The goal is to express only permitted combinations, avoid unintended expansion, and keep the origin of every parameter clear.

After this lesson, learners can:

- Explain Matrix using concrete combination tables.
- Distinguish Matrix from two sibling generators and the Merge generator.
- Write an ApplicationSet using Matrix to combine two List generators.
- Predict the count, names, sources, and destinations of output Applications.
- Combine generators with a dependency relationship in the right order.
- Handle duplicate keys and path parameters across multiple Git generators.
- Recognize structural, permission, and lifecycle limits.
- Preview the entire set before applying changes.

Lab results are expectations to verify in the learner's own environment. This lesson does not claim the commands have been executed on a specific cluster.

## 1. Understanding Matrix through two datasets

### 1.1. Two independent dimensions

Service dimension:

~~~yaml
- serviceName: catalog
  sourcePath: apps/catalog
- serviceName: orders
  sourcePath: apps/orders
~~~

Environment dimension:

~~~yaml
- environment: dev
  targetNamespace: matrix-dev
- environment: test
  targetNamespace: matrix-test
~~~

Matrix combines them into:

| serviceName | sourcePath | environment | targetNamespace |
|---|---|---|---|
| catalog | apps/catalog | dev | matrix-dev |
| catalog | apps/catalog | test | matrix-test |
| orders | apps/orders | dev | matrix-dev |
| orders | apps/orders | test | matrix-test |

Each resulting row can become an Application. The template does not need to run two nested loops to generate the set; Matrix produces the parameter sets and ApplicationSet applies the template to each one.

### 1.2. Conditional count formula

When two independent generators produce N and M valid parameter sets:

~~~text
Expected parameter combinations = N × M
~~~

Two services times two environments yield four combinations. Adding one service adds two combinations in that example.

This formula does not prove there are four valid Applications. If names collide, parameters are invalid, template rendering fails, or a generator has dependent conditions, actual results must be checked separately.

Do not call Matrix a mechanism that "merges two lists while keeping the element count unchanged." It combines parameter sets combinatorially rather than merely concatenating two arrays.

### 1.3. Every combination must make business sense

If `orders` should only run in `dev` while `catalog` runs in both environments, the full 2 × 2 product creates an unwanted combination.

In that case, design the data sources or selection conditions so only permitted pairs are generated. Do not generate everything and rely on sync failures to block invalid combinations.

An important design question:

> Is every member in dimension A genuinely allowed to combine with every member in dimension B?

If the answer is no, you need a dependency relationship, an explicitly managed list of pairs, or another appropriate structure.

## 2. Distinguishing Matrix from other combination methods

| Declaration style | Main meaning | Example use case |
|---|---|---|
| Two sibling generators | Each generator produces its own parameter set | Two app or cluster groups collected under one parent |
| Matrix | Combines output of two child generators into combinations | Every service across every environment |
| Merge | Merges/overrides by `mergeKeys` and Merge precedence | Base configuration with exceptions for certain clusters |
| A single List of pairs | Combined set listed directly | Only specific app/environment pairs are allowed |
| Helm/Kustomize workload templating | Renders resources within one Application | Configuring each unit's Deployment/Service |

Two sibling `list` entries in `spec.generators` do not automatically produce a Cartesian product. For Matrix, you must declare a `matrix` generator containing its child generators.

Merge is not another name for Matrix. Understand `mergeKeys` and Merge rules before choosing it to express overrides. [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/), [Merge generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

## 3. Reading the Matrix structure

~~~yaml
spec:
  generators:
    - matrix:
        generators:
          - list:
              elements:
                - serviceName: catalog
                  sourcePath: apps/catalog
                - serviceName: orders
                  sourcePath: apps/orders
          - list:
              elements:
                - environment: dev
                  targetNamespace: matrix-dev
                - environment: test
                  targetNamespace: matrix-test
~~~

There are two distinct levels:

- `spec.generators` contains Matrix.
- `matrix.generators` contains two child generators.

Each child generator item should declare only one generator type. Do not place both `list` and `git` inside the same item expecting the controller to pick one.

Per current documentation, Matrix directly combines two child generators. Nested structures also carry specific limits; Kubernetes accepting the YAML does not mean the controller will generate parameters successfully.

## 4. Designing the parameter contract

### 4.1. Every key should have a clear owner

For the example problem:

| Key | Owning source | Meaning |
|---|---|---|
| `serviceName` | Service generator | Application name component |
| `sourcePath` | Service generator | Workload path |
| `environment` | Environment generator | Name component and environment classification |
| `targetNamespace` | Environment generator | Workload namespace |
| Project | Fixed in template | Application boundary |
| Repository | Fixed in template | Approved workload source |
| Server | Fixed in template in lab | Target cluster |

Naming keys by meaning prevents two sources from emitting `name` or `revision` with conflicting meanings.

If both a service and a cluster have a `name` key, the template may lose clarity over which name is used. Prefer `serviceName` and `clusterName` in self-designed data while understanding each generator's built-in keys.

### 4.2. Application name must distinguish both dimensions

~~~yaml
metadata:
  name: '{{ printf "%s-%s" .serviceName .environment | normalize }}'
~~~

If the name is only `{{.serviceName}}`, both environments for `catalog` produce the same name. Matrix created four combinations, yet the template failed to produce four unique identifiers.

Normalizing names satisfies character rules, but can collapse two distinct strings into the same name. Check the entire rendered set, not only individual strings.

### 4.3. Workload identities must not conflict either

Different Application names do not guarantee different workloads. Two Applications can point to the same cluster, namespace, and manifests with identical resource names.

In the lab:

- `catalog` and `orders` have different ConfigMap names.
- `dev` and `test` have different namespaces.

Thus, the four Applications do not fight over a single ConfigMap. This is a design condition, not isolation automatically created by Matrix.

### 4.4. Missing key differs from wrong value

The lesson uses:

~~~yaml
goTemplate: true
goTemplateOptions:
  - missingkey=error
~~~

A missing key looked up by the template can fail early. A key that exists yet is empty, wrong-typed, or holds an out-of-scope destination still needs validation.

Do not fall back `project` or `server` to a management target just to stop the template from erroring. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

## 5. Lab: two services times two environments

### 5.1. Scope and preparation

The first part can be done via preview without creating a live parent.

Prepare:

- Argo CD/CLI supporting Matrix and Go Template.
- Argo CD context `lab` pointing to the right server.
- If applying live: Kubernetes context `platform-lab`, control namespace `argocd` per installation.
- Real repository replacing placeholder URLs.
- AppProject `matrix-lab` allowing the repository, lab cluster, and both namespaces.
- Namespaces `matrix-dev`, `matrix-test` created before syncing workloads.
- No conflicting lab Applications from another parent.

Learners do not need cluster-admin permissions just to preview. If the environment requires API permissions for `generate`, use the prepared lab mechanism and distinguish permission errors from template errors.

### 5.2. Prepare workload sources

Repository structure:

~~~text
apps/
├── catalog/
│   └── configmap.yaml
└── orders/
    └── configmap.yaml
~~~

Catalog:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
data:
  service: catalog
  purpose: matrix-lab
~~~

Orders:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
data:
  service: orders
  purpose: matrix-lab
~~~

Neither manifest sets a namespace. Each Application applies its designed destination namespace.

The repository and revision must actually exist when moving from preview to deployment. Matrix does not create source paths or branches for the operator.

### 5.3. Complete ApplicationSet

Save `matrix-lab.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: matrix-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - matrix:
        generators:
          - list:
              elements:
                - serviceName: catalog
                  sourcePath: apps/catalog
                - serviceName: orders
                  sourcePath: apps/orders
          - list:
              elements:
                - environment: dev
                  targetNamespace: matrix-dev
                - environment: test
                  targetNamespace: matrix-test
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: '{{ printf "%s-%s" .serviceName .environment | normalize }}'
      labels:
        app.kubernetes.io/part-of: matrix-lab
      annotations:
        lab.example.com/service: '{{.serviceName}}'
        lab.example.com/environment: '{{.environment}}'
    spec:
      project: matrix-lab
      source:
        repoURL: https://github.com/example/matrix-lab.git
        targetRevision: main
        path: '{{.sourcePath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.targetNamespace}}'
~~~

Child auto-sync is not enabled yet. Project, repository, and server are kept fixed to separate parameter combination from permission expansion.

`preserveResourcesOnDeletion` is a lifecycle choice for the lab from initial creation, not a mechanism to block all deletions or replace backups.

### 5.4. Preview

~~~bash
argocd appset generate matrix-lab.yaml --argocd-context lab -o yaml
~~~

Expected:

| Application | Source path | Destination namespace |
|---|---|---|
| catalog-dev | apps/catalog | matrix-dev |
| catalog-test | apps/catalog | matrix-test |
| orders-dev | apps/orders | matrix-dev |
| orders-test | apps/orders | matrix-test |

Inspect all four pairs, not only the count. Every Application must retain the right project, repo, revision, and server.

`generate` uses corresponding CLI/server capabilities and may require connectivity/permissions. It is not proof that all workloads render or sync cleanly. [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

### 5.5. Modifying one dimension at a time

Add a `billing` service with its own path. Independent expectation: 3 × 2 = 6 combinations.

Restore two services and add a `stage` environment. Expectation: 2 × 3 = 6 combinations, yet the Application list differs from the previous case.

Both yield a count of six yet have different impact. Inspect names, sources, and destinations rather than using count as sole evidence.

### 5.6. Negative test cases

| Test case on a copy | What to catch |
|---|---|
| Drop `environment` from name | Two environments produce the same Application name |
| Missing `sourcePath` | Missing key error when template reads it |
| Empty `targetNamespace` | Requires validation; `missingkey` is not enough |
| Add a management namespace | Value renders but must be blocked by policy/constraints |
| Empty all elements of one dimension | Resulting set must be explained, not assumed safe |
| Add three direct child generators | Violates Matrix limit described in docs |
| Two generator types in one item | Controller may error even though YAML was accepted |
| Add colliding key with different meanings | Must check mode, types, and merge rules |
| Same resource name at same destination | Risk of two Applications fighting for ownership |

Do not apply broken configs live just to see if they fail. Preview and validation catch many cases beforehand.

### 5.7. Live observation if needed

Once project, namespaces, sources, and permissions are ready in the lab:

~~~bash
kubectl --context platform-lab apply -f matrix-lab.yaml

kubectl --context platform-lab -n argocd get applicationset matrix-lab -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=matrix-lab
~~~

Read child owner references and specs to compare against preview. Labels help quick lookup, not a replacement for verifying ownership.

Because children do not have auto-sync enabled, you can observe all four Applications before deploying any ConfigMap. When syncing, pick the right lab Application, inspect the diff, and verify the ConfigMap in the right namespace.

One Application deploying successfully does not prove the other three succeeded. Track each child and the overall set.

## 6. Matrix with Git and Cluster generators

A practical need is deploying every component in Git to every selected cluster.

Illustrative generator block:

~~~yaml
generators:
  - matrix:
      generators:
        - git:
            repoURL: https://github.com/example/platform-components.git
            revision: main
            directories:
              - path: components/*
        - clusters:
            selector:
              matchLabels:
                fleet.example.com/addons-enabled: "true"
              matchExpressions:
                - key: fleet.example.com/environment
                  operator: In
                  values:
                    - dev
                    - test
~~~

The template can use:

~~~yaml
metadata:
  name: '{{ printf "%s-%s" .path.basename .nameNormalized | normalize }}'
spec:
  project: platform-nonprod
  source:
    repoURL: https://github.com/example/platform-components.git
    targetRevision: main
    path: '{{.path.path}}'
  destination:
    server: '{{.server}}'
    namespace: platform-components
~~~

These snippets are illustrative structure; integrate them into a complete ApplicationSet and adjust permissions/project for the environment.

Here:

- Git provides `path` and its subfields.
- Cluster generator provides name, server, and registration metadata.
- Matrix combines both dimensions.
- The template picks up both component and cluster.

Cluster generator uses Argo CD's cluster registrations; it does not read local kubeconfig contexts or remote Node labels. Target clusters and credentials must be prepared beforehand. [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

If Git has 5 components and the selector picks 8 independent clusters, 40 combinations are expected. A glob change expanding to 50 components drastically increases impact.

## 7. When the second generator depends on the first generator

### 7.1. From independent product to per-input selection

Suppose each environment config file contains `environment` and `workloadPath`. We only want to pair it with clusters carrying that same environment label.

~~~yaml
generators:
  - matrix:
      generators:
        - git:
            repoURL: https://github.com/example/fleet-inventory.git
            revision: main
            files:
              - path: environments/*/config.json
        - clusters:
            selector:
              matchLabels:
                fleet.example.com/environment: '{{.environment}}'
                fleet.example.com/enabled: "true"
~~~

The dev file might contain:

~~~json
{
  "environment": "dev",
  "workloadPath": "apps/dev"
}
~~~

The test file follows the same structure. The second generator uses `environment` provided by the first generator to evaluate its selector.

### 7.2. Order matters

The parameter-producing source must come before the source consuming it. Do not swap `clusters` first while still referencing `.environment` before it is generated.

Also do not design two generators needing each other's parameters cyclically. Matrix is not an arbitrary dependency solver.

With this dependent form, the count is not necessarily N × M of two fixed sets:

~~~text
Total combinations = sum of matching second-dimension results
                     for each parameter set from the first dimension.
~~~

For example, if `dev` selects three clusters and `test` selects one cluster, the total is four, not two times four equals eight.

### 7.3. Check for duplicate pairs

If two input files both declare `environment: dev` and produce the same Application name, each file can re-select the same clusters.

The template name must include sufficient identifying components matching the data contract, and the source must prevent duplicate records. Do not rely on environments having different directory names if the template only reads the `environment` field from file contents.

## 8. Duplicate keys, overrides, and differences across modes

### 8.1. Do not apply a single simple rule to every case

Two generators can both emit keys like `revision`, `name`, `path`, or a nested object.

Do not teach that "the later source always wins" or "any duplicate key with differing values always errors." Merging behavior depends on template mode, data types, implementation, and version.

The referenced Matrix source separates the Go Template branch from the string-map combining branch. In the Go Template branch, parameter merging follows its own order; the other branch uses a string-combining function with conflict checks. When investigating, check the exact tag matching your deployment. [Matrix generator source](https://github.com/argoproj/argo-cd/blob/master/applicationset/generators/matrix.go).

### 8.2. Intentional overrides need dedicated test cases

Documentation shows examples using one source for stage-specific values and another for shared defaults.

A simple scenario:

~~~text
First source, specific values:
  environment: dev
  revision: hotfix-lab

Second source, base values:
  revision: main
  owner: platform
~~~

With Go Template mode and the merge behavior described in the corresponding docs/source, the specific value from the first source may take precedence over the base `revision`. Do not assume swapping generator order keeps the result identical.

Test all of:

- Keys only in the base source.
- Keys present in both sources with different non-empty strings.
- Empty strings, null, boolean false, or number 0 if used by the contract.
- Nested objects/lists if present.

Do not generalize a string override result into a guarantee for every type and empty value. If overrides are not needed yet, use distinct key names per source.

### 8.3. Order serves both dependency and precedence

A design might both depend on data from an earlier source and have colliding keys needing override. Swapping order to fix precedence can break the dependency.

That is a sign to simplify the data contract or separate key names. Do not solve it by swapping order until preview "looks good" without explaining the rule.

## 9. Two Git generators and pathParamPrefix

### 9.1. The issue is not limited to user-defined keys

Git generators automatically add path-related parameters. When Matrix combines two Git generators, both can produce identically named `path` keys describing different paths.

Without separation, data can collide or one source can shadow the other depending on mode/version. Even without an explicit error, the template can read the wrong path.

### 9.2. Use a prefix for automatic path parameters

Example:

~~~yaml
generators:
  - matrix:
      generators:
        - git:
            repoURL: https://github.com/example/fleet-inventory.git
            revision: main
            files:
              - path: apps/*.json
            pathParamPrefix: app
        - git:
            repoURL: https://github.com/example/fleet-inventory.git
            revision: main
            files:
              - path: 'targets/{{.appName}}/*.json'
            pathParamPrefix: target
~~~

The first source provides `appName`. The second source reads target files for that app.

`pathParamPrefix` separates the automatic path parameter groups of the two generators. It does not rename keys inside JSON/YAML file contents. If both files declare `environment` with different meanings, the data contract still needs to handle that.

When reading paths in Go Template, verify the prefixed object structure against your version; do not blindly copy flat syntax from legacy engine examples. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### 9.3. Output names and counts still need verification

Two apps each having two targets can yield four combinations per data relationships. Yet if the Application name only uses `clusterName`, two apps sharing a target still collide.

Include both app and target in the name, then check server/namespace and workload identities. `pathParamPrefix` solves one parameter group; it does not solve all identity problems.

## 10. Structural limitations to know

Per current Matrix documentation:

- Matrix directly accepts two child generators.
- A generator item should not simultaneously contain multiple generator types.
- Template overrides placed on child generators of Matrix are not supported like normal generators per described limits.
- Combined generators like Matrix/Merge have nesting depth limits.
- Parameter consumers must follow parameter producers.
- Circular dependencies between two sources are not supported.

Do not place three sibling generators directly under `matrix.generators` expecting a three-dimensional product.

If more dimensions are needed, you may need supported nesting structures, pre-computed combination inventories, or split ApplicationSets. Choose a design where operators can explain counts and permissions, not merely one where the CRD accepts the file.

An error surfacing only in the controller even though Kubernetes accepted the YAML is possible. API validation and generation validity are two separate layers.

## 11. Checks before applying Matrix changes

### 11.1. Two-dimensional report and output set

Record:

~~~text
Source A:
  Generator type, revision, and parameter set count.

Source B:
  Generator type, revision/selector.
  Independent or dependent on Source A?

Key contract:
  Unique keys.
  Intentional overlapping keys.
  Verified override rules.

Result:
  Expected and actual combination counts.
  Unique Application identities.
  Source, project, and destination.
  Members newly created / no longer generated.
~~~

For dynamic data, record timestamp and relevant inventory. A cluster labeled after preview can alter the resulting set before or after apply.

### 11.2. Compare baseline, candidate, and live

Three states to compare:

- Output of the old declaration.
- Output of the new proposal.
- Live Applications actually belonging to the parent.

Do not compare only the parent file. One line widening a glob or selector can multiply across the entire other dimension.

Live state can differ from output due to ignores, `create-only`/`create-update` policies, or other exceptions. Record those conditions before stating an Application will be updated/deleted.

### 11.3. Count thresholds do not replace destination lists

A gate can report count is within threshold while still shifting a component from dev to production.

Check all of:

~~~text
Any project outside allowlist?
Any management cluster/namespace?
Any duplicate Application names?
Any unintended source revision or repo?
Any target resource managed by multiple Applications?
Any changes to auto-sync/prune?
~~~

Matrix produces parameter combinations; it does not fully evaluate the security meaning of those combinations.

## 12. Permissions and blast radius

### 12.1. Either source can expand the deployment set

If Source A is an app list and Source B is cluster inventory:

- Adding an app can push that app to every matching cluster.
- Adding a cluster can push every app to that cluster.
- Changing cluster labels can switch environments or component sets.
- Changing an inventory file field can shift source/destination per template.

Anyone permitted to edit one dimension affects combinations with the other dimension. This must be part of your GitOps review and authorization model.

### 12.2. Keep projects and management targets under control

Do not take arbitrary projects from unprivileged user data. If templating `project` or `destination` with generator data, that data source becomes a permission input.

ApplicationSet documentation warns to control data sources, especially with templated projects. [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

AppProject and Kubernetes credentials are downstream guardrails, not a reason to skip reviewing the combination set beforehand.

### 12.3. Matrix does not create rollout transactions

Generating multiple Applications does not create an ordering such as "catalog before orders" or "dev before test." Applications reconcile and sync independently per their configured mechanisms.

If sequential or health-gated deployment is required, a separate supported strategy is needed. Row order in the combination table is not a rollout guarantee.

## 13. Lifecycle when one dimension changes

Removing a service from Source A can cause all combinations for that service to stop being generated. Removing an environment from Source B can affect every service in that environment.

If one dimension becomes empty, the independent model's output set can become empty. Distinguish:

- Source genuinely has zero elements.
- Error reading source.
- Template error.
- Selector accidentally too tight.
- Controller policy blocking a type of change.

Do not treat empty output as a harmless pause mechanism. It can lead to deleting children if policy allows.

Workload impact also depends on owner references, finalizers, and preserve policies. Preserving workloads on Application deletion does not replace backups or protect data from every deletion path.

When finishing a lab applied live, inventory the parent and all live children, including items added in exercises. Do not delete shared namespaces just to clean up an example.

## 14. Diagnostics by source and troubleshooting steps

| Symptom | What to check |
|---|---|
| No output | Do Source A/B have data? Is a read error being masked? |
| Lower count than expected | Per-record dependency/selector filtering, duplicate names, generator error |
| Sharp count spike | Widened glob/selector, product of dimensions |
| Missing key in second generator | Source order, key contract, and Go Template syntax |
| Unexpected duplicate key result | Template mode, precedence, data types, and version |
| Wrong path from two Git sources | `pathParamPrefix` and rendered path structure |
| Child template has no effect | Template override restrictions in Matrix |
| Kubernetes accepts but controller errors | Generator count limit, one type per item, nesting depth |
| Application exists but sync fails | Project, workload source, destination, credentials, or admission |
| Only one app deploys cleanly | Check each combination, source path, and target resource |
| Child edits get reverted | Parent/generator owns the field |
| Removing one item drops many children | Combination product scope and lifecycle policy |

A Git/SCM service connection error is not evidence that the set has zero members. Pipelines must handle errors instead of turning error outputs into empty arrays.

When debugging, do not print tokens or full cluster registration Secrets. Collect only sanitized parameters needed to explain the output.

## 15. Self-check questions

1. Do two sibling Lists in `spec.generators` automatically generate 2 × 2 combinations?
2. When does the N × M formula apply directly?
3. How does a second generator depending on the first source change how counts are calculated?
4. Why must Application names distinguish both dimensions?
5. Can two differently named Applications manage the same ConfigMap?
6. Why should you use `serviceName` rather than `name` across all sources?
7. Do duplicate keys always error or does the later source always win?
8. Does `pathParamPrefix` rename all keys inside file contents?
9. Why must a parameter-producing source precede a parameter-consuming source?
10. Does Matrix directly accept three child generators?
11. How many applications can adding one cluster to inventory affect?
12. Why should empty output not be treated as a way to pause rollouts?
13. Does a successful preview guarantee every combination is permitted by the project?
14. What evidence is needed before merging a change to one data dimension?

The lab meets its goal when learners predict and verify every combination, identify the source of each field, and clearly explain limits around keys, counts, permissions, and lifecycle.

## Reference Documentation

Verify against your exact Argo CD release, template mode, and data types. Stable docs or master branch may evolve; override examples must be verified on the specific deployment.

- [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/) and [Merge generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/)
- [List generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/)
- [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/) and [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/)
- [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [Matrix generator source](https://github.com/argoproj/argo-cd/blob/master/applicationset/generators/matrix.go)
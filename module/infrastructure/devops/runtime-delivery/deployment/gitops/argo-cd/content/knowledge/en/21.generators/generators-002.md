# Using the Cluster Generator with Cluster Labels and Selectors

## Objective and Opening Scenario

An organization has registered multiple clusters with Argo CD: dev, test, production, and management clusters. When distributing a component to non-production clusters in a region, manually writing the server list in each Application easily creates duplicate data or misses newly added clusters.

The Cluster generator reads information from Argo CD's cluster registrations to produce parameters for ApplicationSet. Labels and selectors determine which clusters belong to the target set. When the inventory changes, the Application set can change accordingly without adding each Application manually.

This lesson falls within the scope of DEVOPS_ARGO_CD: Git as the source of desired state, Argo CD distributing Kubernetes applications and reconciling continuously. The goal is to select the right cluster set, understand the data used, and verify impact before scaling deployment.

After this lesson, learners can:

- Distinguish Argo CD cluster registration labels from Node or namespace labels in target clusters.
- Use `matchLabels` and `matchExpressions` to build clear target sets.
- Use `name`, `nameNormalized`, `server`, and metadata in templates.
- Handle a local cluster that does not yet have its own registration Secret.
- Preview the Application set and detect over-selection or under-selection.
- Assess the impact of changing labels, selectors, or cluster registrations.
- Combine selectors with AppProject and Kubernetes permissions without confusing their roles.

The manifests and commands in this lesson are for lab use. Results described are expectations to verify, not reports already executed on a specific cluster.

## 1. Where does the Cluster generator read data?

### 1.1. The source is Argo CD's cluster registration

Argo CD stores cluster registration information as Secrets in the control namespace, with the identifying label:

~~~yaml
metadata:
  labels:
    argocd.argoproj.io/secret-type: cluster
~~~

Those Secrets can contain cluster name, server URL, connection configuration, and credentials. The Cluster generator uses this inventory to generate parameters for the template. [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

This differs from reading every cluster accessible from a kubeconfig on the user's machine. A context existing on a personal workstation does not automatically become a cluster visible to the generator.

### 1.2. Three label types easily confused

| Label location | Example | Does Cluster generator select directly by it? |
|---|---|---|
| Cluster registration Secret in Argo CD namespace | `fleet.example.com/environment=dev` | This is the selector metadata source in this lesson |
| Node in target cluster | `topology.kubernetes.io/zone=zone-a` | Does not automatically become a cluster registration label |
| Namespace/workload in target cluster | `team=team-a` | Does not automatically become a cluster registration label |

To select clusters by a characteristic, there must be a mechanism to place that characteristic into the inventory used by the generator and govern its accuracy.

Do not label a Node and wait for an ApplicationSet child to appear. Conversely, labeling a cluster registration Secret does not change Node labels or scheduler behavior.

### 1.3. Secret name, cluster name, and server are not the same

A registration may have:

~~~text
Secret metadata.name: cluster-lab-eu-xxxx
Decoded data.name:    lab-eu-1
Decoded data.server:  https://api.lab-eu.example:6443
~~~

The three values serve three different purposes:

- Secret name to operate on the registration resource in Kubernetes.
- Cluster name to identify the cluster in Argo CD.
- Server URL to connect to the target cluster API.

Do not use the Secret name as the server and do not substitute `destination.server` with the cluster name. If selecting destination by name, use the `name` field per spec rather than entering a logical name into the `server` field.

Secret base64 is a data encoding mechanism, not secret protection. Do not dump entire cluster Secrets into terminal logs or tickets just to inspect labels.

## 2. Labels as an inventory contract

### 2.1. Design a small, clear label set

Example:

~~~yaml
metadata:
  labels:
    argocd.argoproj.io/secret-type: cluster
    fleet.example.com/environment: dev
    fleet.example.com/region: eu
    fleet.example.com/team: team-a
    fleet.example.com/addons-enabled: "true"
~~~

The labels represent:

| Label | Meaning |
|---|---|
| environment | dev/test/prod classification per organization convention |
| region | Operating region |
| team | Team assigned per inventory |
| addons-enabled | Explicitly opted into the addon distribution set |

Label values are strings. Quote `"true"` in YAML to avoid confusing booleans with strings.

Labels do not by themselves prove a cluster's actual properties. A cluster labeled dev that actually runs production will still be selected by metadata if the selector matches. Inventory ownership and verification are required.

### 2.2. Use positive opt-in conditions

A safe, easy-to-explain pattern requires all of:

~~~text
Cluster has label addons-enabled=true.
Environment is in dev or test.
Region exists per convention.
~~~

This is clearer than "select every cluster that is not prod," because an unclassified cluster should not automatically receive workloads.

Positive opt-in labels also do not replace review: anyone permitted to apply that label can expand the target set. Permission to edit inventory must match its impact.

### 2.3. Do not duplicate the same cluster to fake multiple targets

Do not create multiple Secrets with the same server URL just so the lab yields more output rows. Argo CD manages cluster connections via its own mechanism; duplicate server registrations do not create independent clusters or independent tenant credentials as desired.

If you only have one lab cluster, perform the lab with one real target and use an inventory table illustration to reason about multiple targets. When multi-cluster verification is required, prepare real, properly registered clusters.

## 3. Using matchLabels

Example selecting addon-enabled clusters for team A:

~~~yaml
generators:
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/team: team-a
          fleet.example.com/addons-enabled: "true"
~~~

The two conditions are combined with AND: both team and addons-enabled must match.

The selector does not read annotations with the same key name. If data resides in an annotation while the condition is in `matchLabels`, it does not have the same meaning.

A cluster lacking the required label will not match that equality condition. This is why a positive opt-in label helps prevent automatically selecting unclassified clusters.

## 4. Using matchExpressions

### 4.1. Common operators

| Operator | General meaning |
|---|---|
| `In` | Key has a value in the specified set |
| `NotIn` | Key does not have a value in the excluded set, following Kubernetes selector semantics |
| `Exists` | Key is present, regardless of specific value |
| `DoesNotExist` | Key is absent |

`In` and `NotIn` take a `values` list. `Exists` and `DoesNotExist` do not use a `values` list in that way.

Example:

~~~yaml
selector:
  matchLabels:
    fleet.example.com/addons-enabled: "true"
  matchExpressions:
    - key: fleet.example.com/environment
      operator: In
      values:
        - dev
        - test
    - key: fleet.example.com/region
      operator: Exists
~~~

All requirements in a selector are combined with AND; the `values` inside a single `In` expression are options within that same condition. [Kubernetes Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

### 4.2. The NotIn trap with missing keys

Do not use:

~~~yaml
matchExpressions:
  - key: fleet.example.com/environment
    operator: NotIn
    values:
      - prod
~~~

and assume it equals "only dev and test." Under selector semantics, the case where the key is missing must also be accounted for; an unclassified cluster may not be excluded the way the author assumes.

If the goal is approved values, use `In`. If `NotIn` is truly needed while requiring the key to exist, add `Exists` and test the missing-key case.

An important test case is a cluster without `environment`. Do not test only dev and prod and conclude the selector is tight.

### 4.3. No arbitrary OR across all conditions

A selector is not a free-form boolean expression across arbitrary condition groups. You can use multiple generators to create different selection groups, but if two groups select the same cluster and produce the same Application name, overlaps must be handled.

For example, one group selects `region=eu` and another selects `env=dev`. A dev cluster in eu can belong to both. Do not assume the controller will merge two results according to business intent.

Verify uniqueness of Application output after combining generators.

## 5. Parameters passed into the template

Common parameters from the Cluster generator:

| Parameter | Usage |
|---|---|
| `name` | Cluster name in registration |
| `nameNormalized` | Normalized name form better suited for resource names |
| `server` | API server URL |
| `project` | Registration project scope if set, may be empty |
| `metadata.labels` | Label map on the registration Secret |
| `metadata.annotations` | Annotation metadata exposed per version mechanism |

Do not assume every internal annotation on a Secret is a stable template input. Some system-managed or action-triggering annotations may not be provided.

### 5.1. Using nameNormalized and server properly

~~~yaml
template:
  metadata:
    name: 'fleet-config-{{.nameNormalized}}'
  spec:
    destination:
      server: '{{.server}}'
      namespace: fleet-demo
~~~

If a cluster name contains characters like underscores, using `name` directly can produce an invalid Application name. `nameNormalized` helps sanitize names, but does not guarantee uniqueness after normalization.

You must also check total length after adding a prefix. A normalized parameter does not mean every subsequent string concatenation remains valid for every field.

### 5.2. Reading labels with slashes or hyphens

With Go Template:

~~~yaml
metadata:
  annotations:
    fleet.example.com/region: '{{ index .metadata.labels "fleet.example.com/region" }}'
~~~

Use `index` to read keys with special characters. If a label is required, the selector can require `Exists`; the template can also use `hasKey`/`fail` when a clear error message is needed.

`missingkey=error` does not turn every `index` call into a required check like direct field lookup. You must design the data contract and test missing/empty/type cases. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### 5.3. Project scope should not be used blindly

Do not blindly write `project: '{{.project}}'` and assume every registration has an appropriate project. This field may be empty or carry a scope the template author has not evaluated.

In this lab, the project is kept fixed. A project-scoped cluster is a management attribute that must be checked against the Application's project, allowed destinations, and actual credentials. A selector only chooses data; it does not bypass those constraints.

## 6. Local cluster and registration Secret

### 6.1. Why might a selector skip the local cluster?

The local cluster is the cluster where Argo CD is installed. By default, Argo CD can know about it without a separate cluster Secret like remote registrations.

When using a selector based on cluster Secret labels, that default local cluster may not match because there is no Secret carrying the corresponding labels. This is not a reason to open the selector to all clusters and bypass scoping.

A selector requiring only `argocd.argoproj.io/secret-type: cluster` typically excludes a default local cluster that lacks a Secret; however, if the local cluster already has its own Secret registration, do not infer that such a selector always means "remote only." [Local cluster in Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/#deploying-to-the-local-cluster).

### 6.2. When you want the local cluster in a labeled inventory

You can create or manage the local cluster registration using an Argo CD–supported mechanism, then apply the necessary labels to the corresponding Secret. The documentation describes options via UI, declarative setup, or CLI.

Do not create a Secret lacking connection configuration and treat it as a complete registration. Also do not copy remote cluster credentials into the local cluster just to populate metadata.

Registering or renaming a cluster can affect Applications using the cluster name. Inventory beforehand and practice in a lab while learning.

If the local cluster is not needed yet, keep it out of the target set with explicit conditions and record that in the report.

## 7. Lab: selecting opted-in non-production clusters

### 7.1. Illustrative inventory

Suppose Argo CD has the following real registrations:

| Cluster name | environment | region | team | addons-enabled |
|---|---|---|---|---|
| lab-eu-1 | dev | eu | team-a | true |
| lab-us-1 | test | us | team-a | true |
| prod-eu-1 | prod | eu | team-a | true |
| unclassified | Missing | eu | team-a | true |
| lab-disabled | dev | eu | team-a | false |

Goal: select only `lab-eu-1` and `lab-us-1`. If the environment only has one valid lab cluster, actual count expectations must be based on that environment's inventory rather than creating fake registrations.

To avoid unintended impact, prepare lab labels before the lab parent ApplicationSet exists. Do not change labels on a Secret watched by a production ApplicationSet just to "preview": the controller can react to inventory changes immediately when labels are edited.

### 7.2. Inspect registrations without dumping credentials

~~~bash
argocd cluster list --argocd-context lab

kubectl --context platform-lab -n argocd get secrets -l argocd.argoproj.io/secret-type=cluster --show-labels
~~~

The Kubernetes context `platform-lab` is the control cluster where Argo CD is installed, not necessarily all target clusters.

A standard Secret table shows names and labels without printing `data.config`. Cross-check registration names with servers using authorized admin tools; do not guess from random Secret names.

Clusters must be validly registered beforehand. Adding a cluster is a separate administrative task requiring appropriate credentials and permissions. [Cluster management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

### 7.3. Label the right lab Secret

After identifying the exact Secret of a lab cluster and verifying it does not affect other sets, for example:

~~~bash
kubectl --context platform-lab -n argocd label secret cluster-lab-eu-verified fleet.example.com/environment=dev fleet.example.com/region=eu fleet.example.com/team=team-a fleet.example.com/addons-enabled=true --overwrite
~~~

`cluster-lab-eu-verified` is an illustrative name; replace it with the verified real name. Do not run it verbatim and create a new Secret to match the example name.

In systems managing cluster Secrets from Git or another tool, edit labels at the authoritative management source so they are not overwritten. Do not alter `data.config` during the labeling step.

The identifying label `argocd.argoproj.io/secret-type: cluster` must be preserved according to valid registration configuration. Removing it to exclude a cluster from a generator can affect Argo CD's entire cluster recognition mechanism; use a separate opt-in label.

### 7.4. Declare the ApplicationSet

Save `cluster-fleet.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: cluster-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - clusters:
        selector:
          matchLabels:
            fleet.example.com/team: team-a
            fleet.example.com/addons-enabled: "true"
          matchExpressions:
            - key: fleet.example.com/environment
              operator: In
              values:
                - dev
                - test
            - key: fleet.example.com/region
              operator: Exists
        values:
          revision: main
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'fleet-config-{{.nameNormalized}}'
      labels:
        app.kubernetes.io/part-of: cluster-fleet
      annotations:
        fleet.example.com/cluster-name: '{{.name}}'
        fleet.example.com/region: '{{ index .metadata.labels "fleet.example.com/region" }}'
    spec:
      project: fleet-lab
      source:
        repoURL: https://github.com/example/fleet-lab.git
        targetRevision: '{{.values.revision}}'
        path: demo/config
      destination:
        server: '{{.server}}'
        namespace: fleet-demo
~~~

The repository URL is a placeholder. Replace it with a real source when running live. The sample does not enable child auto-sync so you can observe the Applications before deploying workloads.

Key points to read:

- The selector targets registration Secret metadata.
- Revision is passed under `values` and referenced with `.values.revision`.
- Each selected cluster generates one Application in the example's normal mode.
- Destination server pulls the exact URL of the cluster.
- Workload namespace is fixed to `fleet-demo` on each cluster.
- Project is fixed to `fleet-lab`, not taken directly from the registration's potentially empty `project` field.

### 7.5. Preview the target set

~~~bash
argocd appset generate cluster-fleet.yaml --argocd-context lab -o yaml
~~~

Expected output based on the illustrative inventory:

~~~text
fleet-config-lab-eu-1 → server of lab-eu-1, namespace fleet-demo
fleet-config-lab-us-1 → server of lab-us-1, namespace fleet-demo
~~~

Neither `prod-eu-1`, `unclassified`, nor `lab-disabled` appears.

Read name, server, project, and namespace alike. A preview with exactly two Applications pointing to the wrong two clusters is still wrong.

The `generate` command may require server connectivity and permissions; a network error is not a valid empty set. Preview does not deploy workloads and does not prove cluster credentials have sufficient permissions. [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

### 7.6. Cross-check the selector with Kubernetes

You can use the same selector semantics to view matching Secrets:

~~~bash
kubectl --context platform-lab -n argocd get secrets -l 'argocd.argoproj.io/secret-type=cluster,fleet.example.com/team=team-a,fleet.example.com/addons-enabled=true,fleet.example.com/environment in (dev,test),fleet.example.com/region' --show-labels
~~~

This result helps inspect the Secret inventory. It does not replace ApplicationSet output, because the template can still fail on names, parameters, or duplicate identifiers.

A default local cluster without a Secret does not appear in this Secret table. Reconcile that against the local cluster mechanism described earlier rather than calling it a `kubectl` bug.

### 7.7. Negative test cases before applying

Create copies of the file to preview different selectors:

| Test case | Expectation |
|---|---|
| Change `In` to `dev` only | Only matching dev clusters are selected |
| Add `region=eu` condition | Narrows the set by region |
| Remove opt-in label from selector | May expand the set; check the increased list |
| Use `NotIn prod` without requiring `environment` to exist | Risk of selecting `unclassified` |
| Select a non-existent region | Empty set that requires explanation |
| Open to `clusters: {}` | Set may unintentionally include many clusters and the local cluster |
| Two overlapping generators | Must check for duplicate Application names |
| Different cluster names normalizing identically | Must detect output collision |

There is no need to edit live labels to run these selector cases. Editing a proposed copy and running `generate` avoids altering inventory watched by another parent.

If you need to test label changes, use a dedicated lab inventory only when certain no live controller will cause unplanned impact.

## 8. From preview to real deployment

### 8.1. Project and cluster preconditions must be ready

Before applying the parent:

~~~text
Project fleet-lab already exists.
Workload repository is allowed by the project and readable.
Every selected server is within allowed destinations.
Namespace fleet-demo already exists on each cluster or has a reviewed creation mechanism.
Workload resource kinds are allowed.
Deployment credentials have necessary permissions, not exceeding need.
No Applications with conflicting names/ownership exist.
~~~

The Cluster generator does not automatically create projects, namespaces, credentials, or cluster connections.

AppProject is a control layer independent of the selector. A label selecting a cluster does not grant permission to deploy into every namespace of that cluster. [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 8.2. Simple lab workload

The repository can contain `demo/config/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: fleet-demo-settings
data:
  message: "hello-fleet"
~~~

Do not hardcode a namespace in the source so each Application uses its designed destination namespace.

Across multiple clusters, identically named ConfigMaps on different clusters are distinct resources. If two Applications target the same cluster/namespace/name, check for management contention.

### 8.3. Apply parent and verify layer by layer

Once preconditions are verified in the lab:

~~~bash
kubectl --context platform-lab apply -f cluster-fleet.yaml

kubectl --context platform-lab -n argocd get applicationset cluster-fleet -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=cluster-fleet
~~~

Cross-check each child's owner reference and destination. Labels are convenient for lookup, not a replacement for verifying ownership when in doubt.

Because children do not have auto-sync enabled, workloads do not appear automatically just because Applications were generated. When ready to test deployment, diff and sync the specific lab Application, then inspect the ConfigMap on the right target cluster using its corresponding context.

Do not use `platform-lab` to read remote workloads and conclude a resource is missing. The control context and target cluster context must be recorded explicitly.

## 9. Passing values by cluster group

The Cluster generator can pass additional values:

~~~yaml
generators:
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/environment: dev
          fleet.example.com/addons-enabled: "true"
      values:
        revision: main
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/environment: test
          fleet.example.com/addons-enabled: "true"
      values:
        revision: release-lab
~~~

Template uses:

~~~yaml
source:
  targetRevision: '{{.values.revision}}'
~~~

Groups must be designed not to overlap if they produce the same Application name per cluster. In the example, `environment` is single-valued, so the two equality conditions `dev`/`test` are disjoint by contract.

If `values` come from annotations or labels, anyone allowed to edit that metadata gains influence over the source revision. Review metadata edit permissions and allowed revisions, not just the selector.

Do not omit the `values.` prefix when accessing. `.revision` and `.values.revision` are two separate data paths.

## 10. Dynamic labels, Kubernetes versions, and reliability

Some versions/configurations support automatically populating cluster information into labels when the corresponding mechanism is enabled, such as the Kubernetes version label described in the Cluster generator documentation.

When using version as a selector:

- Identify which component retrieves and updates the label.
- Verify the actual value format.
- Understand that an `In` selector compares values literally and does not perform semver comparisons automatically.
- Test behavior when a cluster upgrades or temporarily loses connectivity.
- Do not use a stale label as the sole proof of cluster capability.

For example, selecting a specific version string does not mean "every version greater than that version." If complex compatibility rules are needed, maintain an explicitly managed inventory or set-calculation mechanism.

Similarly, `region` and `environment` labels are not automatically verified against cloud infrastructure. Selector reliability depends on inventory reliability.

## 11. Changing labels can change Application lifecycle

### 11.1. Adding the opt-in label

A new cluster matching the selector can result in a new Application. If the child template enables auto-sync, workloads can be deployed without manual Application creation.

Therefore, a label change must be reviewed as a deployment set change, not merely metadata.

### 11.2. Removing a label or changing its value

A cluster that no longer matches may leave the generated Application set. If policy allows deletion, the child may be deleted and workload lifecycle depends on related finalizers/configuration.

Do not test removing labels on a cluster with real workloads without assessing impact. Merely "falling out of the selector" does not mean everything running is automatically preserved.

A policy like `create-update` can prevent the controller from deleting children due to set changes, but does not mean pausing children or blocking every deletion path through the parent. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### 11.3. Preserve is not backup

`preserveResourcesOnDeletion: true` in the sample supports opting to keep workloads by not adding the resources finalizer to corresponding new Applications. Inspect live children; do not assume changing the field later strips all older finalizers.

Even when workloads are preserved, namespace deletion, storage policies, or other operations can still delete resources. [ApplicationSet lifecycle](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

### 11.4. Deleting cluster registration differs from removing an opt-in label

Do not delete a cluster Secret or unregister a cluster to temporarily pause rollouts. Doing so can break management connectivity, affect multiple Applications, and complicate recovery.

Use a set change or policy suited to the goal along with a clear lifecycle plan. Do not use a broad inventory change to address pausing a single application.

## 12. Permission boundaries and inventory ownership

Anyone or any tool able to modify cluster Secret metadata can influence the ApplicationSet target set. Inventory:

~~~text
Who can register or delete clusters?
Who edits labels/annotations?
Who manages the declarative source for Secrets?
Who has permission to edit ApplicationSet selectors/templates?
Who manages projects and cluster credentials?
Who can attach opt-in labels to production or management clusters?
~~~

A `team` label is not a Kubernetes authorization mechanism. A cluster labeled `team-a` whose credential still holds cluster-admin permissions requires appropriate project, admission, and credential layers to bound impact.

Likewise, a project-scoped registration does not automatically downgrade the token inside the credential. Metadata scope and execution permissions are two separate things.

ApplicationSet data sources carry high blast radius, especially if the template lets data select broad projects or destinations. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 13. Layer-by-layer diagnostics

| Symptom | What to check |
|---|---|
| No clusters selected | Are labels on the right Secret? Is the selector too strict? |
| Unclassified clusters selected | `NotIn`/missing-key conditions, opt-in label |
| Local cluster missing | Does it have its own Secret? Does the selector require labels? |
| Local cluster appears unexpectedly | Empty selector or local already has a labeled Secret |
| Right Secret but wrong server output | Registration data, template server/name, override source |
| Invalid/duplicate Application name | `nameNormalized`, prefix, length, normalized collisions |
| Preview right but sync fails | Project, source, connectivity, credentials, namespace, admission |
| Label changed then reverted | Git/another operator manages the metadata |
| Label removed but child remains | Delete policy, reconciliation, or ownership |
| Version label not as expected | Auto-label mechanism, format, update timing |
| Multiple children point to same target | Duplicate registration, generator overlap, template identity |
| Remote ConfigMap not visible | Are you reading the right target cluster context? |

When investigating, read only necessary metadata using authorized admin tools; do not print full `data.config` or tokens.

A connection error does not mean the selector is wrong. Conversely, a preview listing Applications does not prove clusters are reachable.

## 14. Evidence bundle and closing the lab

A selector or inventory change should include:

~~~text
Parent ApplicationSet and revision:
Client/server versions:
Relevant cluster registrations list:
Labels used and owner:
Selector before/after:
Expected cluster set:
Previewed Application set:
Applications newly created / no longer generated:
Project and destinations:
Effective update/delete policy:
Reviewed finalizers/lifecycle:
Live result after apply:
Unverified parts:
~~~

Record excluded clusters and reasons as well. Capturing only the two selected clusters can miss an extra production cluster that was also picked up.

If only previewing, no new parent/children are created by that command. If applied live, inventory Applications and workloads before deletion. You can keep children by choosing to orphan the lab parent when that is an intentional goal, though remaining children can still be managed by Argo CD.

Restore lab labels only after evaluating any ApplicationSets using them. Do not delete the cluster-identifying label or registration credentials as routine metadata cleanup.

## 15. Self-check questions

1. Where does the Cluster generator selector read labels from?
2. Do labels on a Node automatically become cluster labels in Argo CD?
3. How do Secret name, cluster name, and server URL differ?
4. Why is `NotIn prod` not equivalent to selecting only dev/test?
5. How do `matchLabels` and `matchExpressions` combine within the same selector?
6. What problem can two overlapping generators cause?
7. How does a default local cluster without a Secret affect selectors?
8. Does `nameNormalized` guarantee uniqueness and validity for every metadata field?
9. What deployment impact can adding an opt-in label cause?
10. Why should you not delete a cluster registration to pause rollouts?
11. Does a preview with the right target set prove credentials have sufficient permissions?
12. Why must anyone modifying inventory be included in the GitOps authorization model?

The lab meets its goal when learners select the right cluster set with explicit conditions, explain excluded cases, and verify both Application output and downstream deployment boundaries.

## Reference Documentation

Stable links may update across releases. Check your current Argo CD version and cluster registration mechanism, especially regarding the local cluster, exposed metadata, and auto-labeling features.

- [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/)
- [Declarative cluster setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters) and [cluster management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/)
- [Kubernetes labels and selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)
- [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/) and [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/) and [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
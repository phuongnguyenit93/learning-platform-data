# Establishing Naming, Labeling, Ownership, and Runbook Conventions

An easy-to-operate GitOps repo helps readers answer quickly: which application is this, which environment and cluster does it run in, who is responsible, where does the real config live, and what should be done during an incident? Names, metadata, ownership, and runbooks must connect together instead of becoming four independent lists.

In the **DEVOPS_ARGO_CD** module, Git stores desired state and Argo CD reconciles with Kubernetes. Good conventions make it easier to inspect diffs, pick the right Application, locate workloads, and handle drift or rollbacks with the right scope. They also prevent organizational changes like transferring ownership from accidentally renaming resources or altering live selectors.

This lesson uses service `checkout`, environment `dev`, cluster ID `c001`, and owner `team-checkout`. The prefix `platform.example.com/`, repo URLs, GitHub teams, and runbook URLs are examples only; replace them with your organization's values before adopting. Internal limits suggested here are illustrative design choices, not universal API limits.

## 1. Start from an Identity Mapping

Clearly define which names represent a service, which represent a deployment instance, and which are management objects.

| Concept | Example | Role |
|---|---|---|
| Stable Service ID | `svc-0042` | Long-term cross-reference across catalogs, repos, and ops systems |
| Service slug | `checkout` | Short readable name used in paths and resource names |
| Argo CD Application | `checkout-dev-c001` | A delivery configuration targeting a specific environment/cluster |
| AppProject | `team-checkout-dev` | Scoped grouping of repos/destinations/resources and Argo CD permissions |
| Workload namespace | `checkout-dev` | Scope for namespaced resources on the target cluster |
| Cluster ID | `c001` | Cluster lookup key, not the API URL |
| Owner team | `team-checkout` | Team currently responsible for operations |
| Runbook ID | `rb-checkout` | Reference to operational instructions |

The Service ID should remain stable when on-call rotations or owners change. Owner team names should not be embedded in every resource name if ownership can change frequently. Similarly, do not embed application versions in Application names just to signify a new release; revisions/images/version metadata belong in their own places.

Application name, namespace, and cluster are not the same identifier. The same `checkout-dev` namespace can exist in two different clusters. During operations, always verify both cluster ID/server and namespace rather than selecting a target from a familiar name alone.

## 2. Choose Short, Stable, Uniquely Scoped Naming Patterns

A simple pattern for Applications is `<service>-<environment>-<cluster-id>`:

```text
checkout-dev-c001
checkout-staging-c002
checkout-prod-c003
```

An AppProject pattern could be `<team>-<environment>`; a namespace pattern could be `<service>-<environment>` when each service has its own namespace. These are choices an organization must standardize on, not mandatory Argo CD formulas.

Illustrative internal conventions:

- Use lowercase letters, digits, and hyphens for slugs forming resource names.
- Pick a single environment vocabulary: `dev`, `staging`, `prod`; do not mix `production`, `prd`, and `prod` depending on the author.
- Keep Application names within a short budget, such as 50 characters per team convention, and check limits of downstream consumers.
- Names must be unique within the Argo CD instance and namespace in use per installation; with multiple instances, the catalog must also record instance ID.
- Do not use timestamps, tickets, or individual people's names as mandatory parts of stable operational names.

Check names **after rendering**. Helm charts may prepend release names to workload names; Kustomize may add prefixes/suffixes; ApplicationSets may concatenate cluster and service names. Short individual pieces do not guarantee the final result is valid or collision-free.

Changing an Application's `metadata.name` usually creates a new object and drops the old one, rather than simply changing a display label. If the old object has finalizers or a parent source has prune enabled, renaming can affect workload lifecycles. Renaming a folder while output keeps the same `metadata.name` means something else; compare resulting manifests before deciding.

## 3. Keep Required Labels Small and Controlled by a Vocabulary

Kubernetes recommends the `app.kubernetes.io/*` label set. You can combine them with your own prefix for organizational data:

| Key | Example | Meaning |
|---|---|---|
| `app.kubernetes.io/name` | `checkout` | Application/service name |
| `app.kubernetes.io/part-of` | `commerce` | Larger system the service belongs to |
| `app.kubernetes.io/component` | `api` | Architectural component when differentiation is needed |
| `app.kubernetes.io/version` | `1.4.2` | Declared application version per release workflow |
| `platform.example.com/service-id` | `svc-0042` | Stable service ID |
| `platform.example.com/environment` | `dev` | Environment of this deployment |
| `platform.example.com/cluster-id` | `c001` | Target cluster per catalog |
| `platform.example.com/owner` | `team-checkout` | Current operational owner |

Do not force every resource to carry every label when the meaning does not fit. For example, a shared platform configuration's version may differ from a service's version; `cluster-id` on an Application is only desired metadata that must be verified against the real destination.

Labels used to group/select objects should have short, stable values. URLs, long emails, instructions, or JSON do not belong in label values. Kubernetes restricts key/value syntax; values are capped at 63 characters with a restricted character set. Quote boolean-like or numeric values as strings in YAML.

Standard keys are conventions for tool interoperability; they do not grant permissions or automatically make an app Healthy. See [Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/) and [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Specify which keys are required on Applications, which are required on workloads, and which live only in the catalog. A minimal, consistently maintained label set is easier to operate than many keys lacking a reliable update mechanism.

## 4. Annotations Are for Links and Long Information

Example metadata on an Application:

```yaml
metadata:
  name: checkout-dev-c001
  namespace: argocd
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    platform.example.com/service-id: svc-0042
    platform.example.com/environment: dev
    platform.example.com/cluster-id: c001
    platform.example.com/owner: team-checkout
  annotations:
    link.argocd.argoproj.io/runbook: https://ops.example.com/runbooks/checkout
    link.argocd.argoproj.io/dashboard: https://metrics.example.com/d/checkout
    platform.example.com/catalog-path: catalog/services/checkout.yaml
```

`link.argocd.argoproj.io/{name}` is the mechanism Argo CD uses to display UI links on resources. It does not check whether runbook content is accurate or whether the on-call engineer has access to the dashboard. Test links and access permissions during operational drills. See [Annotations and Labels used by Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/annotations-and-labels/).

| Information | Appropriate place |
|---|---|
| Owner slug for filtering lists | Label |
| Runbook/dashboard links | Annotation |
| Long description of responsibilities or scope | Catalog or documentation |
| Ticket for current change | PR/commit or annotation if standardized |
| Passwords, tokens, private keys | Secret management system, not metadata |

Do not embed access tokens in query strings of runbook/dashboard URLs. Operational links should point to resources protected by an authentication system, not carry credentials for anyone opening the link.

## 5. Organizational Metadata Differs from Resource Tracking and ownerReferences

Multiple types of "owners" appear together with different meanings:

| Mechanism | Which question does it answer? |
|---|---|
| Label `platform.example.com/owner` | Which team owns operations? |
| CODEOWNERS | Which team/person is requested to review a Git path? |
| Argo CD tracking metadata | Which Application/instance tracks this resource? |
| Kubernetes `ownerReferences` | Which object is the owner for controller/garbage collection relationships? |
| Argo CD/Kubernetes RBAC | Who can actually perform which actions? |

Changing an owner label does not transfer Kubernetes ownership, change SSO permissions, or create RoleBindings. Conversely, deleting ownerReferences or tracking metadata to "switch teams" can alter resource lifecycles in ways unrelated to organizational charts.

Argo CD uses annotation or label tracking methods depending on configuration. Current docs describe annotation tracking as the default, though you must inspect live configuration and upgrade history for your installation. With label tracking, `app.kubernetes.io/instance` can collide with other tools or hit length limits.

Therefore, do not use the instance label as the owner team. Do not manually copy `argocd.argoproj.io/tracking-id` from another resource into shared templates. Nor should you manually add/remove tracking annotations just to make the resource tree look right without a management handover plan. See [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

If multiple Argo CD instances access the same cluster, design proper scopes and instance identification mechanisms. Identical label names do not prevent two systems from managing the same resource.

## 6. Store Authoritative Owner Decisions in a Catalog

A service record can store non-sensitive organizational data:

```yaml
schemaVersion: 1
service:
  id: svc-0042
  slug: checkout
  partOf: commerce
  owner: team-checkout
  escalationGroup: commerce-oncall
  runbookId: rb-checkout
  runbookPath: docs/runbooks/checkout.md
  runbookUrl: https://ops.example.com/runbooks/checkout
  deploymentInstances:
    - application: checkout-dev-c001
      argocdInstance: management-primary
      project: team-checkout-dev
      environment: dev
      clusterId: c001
      namespace: checkout-dev
      sourcePath: workloads/checkout/overlays/dev-c001
```

This is an illustrative catalog schema, not a Kubernetes custom resource understood automatically by Argo CD. Do not apply this document directly. If you want to generate Applications/labels from the catalog, a defined tool or template is needed; simply placing the file in a repo creates no automatic sync.

Use the catalog as the source of truth for ID/owner/runbook, then render metadata or validate via CI. In this lesson's example, YAMLs are cross-checked against the record; they have no hidden auto-update when the catalog file changes.

An owner should be a stable group with a way to page on-call responders, rather than an individual who may leave or switch teams. `escalationGroup` must map to a real contact group in internal systems; a label holding a slug does not prove someone is on call.

Specify owner responsibilities: incident response, reviewing scoped changes, confirming rollbacks/data impact, maintaining the runbook, and coordinating with platform when errors cross boundaries. The platform team can own clusters/Argo CD without implicitly owning business logic for every service.

## 7. Organize Paths and CODEOWNERS Around Real Responsibilities

Repo example used for this lesson:

```text
platform-gitops/
├── .github/
│   └── CODEOWNERS
├── catalog/services/checkout.yaml
├── projects/team-checkout-dev.yaml
├── applications/checkout/dev-c001.yaml
├── workloads/checkout/
│   ├── base/
│   │   ├── kustomization.yaml
│   │   └── configmap.yaml
│   └── overlays/dev-c001/kustomization.yaml
└── docs/runbooks/checkout.md
```

When using GitHub, an illustrative CODEOWNERS file might be:

```text
* @example/platform
/workloads/checkout/ @example/checkout
/catalog/services/checkout.yaml @example/checkout @example/platform
/docs/runbooks/checkout.md @example/checkout @example/platform
/projects/ @example/platform
/applications/ @example/platform
/.github/CODEOWNERS @example/platform
```

Organization/team names must be replaced with real teams holding valid permissions. Specific patterns go after the default pattern; GitHub uses the last matching pattern. Protect CODEOWNERS itself so workload editors cannot simply alter who reviews their own changes.

CODEOWNERS automatically requesting reviews does not mean every PR requires approval. Corresponding branch protection/ruleset rules must be configured. Multiple owners on one line also do not automatically require approval from **all** listed teams; if both app and platform reviews are required, configure appropriate approval rules and verify real behavior. See [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

In this example, Applications/AppProjects are reviewed by platform because changing source, destination, or project can alter delivery scope. The app team reviews workloads and runbooks. This is one responsibility split for this repo; another organization may split differently while still controlling permission-impacting fields.

With other Git platforms, use equivalent ownership/review mechanisms and check their specific syntax; do not copy GitHub CODEOWNERS and assume every detail works identically.

## 8. Bind Conventions into Real AppProjects and Applications

The lab project only needs to permit ConfigMaps in the application namespace. `projects/team-checkout-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-checkout-dev
  namespace: argocd
  labels:
    platform.example.com/owner: team-checkout
spec:
  sourceRepos:
    - https://git.example.com/platform/platform-gitops.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: checkout-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

The owner label on the project helps find the responsible team; permission to use the project still requires Argo CD RBAC, and target credentials still require Kubernetes RBAC. Do not attach an owner team label and conclude a group with the same name is allowed to sync.

`applications/checkout/dev-c001.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: checkout-dev-c001
  namespace: argocd
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    platform.example.com/service-id: svc-0042
    platform.example.com/environment: dev
    platform.example.com/cluster-id: c001
    platform.example.com/owner: team-checkout
  annotations:
    link.argocd.argoproj.io/runbook: https://ops.example.com/runbooks/checkout
    platform.example.com/catalog-path: catalog/services/checkout.yaml
spec:
  project: team-checkout-dev
  source:
    repoURL: https://git.example.com/platform/platform-gitops.git
    targetRevision: '<WORKLOAD_COMMIT_SHA>'
    path: workloads/checkout/overlays/dev-c001
  destination:
    server: https://kubernetes.default.svc
    namespace: checkout-dev
```

Replace SHA and URLs with real data. Cluster `c001` in the lab is intentionally mapped to Argo CD's local cluster; the cluster-id label does not create that mapping and does not change destination. If using a remote cluster, update server appropriately in project/Application and verify registration and credentials.

The Application does not enable automated sync so diffs can be checked prior to deployment. The runbook must describe the actual active policy; if auto-sync, selfHeal, or prune is enabled later, documentation must be updated with that change.

Metadata on the Application CR is not automatically copied down to ConfigMaps, Deployments, or Pods. It must be declared in workload sources or rendering tools; otherwise, searching Applications by owner works while searching workloads by owner may return nothing.

## 9. Propagate Labels to Workloads Without Unintended Selector Changes

`workloads/checkout/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
data:
  releaseMarker: v1
```

`workloads/checkout/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

Overlay `workloads/checkout/overlays/dev-c001/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
labels:
  - pairs:
      app.kubernetes.io/name: checkout
      app.kubernetes.io/part-of: commerce
      platform.example.com/service-id: svc-0042
      platform.example.com/environment: dev
      platform.example.com/cluster-id: c001
      platform.example.com/owner: team-checkout
    includeSelectors: false
    includeTemplates: true
```

Check the `labels` feature against the exact Kustomize version repo-server uses. These flags distinguish labels on metadata, Pod templates, and selectors. Do not switch to `commonLabels` or set `includeSelectors: true` just so "labels appear everywhere." See [Kustomize labels](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/labels/).

With the lab ConfigMap, labels appear on metadata. If the overlay applies to a Deployment/StatefulSet, `includeTemplates: true` also puts labels into the Pod template. Changing the owner then can trigger a new Pod rollout even without editing selectors. If you do not want owner changes to cause rollouts, configure a separate owner label group with `includeTemplates: false` or keep owner at resource/catalog level; document the Pod-search trade-off.

Deployment selectors in `apps/v1` are immutable after creation. Therefore, do not put owner team, release version, or on-call schedule into selectors just for convenient filtering. Use stable identifying keys suited to the workload and inspect selectors/Pod templates after rendering. See [Deployment selector](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#label-selector-updates).

Also check whether Service, NetworkPolicy, ApplicationSet, or RollingSync selectors use the labels being edited. Changing owner/environment can alter target sets or orchestration if those systems select on those labels. Never treat all labels as purely decorative.

## 10. Runbooks Must Be Specific Enough for Incidents

A useful runbook must specify application identity, where to read desired state, who is authorized to act, how to triage failures, and recovery verification criteria. Do not merely write "go to Argo CD and hit sync."

Compact template for `docs/runbooks/checkout.md`:

```markdown
# Checkout — Operational Runbook

Service ID: svc-0042
Owner: team-checkout
Escalation group: commerce-oncall
Application: checkout-dev-c001
AppProject: team-checkout-dev
Argo CD instance: management-primary
Cluster ID: c001
Workload namespace: checkout-dev
Desired source: workloads/checkout/overlays/dev-c001
Current policy: manual sync; check live policy before acting

## Before Acting

Confirm cluster ID/server, namespace, Application, and revision.
Use an authorized identity; never paste credentials into tickets or chat.
Identify the source owning the Application: declarative file, root app, or ApplicationSet.

## Gather Status

~~~bash
argocd app get checkout-dev-c001
argocd app diff checkout-dev-c001
argocd app resources checkout-dev-c001
kubectl --context management -n checkout-dev get configmap checkout-settings
~~~

## Failure Triage

Render/source: inspect repo, SHA, path, and rendering tool.
Project/permissions: read repo/destination/kind errors, or Forbidden from target API.
Drift: compare desired/live and determine if changes are authorized or unplanned.
Workload: for real services, check health, events, probes, and dependencies.

## Deploy or Restore Configuration

Select an owner-confirmed revision; update Git at the owning source.
Inspect diff before syncing; check prune and stateful resources.
Sync within delegated permissions, then verify live resources and serving signals.
Reverting manifests does not automatically restore databases or deleted data.

## When Unable to Proceed

Escalate to commerce-oncall; for cluster/Argo CD errors coordinate with the platform team.
Record timestamp, instance, Application, revision, and non-sensitive errors.
Do not strip finalizers or widen permissions just to clear an error status in the UI.

## Wrap-Up

Confirm desired/live state and application signals match.
Bring emergency changes back to Git, log remaining exceptions, and update the runbook if steps were missing.
```

`management` in the template is the confirmed context for the lab cluster. For production, the runbook must specify a reliable context/server mapping and verification procedure, rather than relying on any context name as proof the right cluster was selected.

Runbooks for real services also need health endpoints, dashboards, logs/tracing, data dependencies, observation windows, rollback approvers, and business-impact verification steps. Do not treat reading a lab ConfigMap as criteria that an API is serving properly.

Clearly state stop conditions and escalation triggers: RBAC errors, unclear Git source, diffs deleting data, or actions exceeding delegated authority. A runbook should help on-call responders know when they have enough evidence to act and when to coordinate with another owner.

## 11. Pre-Merge Validation Rules

Checks should cover both schema and semantics, based on rendered output rather than only individual base/overlay files.

| Check | Example error to catch |
|---|---|
| Patterned, unique names | Two generators both produce `checkout-dev-c001` |
| Required labels have valid values | Empty owner, environment spelled `production` outside vocabulary |
| Labels consistent with spec | Label says dev while destination is a prod namespace |
| Catalog has a real owner | Owner slug no longer maps to an operational team |
| Runbook exists and links work | File moved path, stale URL, or missing access to open link |
| Render scope accurate | Label transformer accidentally injects owner into selectors |
| Proper reviewer coverage | Project/source/destination modified without platform review |
| Lifecycle explained | Renaming an Application triggers unintended creation/deletion |

From the lab repo root, inspect Kustomize output and validate schema against the test cluster:

```bash
kubectl kustomize workloads/checkout/overlays/dev-c001
kubectl --context management apply --dry-run=server --validate=strict \
  -k workloads/checkout/overlays/dev-c001 -n checkout-dev
kubectl --context management apply --dry-run=server --validate=strict \
  -f applications/checkout/dev-c001.yaml
```

The namespace must exist for server-side dry-run to run appropriately. Dry-run does not replace checking Argo CD project policy, CODEOWNERS, or runbook links. Valid rendered output also does not prove owner/catalog semantics are accurate.

If CI reads the catalog to validate owners, use a strict schema and report specific errors such as "owner not in team list," "Application name mismatches deployment instance," or "runbook path does not exist." Avoid auto-fixing metadata in bulk and merging without reviewers seeing the impact.

An exception requires a reason, owner, scope, and review expiration. If all legacy apps are permanently exempted from all rules, the catalog remains unreliable for operations.

## 12. Lab: Verify Metadata on Both Application and Live Resources

Prepare test cluster c001 with Argo CD in namespace `argocd`, workload namespace `checkout-dev`, readable repo/credentials, and ConfigMap management permissions. In the lab, context `management` points to this cluster.

```bash
kubectl --context management config current-context
kubectl --context management create namespace checkout-dev
```

If the namespace already exists, verify scope and skip creation. Commit workloads/catalog/runbook first, obtain the real SHA containing workload output, then fill in the Application's `targetRevision`. In a monorepo, an Application can pin a commit that already contains the workload without requiring the Application file itself to hold the SHA of the very commit being created.

Create the project/Application from the prepared files:

```bash
kubectl --context management apply -f projects/team-checkout-dev.yaml
kubectl --context management apply -f applications/checkout/dev-c001.yaml
argocd app diff checkout-dev-c001
argocd app sync checkout-dev-c001
argocd app wait checkout-dev-c001 --sync --timeout 120
```

Verify management labels and workload labels with two separate commands:

```bash
kubectl --context management -n argocd get applications \
  -l platform.example.com/owner=team-checkout \
  -L platform.example.com/environment,platform.example.com/cluster-id
kubectl --context management -n checkout-dev get configmaps \
  -l platform.example.com/service-id=svc-0042 \
  -L platform.example.com/owner,platform.example.com/environment
```

Expect both Application `checkout-dev-c001` and ConfigMap `checkout-settings` to carry owner/environment/cluster-id per convention. Cross-check the Application's actual destination against the catalog; matching cluster-id labels alone do not prove the target is right.

Open the runbook link from the UI once the example URL has been replaced with your organization's real publishing location. If docs live only in the repo, provide a stable, accessible link for on-call responders; simply having a file in Git does not make `ops.example.com` work.

Record the Application and ConfigMap UIDs before the ownership transfer exercise in the next section. This evidence distinguishes metadata updates from deleting/recreating objects of the same name.

## 13. Transferring Owners or Changing Conventions While Keeping Lifecycle Clear

Suppose the service transfers from `team-checkout` to `team-commerce-runtime`. Do not rename the Application to a new name just because a new team took over management. Service ID, deployment identity, and destination can remain unchanged if deployment scope did not change.

A handover change should include:

1. The new owner confirms responsibility, on-call coverage, and working escalation routes.
2. Update catalog, Application/AppProject/workload labels, and runbook links as needed.
3. Update CODEOWNERS, Git permissions, and matching review rules.
4. Review Argo CD/SSO/Kubernetes permissions separately if access is transferred; owner labels do not perform that step.
5. Render and inspect diffs for selectors/Pod templates and any relevant ApplicationSet selectors.
6. Deploy metadata, verify UID/resources, query by the new owner, and verify finding the runbook.
7. Revoke old owner access per handover decision without deleting shared credentials out of scope.

In the lab repo, commit the workload label change first, then update the Application to pin the new SHA while aligning metadata/catalog to the same owner. After syncing, confirm the ConfigMap retained its old UID and received the new owner label. The Application CR must also keep its UID when only metadata/spec are updated under the same name/namespace.

If the workload is a Deployment, a new label in the Pod template can trigger a rollout; check whether that is intended. If owner was in the old selector, do not blindly push a label change: plan a dedicated selector/resource migration, because Deployment selectors cannot be updated in place.

When renaming a service or restructuring a repo, separate the tasks: path change, display slug change, resource rename, and ownership transfer. Changing a path can break Argo CD rendering if the Application is not updated; renaming resources can cause create/delete; mishandling tracking can cause overlapping management. Each task needs its own diff and verification criteria.

When rolling back a metadata change, examine real permissions and actual handed-over responsibilities. Reverting a label does not automatically restore team responsibilities or access permissions to their prior state.

## 14. Periodic Auditing and Useful Convention Criteria

Generate reports from Applications and the catalog to catch missing owners, mismatched labels, or stale runbooks. Read only required fields; do not dump Cluster Secret credentials to generate a metadata report.

A quick query for Applications belonging to the commerce system:

```bash
kubectl --context management -n argocd get applications \
  -l app.kubernetes.io/part-of=commerce \
  -L platform.example.com/service-id,platform.example.com/owner,platform.example.com/environment,platform.example.com/cluster-id
```

This result includes only objects carrying the `part-of` label; it will not find objects missing the very label used to filter. Therefore, also reconcile against the full in-scope Application list and authoritative catalog. Accounts restricted by Argo CD RBAC may also see only part of the inventory.

| Sign | What needs fixing |
|---|---|
| Application has owner but Pods/resources do not | Metadata rendering/propagation mechanism is undefined |
| Runbook link opens but points to wrong app | Identity mapping and runbook content |
| Owner team no longer exists | Catalog, escalation, and related access rights |
| Dev label yet prod destination | Misconfiguration with deployment impact; fix per real scope |
| Changing owner fails sync with immutable selector | Label convention leaked into selectors; plan design fix |
| CODEOWNERS file exists yet PRs bypass review | Branch protection/ruleset or ownership path not enforced |
| Two Applications point to same resource | Deployment identity, tracking, and owning source must be resolved |
| Resource tree looks right yet owner label is wrong | Technical tracking does not substitute for catalog accuracy |

Conventions are useful when someone unfamiliar with a service can still locate the right Application, confirm the exact cluster/namespace, find the real owner, open the runbook, and understand deploy/recovery steps within their delegated scope. Auditing should repeat whenever owners change, repos change, clusters are added, or service topologies shift.

A small set of conventions, verified on rendered output and tied to real responsibilities, provides far more lasting value than a pretty naming list. Keep identities stable, separate descriptive metadata from permissions and tracking, and use labs and operational drills to prove the information helps responders act accurately.
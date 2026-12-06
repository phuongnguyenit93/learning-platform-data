# Evaluating Reproducibility When Multiple Revisions Change Together

With an Application that has multiple sources, the question "which commit was deployed?" is usually not enough. A single manifest generation pass may use commits from multiple Git repositories, a chart version, separate values, and dependencies outside the source list. To reproduce a result, you need to record the complete set of inputs actually used.

This lesson helps you distinguish requested refs from resolved revisions, recognize intermediate combinations when sources change independently, and build promotion, verification, and rollback workflows around a revision set.

The hands-on example uses only two ConfigMaps to observe compatibility between sources. Labels like `A1`, `A2`, `B1`, `B2` are shorthand names in this lesson and must be replaced with real commits when practicing.

## 1. Distinguish three levels of reproducibility

| Level | Question to answer |
| --- | --- |
| Input reproducibility | Can the exact selected sources, revisions, and parameters be retrieved again? |
| Manifest reproducibility | Do those inputs produce Kubernetes resources with the same semantics? |
| Runtime behavior reproducibility | Do workloads, data, and external systems behave as they did previously? |

Pinning commits is an important foundation, yet it does not solve every level. The same commit may reference a mutable remote base; the same Deployment YAML may use an overwritten image tag; the same image may connect to a database whose schema has changed.

In this lesson, evaluating reproducibility starts with inputs and manifests. Restoring application behavior also requires planning around data, external services, and compatibility testing.

Do not use `Synced` status as sole proof. It indicates the comparison result between desired and live per configuration; it does not confirm all inputs were preserved or that the source set was validated for business semantics.

## 2. Treat a render pass as an ordered set of sources

Inputs can be described as:

~~~text
Source 1: repository + path/chart + requested ref + resolved revision
Source 2: repository + path/chart + requested ref + resolved revision
...
Parameters: values, image overrides, patches, release name, namespace
Tools: Helm/Kustomize/plugins and options affecting rendering
Dependencies: remote bases, chart dependencies, external artifacts
~~~

With two sources, denote the selected revision set as:

~~~text
R = (A1, B1)
~~~

This is a tuple, not a concatenation of two branch names into a new Git revision. Keep both source identity and order so you know which element belongs to which source.

Argo CD generates manifests from sources and combines them. If two sources produce the same resource identity, the later source takes precedence with a corresponding warning. Therefore, source order can also affect the outcome. See [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Do not record merely a detached list of hashes. A hash must accompany its repository, path/chart, and role. Reordering sources without changing hashes can still change which resource is selected when duplicates exist.

## 3. Requested ref differs from resolved revision

| Declaration | Meaning | Additional record needed |
| --- | --- | --- |
| `targetRevision: main` | Tracks a Git branch head | Actual commit at comparison or sync time |
| `targetRevision: v1.4.2` on Git | Tracks a Git tag | Commit the tag points to |
| Full Git commit SHA | Selects specific Git content | Repository and ability to retrieve that commit |
| Chart version `1.4.2` | Selects a chart package | Package source and retention/immutability policy |
| Chart version range | Selects a version matching constraints | Actual version selected |

Branches or tags can change meaning. A full commit pin fixes Git content identity, though parameter overrides can still affect output. Strategies are described in [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

For example, `main` is a tracking request; `a1b2...` is the resolved result at a point in time. A report recording only "main" is insufficient to reproduce a deployment after the branch advances.

Identical tag names across two repositories do not create an atomic relationship either. `v2.0.0` in source A and `v2.0.0` in source B may be created at different times and never tested together.

## 4. How do intermediate combinations appear?

Suppose two sources change independently:

~~~mermaid
flowchart LR
    A["T0: A1 + B1 verified"] --> B["T1: source A has A2, B still B1"]
    B --> C["T2: source B has B2"]
    A --> D["Combination A1 + B1"]
    B --> E["A2 + B1 can be observed"]
    C --> F["Combination A2 + B2"]
~~~

If a resolution happens between T1 and T2, it can produce `(A2, B1)`. If you inspect only after T2, you might see only `(A2, B2)`. The controller does not necessarily observe or deploy every intermediate state.

Two sources both tracking `main` do not share a single Git commit locking "the current moment of both." Likewise, two pull requests merged close together do not form an inter-repository transaction.

From that model, it follows: when compatibility requires `A2` and `B2` to move together, tracking independent branches requires an additional coordination workflow. Do not rely on merge speed or polling intervals as consistency guarantees.

Auto-sync can deploy a new desired set whenever differences are detected per policy. Disabling `selfHeal` does not guarantee live state remains untouched in multi-source: a change in another source can still trigger auto-sync. See [Automatic Self-Healing](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automatic-self-healing).

## 5. Prepare a two-source example with a data contract

Source A, repository `shared-config.git`:

~~~text
shared-config/
└── apps/
    └── orders/
        └── shared/
            └── contract.yaml
~~~

Content at commit A1:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-contract
data:
  supportedMode: v1
~~~

Source B, repository `runtime-config.git`:

~~~text
runtime-config/
└── environments/
    └── dev/
        └── runtime.yaml
~~~

Content at commit B1:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
data:
  expectedMode: v1
~~~

Lesson convention: `supportedMode` must equal `expectedMode`. This is an observation contract, not a Kubernetes rule automatically enforced across two ConfigMaps.

Create A2 by changing `supportedMode` to `v2`. Create B2 by changing `expectedMode` to `v2`.

| Revision set | Observed data | Evaluation per lesson contract |
| --- | --- | --- |
| A1, B1 | v1, v1 | Compatible |
| A2, B1 | v2, v1 | Incompatible |
| A1, B2 | v1, v2 | Incompatible |
| A2, B2 | v2, v2 | Compatible |

All four combinations can still be valid YAML. This is why structural validation and a successful sync do not replace cross-source compatibility checks.

## 6. Application tracking two branches for observation

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-multi-dev
  namespace: argocd
spec:
  project: orders-lab
  sources:
    - repoURL: https://git.example.com/platform/shared-config.git
      targetRevision: main
      path: apps/orders/shared

    - repoURL: https://git.example.com/teams/orders/runtime-config.git
      targetRevision: main
      path: environments/dev

  destination:
    server: https://kubernetes.default.svc
    namespace: orders-multi-lab
~~~

Replace the URLs with two lab repositories. Prepare the namespace, a project allowing both sources and ConfigMaps, and read credentials for each repository if private. The two directories contain only manifests for this lesson so tool auto-detection does not alter intent.

The Application has auto-sync disabled. You can observe which combinations render without applying them to the cluster.

At A1 and B1:

~~~powershell
argocd app get orders-multi-dev --hard-refresh
argocd app manifests orders-multi-dev
argocd app diff orders-multi-dev
~~~

Once source A has A2 while B does not yet have B2, refresh and re-inspect. Output may show `v2` in `orders-contract` alongside `v1` in `orders-runtime`. Once B2 is published, verify the `v2`/`v2` set.

Do not turn this experiment into changes on production sources. Commits, branches, and the Application must remain within the lab environment.

## 7. Pin an approved revision set

When ready to deploy A2 together with B2, update the Application or the source generating the Application to select both real commits:

~~~yaml
spec:
  sources:
    - repoURL: https://git.example.com/platform/shared-config.git
      targetRevision: REPLACE_WITH_FULL_COMMIT_A2
      path: apps/orders/shared

    - repoURL: https://git.example.com/teams/orders/runtime-config.git
      targetRevision: REPLACE_WITH_FULL_COMMIT_B2
      path: environments/dev
~~~

The strings above are placeholders and must be replaced with verified commits. Preserve the corresponding order, URLs, and paths.

If the Application is managed in a release repository, a commit in that repository can record the A2/B2 reference pair. That release commit does not merge the histories of the two repos, but it represents the decision choosing the input set.

The goal is to update a single configuration containing the complete pair of revisions, rather than editing source A first, waiting, and then editing source B on an auto-deploying Application object.

Even when the reference pair is updated in one Application manifest, applying Kubernetes resources still does not become a cluster-wide atomic transaction. Some resources may update first while others fail. Separate compatibility planning and operation evaluation are still needed.

## 8. Read the exact comparison and operation revisions

A multi-source Application stores data across multiple contexts:

| Context | Accompanying sources | Accompanying revisions |
| --- | --- | --- |
| Current live/desired comparison | `status.sync.comparedTo.sources` | `status.sync.revisions` |
| Recorded operation result | `status.operationState.syncResult.sources` | `status.operationState.syncResult.revisions` |
| A history entry | `status.history[].sources` | `status.history[].revisions` |

Multi-source fields are defined in the [Argo CD Application API types](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go). Inspect the schema and actual data of your installed version.

The key point is pairing **sources and revisions from the same context**. Do not pair revisions from an older operation with the current `spec.sources` if the spec has changed URLs, paths, or order.

You can inspect:

~~~powershell
argocd app get orders-multi-dev --show-operation
argocd app history orders-multi-dev
kubectl -n argocd get application orders-multi-dev -o json
~~~

To summarize comparison with PowerShell:

~~~powershell
$appSnapshot = kubectl -n argocd get application orders-multi-dev -o json | ConvertFrom-Json

$comparisonSources = @($appSnapshot.status.sync.comparedTo.sources)
$comparisonRevisions = @($appSnapshot.status.sync.revisions)

if ($null -eq $appSnapshot.status.sync.comparedTo.sources -or
    $null -eq $appSnapshot.status.sync.revisions -or
    $comparisonSources.Count -ne $comparisonRevisions.Count) {
  throw 'Incomplete multi-source comparison data to pair revisions'
}

for ($sourceIndex = 0; $sourceIndex -lt $comparisonSources.Count; $sourceIndex++) {
  [pscustomobject]@{
    Repository = $comparisonSources[$sourceIndex].repoURL
    Path = $comparisonSources[$sourceIndex].path
    Chart = $comparisonSources[$sourceIndex].chart
    Requested = $comparisonSources[$sourceIndex].targetRevision
    Resolved = $comparisonRevisions[$sourceIndex]
  }
}
~~~

This table summarizes a comparison snapshot; it does not confirm which operation applied that set. Also check the phase, timestamp, and `syncResult` of the operation under investigation.

If data is incomplete or resolution failed, do not fill branch names into the resolved commit column to make a report look complete. Explicitly note unverified parts.

## 9. Save a release record with complete inputs

A workflow record file might look like:

~~~yaml
releaseId: orders-release-2026-11
application: orders-multi-dev

orderedSources:
  - role: shared-contract
    repository: https://git.example.com/platform/shared-config.git
    path: apps/orders/shared
    resolvedCommit: REPLACE_WITH_FULL_COMMIT_A2

  - role: runtime-config
    repository: https://git.example.com/teams/orders/runtime-config.git
    path: environments/dev
    resolvedCommit: REPLACE_WITH_FULL_COMMIT_B2

validation:
  expectedSupportedMode: v2
  expectedRuntimeMode: v2
  result: pending
~~~

This is a custom workflow record format, not a Kubernetes CRD or file that Argo CD natively reads to lock sources.

An operational record can also include tool versions, render parameters, artifact identities, and validation evidence locations. Keep references to the tested content rather than merely writing "tested latest."

When using a Helm chart with Git values, the input set needs chart repository/name/version, Git values commit, file order, inline values, and parameters. A values-only source still affects manifests even though it does not generate separate resources.

If someone modifies parameters directly on the Application, source commits may no longer describe the full deployment intent. Locate the true Application management source and capture approved overrides in a traceable workflow.

## 10. Pinning sources does not pin dependencies and tools

Several easily overlooked inputs:

| Other input | Why does it affect reproducibility? |
| --- | --- |
| Kustomize remote base tracking a branch | Can change even when the primary source commit is fixed |
| External Helm charts/dependencies | Content or resolved version can change |
| Plugins and tool versions | Rendering logic or supported behavior may differ |
| Random values or timestamps in templates | Same sources can emit new content |
| API capabilities and render options | Templates may take different output branches |
| Secrets fetched from external systems | Record identity/version per policy; do not store secrets carelessly |

Argo CD notes that remote bases or upstream sources can cause manifests at the same Git revision to change semantics. See [Ensuring Manifests at Git Revisions Are Truly Immutable](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/#ensuring-manifests-at-git-revisions-are-truly-immutable).

Another example is Helm using `randAlphaNum` during rendering: random values can create recurring diffs. Design stable values via appropriate configuration mechanisms rather than repeatedly syncing. See [Argo CD Helm — Random Data](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#random-data).

Do not ignore randomly changing fields in reports just to make two renders appear identical. First determine whether they belong to deployment behavior that must be reproducible, and fix the source of non-determinism where appropriate.

When upgrading Argo CD, Helm, Kustomize, or plugins, re-render representative source sets and check diffs. An unchanged set of commits still needs verification on a new rendering environment.

## 11. Image digests and runtime data are separate layers

Consider a Deployment at a fixed commit using:

~~~yaml
image: registry.example.com/orders-api:release
~~~

If the `release` tag is overwritten to point to different content, newly created Pods may run a different image even though the manifest string is unchanged. Digests select specific image content; see [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/#updating-images).

Distinguish:

- Git commits select configuration.
- Chart versions select template packages.
- OCI manifest digests select artifacts in a registry.
- Container image digests select workload runtime contents.
- Data snapshots or versions belong to a separate workflow.

In a reproducibility record, state which layers are pinned and which remain mutable. Do not claim "fully reproducible" based solely on two Git SHAs.

Restoring old manifests does not undo data migrations or changes in external services. Rollback workflows must verify whether the older version can run against the current data state.

## 12. Promote by verified input set

A recommended workflow:

1. Teams release sources A and B to specific revisions.
2. A pipeline or owner assembles a candidate `(A2, B2)`.
3. Build the manifests, checking structure and compatibility contracts.
4. Review the reference pair alongside the diff against the currently accepted version.
5. Update a single release configuration source containing all references.
6. Deploy to a test environment and record results.
7. Promote the verified reference set to the next environment, along with intentional environment differences.

This workflow is an operational organization proposal, not a transactional lock provided natively by multi-source.

If dev and prod have different values, "the same release version" must clearly define shared parts versus environment-specific parts. You cannot simply write "tested A2/B2 in dev" while ignoring prod values that alter permissions, storage, or topology.

Sync windows can control deployment timing, but they do not select a compatible revision pair for you. Waiting for the same window while still tracking two mutable branches does not prove the input set was reviewed.

For multi-step changes, forward-compatible design may allow `A2` to work with both `B1` and `B2`. Intermediate combinations are then explicitly tested and accepted rather than assumed never to occur.

## 13. Roll back by revision set and operation state

When an incident occurs, determine first:

- The revision set currently observed by comparison.
- The revision set applied by the most recent operation.
- Whether the operation completed or still has failed resources.
- The previously verified revision set.
- Whether migrations or external data constrain rolling back.

For example, the good version was `A1/B1` and the faulty version is `A2/B2`. Rolling back only A to `A1` can create an untested `A1/B2` combination. Roll back to a compatible set or choose a transitional combination with evidence.

Prefer keeping rollback decisions in the Application's management source so the controller continues reconciling consistently. If using history rollback during an incident workflow, check your version's capabilities and auto-sync policy; Argo CD does not permit history rollback while automated sync is enabled. Refer to [Automated Sync Semantics](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automated-sync-semantics).

History is useful evidence, not a substitute for source retention. A history ID does not guarantee old chart packages, commits, dependencies, or images are still retrievable.

Nor should you assume a failed operation left all resources in their old state. Read per-resource results and live state to see what changed before deciding the next step.

## 14. Verify reproducibility with two renders

You can check at two levels:

**Compare rendered artifacts.** Save manifests produced with the same sources, tools, and parameters, then perform an independent render following the workflow. Compare contents to detect external or non-deterministic inputs.

**Compare resource semantics.** Differences in YAML key ordering or whitespace do not necessarily alter resources. Where needed, apply a well-defined canonicalization to compare structure while preserving meaningful list order and deployment-affecting fields.

Do not strip annotations or volatile fields arbitrarily just to make hashes match. If choosing an artifact fingerprint, document how it is exported and canonicalized so others can re-verify it.

In the lab, you can save output:

~~~powershell
argocd app manifests orders-multi-dev | Set-Content -LiteralPath ./orders-multi-render.yaml -Encoding utf8
Get-FileHash -LiteralPath ./orders-multi-render.yaml -Algorithm SHA256
~~~

The hash identifies the saved file in that exact representation. It does not by itself verify source identity, compatibility, or live state.

Repeatedly reading from cache is not an independent render check. When verifying reproducibility, control source fetching and the rendering environment. Hard refresh can help re-read sources, yet you still need to know actual versions, dependencies, and revision sets.

Manifests may contain secrets. If saving artifacts or fingerprints in a pipeline, select appropriate storage and access scope—do not push complete output to a public store merely as evidence.

## 15. Evaluate against clear criteria

| Criterion | Evaluation question |
| --- | --- |
| Source identity | Are repository, path/chart, order, and resolved revision all captured? |
| Stable inputs | Are there mutable branches/tags, version ranges, or unrecorded external parameters? |
| Dependencies | Are dependent sources pinned and retained? |
| Tools | Are binaries, plugins, and manifest-generation options known? |
| Compatibility | Was the revision set tested together rather than each source in isolation? |
| Operation visibility | Is it known which set was applied and which parts failed? |
| Retention | Can commits, packages, artifacts, and images still be fetched for the required window? |
| Access rights | Do credentials and trust allow re-reading sources? |
| Runtime | Do data and external services have compatibility/recovery plans? |

You can use internal assessment labels such as "manifests reproducible," "mutable dependencies remain," or "insufficient evidence." No single composite score is needed to obscure missing criteria.

An identical render without checking the A/B contract can still be a reproducible build of a broken configuration. Stability and correctness are two requirements that must be evaluated together.

## 16. Hands-on exercise and result record

Perform on two lab repositories:

1. Create `A1/B1` and an Application with auto-sync disabled.
2. Record requested refs and resolved revisions for each source.
3. Inspect manifests and confirm the `v1/v1` contract.
4. Create `A2` before `B2`, refresh, and record the observed combination.
5. Create `B2` and confirm the `v2/v2` combination.
6. Pin both commits `A2/B2` in the Application management source.
7. Advance `main` in one repository and prove the pinned configuration still selects the prior pair.
8. Reconstruct the `A1/B1` set and evaluate rolling back the pair together.
9. Record results before deciding to sync lab resources.

If a real Application has auto-sync enabled, refreshing may trigger actions per policy upon detecting a diff. Do not use a production Application to construct incompatible combinations merely for observation.

Record template:

~~~text
Application and snapshot time:
Ordered sources:
Requested refs:
Resolved revisions:
Comparison context:
Operation revisions and phase:
Render tools/options:
External dependencies:
Image/artifact identities:
Compatibility checks:
Rendered artifact evidence:
Known limits:
Approved source of release configuration:
~~~

You complete this lesson when you can identify the exact input set of a deployment, distinguish it from tracked branch names, and demonstrate that promotion or rollback workflows select a verified combination together.
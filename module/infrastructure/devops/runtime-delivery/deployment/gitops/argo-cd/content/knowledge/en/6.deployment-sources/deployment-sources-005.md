# Choosing a Branch, Tag, or Commit as targetRevision

## Lesson Objectives

After this lesson, you can choose a Git revision strategy for an Application, explain the difference between tracking a branch, selecting a tag, and pinning a commit, and relate that choice to code review, environment promotion, reproducibility, and configuration rollback.

This lesson belongs to the **Deployment Sources** chapter of the `DEVOPS_ARGO_CD` module. The focus is `targetRevision` for **Git sources**. For Helm repositories or OCI, the same-named field selects a different type of version; do not apply Git rules verbatim to every source type.

## 1. targetRevision Selects the Desired Configuration Version

A Git source might look like this:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
```

The three parts work together:

```text
repoURL → which repository
revision → which version of that repository
path → which configuration inside the selected version
```

Argo CD resolves the reference into source content, renders manifests, and compares them against the cluster. Changing the revision can change the desired state; applying changes to live state still depends on sync and policy. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

A Git revision does not automatically imply the application image shares the same tag. A configuration commit can reference any image digest or tag selected inside the manifests.

## 2. Comparing the Three Basic Strategies

| Choice | Example | Can the pointer move? | To select the next configuration |
| --- | --- | --- | --- |
| Branch | `main`, `release/prod` | Branch head moves when new commits arrive | Land the appropriate commit onto the branch |
| Tag | `catalog-v1.4.2` | Can be moved if policy allows | Create/select a new tag or update per workflow |
| Commit SHA | Verified full SHA | Commit identity is fixed | Update `targetRevision` to another commit |

There are two distinct questions:

1. Can the source pointer automatically resolve to new content?
2. When new desired content appears, does the system automatically sync?

The first belongs to revision strategy. The second belongs to deployment policy. Tracking a branch does not force auto-sync; pinning a commit does not force manual sync.

## 3. Tracking a Branch: Commits to the Branch Change the Target State

Example:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
```

Suppose `main` points successively to A, B, and C:

```mermaid
flowchart LR
    A[Commit A: image 1.4.1] --> B[Commit B: image 1.4.2]
    B --> C[Commit C: config update]
    REF[Branch main] -.-> C
```

An Application tracking a branch uses whichever version the reference resolves to when checked. If manifests change, Argo CD can detect a diff. There is no mandatory rollout for every commit: a commit editing only documentation may not change the Application's manifests.

### When It Fits

Branch tracking is usually straightforward to operate when the review process defines merging into the branch as approving the desired state for that environment.

For instance, a team can use protected branches and restrict who can merge. Control resides in Git workflow and permissions, not in the name `main` or `production`.

### Considerations

- One change to a branch can affect multiple Applications sharing a source or base.
- Force pushes/rewrites can alter branch history and make tracing harder.
- To reproduce an incident, you must record the specific commit that was resolved or deployed.
- The environment can keep advancing to subsequent commits if there is no other control gate.

A branch name does not guarantee quality by itself. An uncontrolled `release/prod` branch can still receive unvetted changes.

## 4. HEAD Is Not the Branch Currently Open on Your Laptop

You may encounter:

```yaml
targetRevision: HEAD
```

This is a symbolic reference resolved against the source repository, not the working tree or checked-out branch on an operator's machine. Do not assume running `git switch feature-x` on your laptop will make Argo CD use that branch.

`HEAD` is convenient in initial examples, but in configurations where intent must be read clearly, a specific branch or chosen commit can be easier to review. If using `HEAD`, you must still know what the corresponding remote reference resolves to.

Git describes reference forms and commit resolution in its revision parsing documentation. [git-rev-parse](https://git-scm.com/docs/git-rev-parse).

## 5. Selecting a Tag: A Release Milestone Named by Workflow

Example:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: catalog-v1.4.2
  path: apps/catalog/overlays/prod
```

Tags help communicate a named milestone, such as a vetted configuration version. They are easier to read than a long SHA, though the meaning of a tag must be defined by the team.

For example, `catalog-v1.4.2` may be a **configuration repository** version, not necessarily the application source code or image version. Read the manifests at the tag to see the actual images and resources.

### Tags Are Not Automatically Immutable

Git tags can be deleted or repointed if administration allows it. If the same tag name is moved from commit A to B, an Application tracking the tag can see a different target state without `targetRevision` changing.

Therefore, if tags are used as approved releases, proper protection policies and tag-creation workflows are needed. When recording a deployment, still save the actual commit the tag resolved to.

### Annotated Tags and Commits

An annotated tag can be a tag object pointing to a commit. When extracting a commit SHA to pin, resolve to the commit rather than assuming any object ID displayed next to a tag is the commit to use.

Example in a clone that already has the tag:

```bash
git rev-parse --verify 'refs/tags/catalog-v1.4.2^{commit}'
```

The command uses a real existing revision; replace the example tag name with your repository's tag. [How to peel and verify revisions](https://git-scm.com/docs/git-rev-parse).

## 6. Pinning a Commit: The Most Explicit Source Choice in Git

When `targetRevision` is a full commit SHA, the Application selects the configuration at that commit. New commits on the branch do not automatically advance the Application to the next version.

Typical workflow:

```text
Choose verified commit
  → record SHA in Application at authoritative source
    → review revision change
      → sync per policy
        → verify result
```

Do not use an arbitrary SHA string as a live running example. Obtain the SHA from the repository and confirm the commit contains the right path/manifests needed by the Application.

### Benefits

- Provides a concrete source identity for comparison.
- Makes it clear which configuration was promoted across environments.
- Subsequent commits on the branch do not alter the target state automatically.
- Promotion decisions are expressed as explicit revision changes.

### Operational Cost

Each promotion requires updating the revision or Application-generating data per workflow. If the Application config is managed by an ApplicationSet, the revision must change in the appropriate template/data; editing child Applications directly may be overwritten.

Pinning does not automatically certify that a commit was reviewed or came from a trusted author. It identifies the content, while source permissions and workflow determine whether that content is accepted.

## 7. Identical Branch and Tag Names Must Be Handled Explicitly

Suppose a repository has both:

```text
refs/heads/release-1.4
refs/tags/release-1.4
```

A `targetRevision` written simply as `release-1.4` makes intent hard to read and can resolve unexpectedly. Argo CD documentation covers ambiguous Git references. [Handling Ambiguous Git References](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

You can use an appropriate full reference, for example:

```yaml
targetRevision: refs/heads/release-1.4
```

Or select the exact resolved commit. What matters is that reviewers know whether you intend to track a branch or select a release milestone.

For semantic version tags, some setups also use constraints such as `1.4.*`. That is a strategy to pick newer matching tags, not pinning a single tag and not an arbitrary branch-matching pattern.

## 8. Revision and Sync Policy Are Two Independent Axes

| Revision | Manual sync | Automated sync |
| --- | --- | --- |
| Branch | Can detect new diff and await sync request | Can sync eligible changes when detected |
| Policy-immutable tag | Awaits sync decision when desired differs from live | Can automatically deploy the tag's desired state when needed per policy |
| Pinned commit | Specific target configuration; changes live via requested operation | Can automatically sync to the chosen commit per policy conditions |

`selfHeal` also deals with correcting drift caused by live state changes. Commit pinning should not be viewed as automatically disabling reconciliation or auto-healing drift. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

For example, production pins commit A, yet someone edits an image directly on the cluster. The Application can still detect the difference against A; if the appropriate policy allows, the system can bring live state back to configuration A.

Conversely, an Application tracking `main` with manual sync can show `OutOfSync` while the older version continues serving steadily. Choosing a branch does not force workloads to change immediately when a new commit arrives.

## 9. Distinguishing Requested, Compared, and Deployed Revisions

This is crucial during investigations:

| Information type | Example | Question |
| --- | --- | --- |
| Revision requested in spec | `main` | What source is the Application configured to follow? |
| Resolved/compared source commit | B | Where does the desired state currently being compared come from? |
| Revision of last successful sync | A | Which configuration was historically deployed successfully? |

All three values can legitimately differ.

```text
main has reached B
Argo CD rendered and compared B
Cluster still matches deployed version A
Manual sync has not run
→ Application can be OutOfSync against B
```

Do not say “B has been deployed” merely because the UI displays B in the target info. Read the operation status, history, and live resources.

Observation commands:

```bash
argocd app get catalog-prod --refresh
argocd app get catalog-prod --show-operation
argocd app history catalog-prod
argocd app manifests catalog-prod
argocd app diff catalog-prod
```

History shows recorded deployments; cross-reference with current source/policy and workload status. [app history command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/), [app get command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

With multiple sources, each source has its own revision. Do not take a single SHA to represent all inputs if the Application actually combines charts and values from different sources.

## 10. Pinning a Commit Is Not Enough to Guarantee Full System Reproducibility

Render output can depend on:

- Helm values or parameter overrides on the Application.
- Kustomize remote bases or chart dependencies.
- Renderer/plugin tool versions.
- External data read by plugins.
- Image tags whose contents change.

For instance, commit A contains a Kustomize remote base tracking a moving branch. A change on the remote branch can alter output even while the main repo stays at A. Or manifests at A use image `latest`; the same configuration does not prove every Pod will run the same image content over time.

A reproducible milestone needs to capture source revisions, render inputs, and appropriate artifact/image identities. This is a design analysis of the entire chain, not a limitation solved solely by changing the `targetRevision` string.

## 11. Choosing Strategies for Dev, Staging, and Production

There is no single mandatory approach for every organization. Evaluate by goal:

| Need | Choice to consider |
| --- | --- |
| Development environment tracking merged changes | Branch with appropriate review policy |
| Readable, protected release milestones | Tag under the team's immutability workflow |
| Specific, verifiable configuration promotion | Pinned commit |
| Automatically picking up new tags in a version line | Tag/version constraints per supported capability |
| Reproducing an incident | Actual commit and recorded inputs/artifacts |

An illustrative design:

```text
Dev     → tracks a controlled integration branch
Staging → selects commit C for verification
Prod    → PR updates targetRevision to C after criteria pass
```

Dev and prod may use different paths. Having the same commit C contain different overlays does not mean manifests must be identical; environment configurations can legitimately differ. If the goal is to promote the exact same image, compare image digests or artifact identities in addition to comparing config SHAs.

Per-environment branches or release tags can also be used. In that case, define who may move each pointer and how to prove the tested version is the one deployed.

## 12. Checking References Before Configuring an Application

From a client environment with read access to the source, you can inspect the remote:

```bash
git ls-remote https://git.example.com/platform/catalog-deploy.git refs/heads/main
git ls-remote --tags https://git.example.com/platform/catalog-deploy.git
```

`git ls-remote` lists references and object IDs from the remote. For annotated tags, additional peel info may appear. [git-ls-remote](https://git-scm.com/docs/git-ls-remote).

In a local clone synced with the appropriate source:

```bash
git rev-parse --verify 'refs/heads/main^{commit}'
git rev-parse --verify 'refs/tags/catalog-v1.4.2^{commit}'
git log -1 --oneline
```

Local branches may lag behind the remote, so do not automatically treat local output as the server's latest state. Fetch appropriately before deciding if needed, then check the commit and path you will select.

The commands above only confirm from the client environment. Argo CD still needs credentials and networking to access the same source. After changing the revision, verify render output in Argo CD before syncing.

## 13. Changing Revision via Reviewable Changes

When an Application is managed from Git, a `targetRevision` change should make clear:

- Old pointer and new pointer, including resolved commits where needed.
- Whether path and source remain within the application's scope.
- Notable manifest diffs: images, replicas, permissions, configuration, and removed resources.
- Relevant environment verification results.
- Sync policy and rollback plan for that change.

Do not change a revision directly in the UI and forget that the declarative source can revert it to the old value. Update it at the owner of the Application or the corresponding ApplicationSet data.

A promotion is not just picking the word `prod` in a branch name. It is a decision to deliver a defined set of configuration and artifacts to an authorized target.

## 14. Implications for Rollback

With branch tracking, the team can create a revert commit or update configuration to return desired state to a chosen state. With commit pinning, you can review changing the revision back to an appropriate commit. With tags, prefer explicit release milestones rather than silently repurposing an old tag.

Argo CD provides a history-based rollback operation with specific conditions, where documentation states rollback is not performed when automated sync is enabled. An operational rollback also does not automatically guarantee the desired source has been updated. [Auto-sync and rollback limitations](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

If Git still specifies the faulty version, the next reconciliation cycle may continue targeting that version per policy. Durable recovery decisions should be recorded in the appropriate authoritative source.

Old configuration also does not automatically reverse data changes or migrations. Before re-selecting a prior revision, evaluate compatibility with current workloads and data.

## 15. Common Reasoning Mistakes

| Misconception | More accurate understanding |
| --- | --- |
| Tags are always immutable | Protection policy is needed; Git may allow moving tags |
| Pinning a commit means disabling auto-sync | Revision and policy are two independent axes |
| HEAD is the branch checked out locally | Argo CD resolves the remote source's reference |
| Target shows B so B is already deployed | Must inspect operation/history and live state |
| Same SHA guarantees everything is identical | Path, overrides, dependencies, tools, and artifacts also matter |
| A new image tag makes revision change automatically | Requires a corresponding configuration update flow |
| `1.4.*` is a fixed pin | This can be a strategy selecting newer matching tags/versions |
| Changing revision only changes images | The entire set of manifests at `path` can change |

## 16. Selection Exercise

A team has dev needing changes after merge, staging needing a frozen source during a test window, and production needing to know the exact approved configuration. The source contains both a remote base and an image tag whose content can change.

Propose:

1. Which workflow of branch, tag, or commit should each environment use?
2. Who is permitted to change the tracked pointer?
3. How do you record the actual commit of a deployment?
4. Which other inputs must still be pinned or managed for reproducibility?
5. If prod is comparing a new commit not yet synced, what must you read to know what is currently running?

Hint: there is no single right answer; you must demonstrate clear review workflows, source milestones, and deployment history. Dependencies and artifacts must be controlled alongside the source; target revision and last successful sync must not be conflated.

You have completed the lesson when you can explain **which pointer can move, who can move it, and which commit is actually being compared/deployed**. Choosing `targetRevision` then becomes part of a verifiable release process.

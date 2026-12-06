# Coordinating Image Update Policies with Release Freezes and Rollbacks

A release freeze only has meaning when automated components share the same understanding of what is allowed to change. If Argo CD blocks sync while Image Updater keeps writing new images to Git, the system has not stopped changing the desired state. Once the window reopens, queued updates can be deployed immediately.

Rollback shares the same problem. Moving a workload back to a good image once is insufficient if policy still lets the bot pick the faulty image again on the next cycle.

This lesson builds coordination across three layers: image selection, write-back, and sync. Image Updater examples use the CRD model checked against v1.4.1; Argo CD behavior must be verified against the exact version in operation.

## 1. Defining precisely what must be frozen

“Freeze” can mean different things:

| Scope | What is kept stable | What must be controlled |
|---|---|---|
| Image selection freeze | No new image selections made | Image Updater policy and scope |
| Desired state freeze | Deployment branch / Application parameters unchanged | Write-back, merges, and all writing actors |
| Deployment freeze | No workload changes started outside exceptions | Sync policy, sync windows, and operation rights |
| Single-release freeze | Only approved artifact retained | Image reference and config revision |
| Production freeze | Only production restricted | Environment-based selectors and permissions |

One team might let the bot keep opening PRs during a freeze while blocking merges into the deployment branch. Another team wants proposals paused too so a stable desired-state checkpoint is preserved.

Both can make sense when clearly defined. Never declare a system “frozen” without specifying which layer is frozen, for which applications, and how exceptions are handled.

A release freeze must also be distinguished from freezing every runtime fluctuation. Kubernetes can still restart Pods, swap ReplicaSets for an already-initiated operation, or reconcile via authorized controllers. Define the exact scope of changes your process governs.

## 2. Three layers to coordinate

~~~mermaid
flowchart LR
    A[Registry gets new image] --> B[Candidate selection policy]
    B --> C[Image Updater write-back]
    C --> D[Git or Application parameters]
    D --> E[Argo CD compare]
    E --> F[Sync gate]
    F --> G[Workload and runtime]
    H[Selection freeze] -.-> B
    I[Source and merge freeze] -.-> C
    I -.-> D
    J[Deployment freeze] -.-> F
~~~

A fast trigger such as a webhook does not bypass these gates. It may let the system spot changes sooner, yet does not decide whether changes are approved for release.

Signals must also be kept distinct:

~~~text
No new sync
  ≠ no new image commit

Bot did not write to Git
  ≠ no human or other CI wrote to Git

Desired state rolled back
  ≠ every Pod already runs the good artifact
~~~

Coordination design must check the right layer rather than looking only at a single aggregate status.

## 3. Why blocking sync alone is not enough

Suppose production is running image `1.4.1`.

~~~text
Friday 18:00: freeze begins.
Saturday: registry receives 1.4.2.
Image Updater writes 1.4.2 to the deployment branch.
Sunday: registry receives 1.4.3.
Image Updater writes 1.4.3 next.
Monday: sync window opens.
~~~

If the Application has automated sync enabled and no other gate remains, it can proceed to process the newest matching desired state. The earlier freeze does not automatically create a review pass for queued commits.

A branch-based flow generally targets the branch's current state and does not guarantee each intermediate commit deploys as a separate release. Therefore, do not assume reopening will “step through every version one by one for verification”.

The problem to resolve before reopening is the backlog:

- What is the current desired revision?
- What is the effective image reference?
- Are there unreviewed automated PRs or commits?
- Was any operation created before the gate changed?
- Is the newest artifact genuinely approved to deploy after the freeze?

Without answering these questions, a window reopening can turn into an unintended release.

## 4. Role of the image update policy

Policy governs which candidates Image Updater may consider. It can include version constraints, tag filters, ignore lists, and strategies.

Example of normal operation:

~~~yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: catalog-prod-updater
  namespace: argocd
spec:
  writeBackConfig:
    method: git
    gitConfig:
      branch: main
  applicationRefs:
    - namePattern: catalog-prod
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          commonUpdateSettings:
            updateStrategy: semver
            allowTags: 'regexp:^1\.4\.[0-9]+$'
            ignoreTags:
              - latest
              - dev
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
~~~

The example assumes the Application uses Helm with matching parameters and the lab registry/repository are prepared. `example.com` URLs are placeholders, not existing infrastructure.

Tag-selection fields narrow release scope, yet know nothing of an organization's freeze calendar unless connected to a control mechanism.

### 4.1. Temporarily pausing evaluation of all tags for an image

The [Image Updater images documentation](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#ignoring-certain-tags) describes pausing updates by ignoring every tag:

~~~yaml
images:
  - alias: catalog
    imageName: registry.example.com/team/catalog:~1.4.0
    commonUpdateSettings:
      updateStrategy: semver
      ignoreTags:
        - "*"
~~~

This is an image-level fragment. When integrating, preserve selectors, mappings, credentials, and other needed settings; do not replace an entire CR with a field-incomplete fragment.

`*` must be quoted to represent a YAML string. `ignoreTags` uses this mechanism's pattern style, not an arbitrary regular expression field.

### 4.2. Meaning and limits of this approach

It makes the image's candidate set empty under the active policy. It does NOT:

- Revert commits already written.
- Delete an open PR.
- Abort an already-initiated Argo CD operation.
- Stop other writers.
- Cancel an updater run that already fetched the old configuration snapshot.
- Record the freeze reason or recovery deadline.

In the [v1.4.1 tag filtering flow](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/registry-scanner/pkg/registry/registry.go), the ignore list filters out candidates before further processing. Verify the new policy has been read by the controller and no changes from an old snapshot remain in flight.

This is an operational control at the selection layer, not an atomic transaction lock across the entire delivery pipeline.

### 4.3. Recording the configuration to restore

Before altering the ignore list, save the baseline in your management source:

~~~text
Application/image:
baseline strategy:
baseline constraint:
baseline allowTags:
baseline ignoreTags:
freeze change:
owner:
exit criteria:
~~~

When reopening, do not blindly wipe the entire ignore list. The old list may have been excluding faulty versions or disallowed tags.

## 5. Using selectors to control environment scope

Another design option lets the updater process only Applications carrying an organization-managed control label.

CR fragment:

~~~yaml
spec:
  applicationRefs:
    - namePattern: catalog-prod
      labelSelectors:
        matchLabels:
          delivery.example.com/image-updates: enabled
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          commonUpdateSettings:
            updateStrategy: semver
~~~

Application when updates are allowed:

~~~yaml
metadata:
  labels:
    delivery.example.com/image-updates: enabled
~~~

During a freeze, the managing source can change the label value to `frozen` so the Application no longer matches the selector above.

This label is an example design convention, not a built-in pause annotation in Image Updater. It works solely because the CR uses the corresponding selector.

Per [Application configuration at v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/applications.md), name patterns and label selectors participate in Application selection. Even when using selectors, inspect all other CRs that might match the same application.

### 5.1. Changing at the Application's owning source

If an Application is generated by an ApplicationSet, editing labels on the child can be overwritten by the controller from its template. Put freeze changes in whichever source owns that field.

If an Application is managed by an App of Apps, update the Application's exact Git source. A quick unratified live edit can be reverted.

Selectors also do not replace RBAC. An actor permitted to edit the CR or label can reopen the processing scope; freeze control rights must be defined as part of the release process.

### 5.2. Choosing one explicit control mechanism

You do not need every mechanism simultaneously on every application. You can choose:

- Freeze one image: adjust policy at the image level.
- Freeze a set of Applications: use a designed selector.
- Freeze an entire production-dedicated updater: control the instance via your chosen operational mechanism.

If an instance is shared between dev and production, stopping the whole instance can impact outside the intended scope. Separating ownership upfront makes freezes narrower and easier to verify.

Do not invent fields such as `spec.paused` or `spec.suspend` just because other tools have similar fields. Check the API of your running Image Updater release.

## 6. Blocking write-back and merges per the active model

### 6.1. Direct Git write-back

If a bot writes to the branch the Application tracks, the commit is a desired-state change readable by Argo CD.

Freezing desired state must cover both the bot and all other writers:

~~~text
Image Updater
manifest-updating CI
operators
dependency bots
promotion pipelines
~~~

Branch protection, bot permissions, and merge workflows must reflect this scope. Reducing write permissions for one bot does not prevent other bots from continuing to update the same file.

### 6.2. Write-back via PR

If your version supports and configures Git PR mode, you can allow proposals to continue being created while holding the merge gate during a freeze.

The [update methods documentation](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/) distinguishes Git writes and PR options. Never refer to every Git write-back as a reviewed flow; direct pushes to a deployment branch and opening PRs are two distinct models.

In a model permitting PRs during freezes, specify:

- Are PRs auto-updated as newer tags arrive?
- Are approvals invalidated when candidates change?
- How are older PRs closed, superseded, or re-reviewed?
- Does lifting the freeze automatically trigger auto-merge?
- At what point is the artifact chosen?

A PR already approved for image A does not prove image B later updated by the bot is also approved.

### 6.3. The argocd write-back method

This method updates source parameters of an existing Application. Freezing Git merges is insufficient if the updater can still edit the Application via this path.

You must control updater policy/scope and appropriate API rights, while identifying the Application's canonical source. If Git or ApplicationSet reapplies old fields, it can contend with direct updates.

Do not use disabling automated sync as proof the bot stopped writing parameters. Sync policy and write-back are two separate paths.

### 6.4. Watch out for useAnnotations mode

If a CR uses `useAnnotations: true` in a supporting version, image/write-back settings may come from annotations instead of the CR fields you just edited.

Changing `ignoreTags` in an inactive CR block under the current mode will not create a real freeze. Document the effective policy source and read back both the Application and CR before confirming.

## 7. Using sync windows for the deployment layer

Argo CD provides sync windows in AppProject to allow or deny syncs based on schedule and application scope.

Illustrative fragment for a weekend freeze schedule:

~~~yaml
spec:
  syncWindows:
    - kind: deny
      schedule: "0 18 * * 5"
      duration: 63h
      timeZone: Asia/Ho_Chi_Minh
      applications:
        - catalog-prod
      manualSync: false
~~~

Intent: a deny window starting Friday at 18:00, lasting 63 hours until Monday at 09:00 in the declared timezone. This is a recurring weekly schedule, not a one-off freeze with start/end years.

Integrate the fragment into the right AppProject, keeping other settings intact. Verify fields and timezone support on your running Argo CD version.

The [sync windows documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/) describes allow/deny rules, selectors, and manual sync options. When multiple windows apply, check effective state rather than inspecting only the entry you just added.

### 7.1. Avoiding overly broad scope

A window can match by application, destination namespace, or cluster. Selector combination follows specific rules, defaulting potentially to OR.

Therefore, do not add both application and namespace assuming “both must match” without verifying configuration. For exercises, a specific Application name is easier to control than broad wildcards.

Be careful not to freeze workloads in a way that accidentally blocks the Application delivering freeze-control configurations if your architecture relies on it to open/close gates.

### 7.2. A window is not a system-wide lock

Sync windows do not lock Git, registries, or every Kubernetes API writer. Test which operational paths are actually permitted in your system, including operational exceptions and rollbacks.

Rights to edit AppProjects or act directly on the cluster also fall outside a cron schedule. Sync windows must therefore pair with your organization's permission model and audit trail.

### 7.3. In-flight operations must be handled separately

Do not assume starting a deny window erases prior side effects. An already-submitted apply, created Pod, or executed migration does not become “never happened” just because the gate flipped.

Some versions offer `syncOverrun` settings for handling syncs crossing a window boundary. Check the behavior of your running version and active operation instead of relying on one rule across every release.

If an operation needs to stop, inspect its state and use the right control mechanism. Terminating an operation is not equivalent to rolling back completed actions.

## 8. Disabling automated sync is another option, with its own limits

A supporting version's configuration can express:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: false
~~~

This stops automated sync per that setting, yet does not prevent manual syncs, bot write-back, or other tools modifying the cluster.

The [automated sync documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) describes the enabled flag and rollback limits. For Applications generated by an ApplicationSet, changes must occur at the policy-owning source or via an appropriate control mechanism; editing the child may not persist.

Do not set `selfHeal: false` and assume all automated deployment is disabled. Self-heal and deploying when sources change have different meanings.

In many systems, choosing between sync windows and changing `enabled` depends on freeze scope and duration. Whichever you choose, verify live state after the source controller applies configuration.

## 9. A verifiable freeze-start procedure

Use two distinct timestamps:

~~~text
requested_at: freeze requested
effective_at: related gates and tasks confirmed to satisfy conditions
~~~

The gap between the two timestamps is a transition period; never assume it is zero.

### 9.1. Recording the current release checkpoint

Record per Application:

- Currently accepted Git revision or revision set.
- Full image reference and corresponding digest if available.
- Effective desired manifests.
- Sync operation status.
- Active serving Deployment/ReplicaSet/Pods.
- Updater policy and write-back target.
- Existing PRs/commits not yet deployed.

Do not record only a `stable` tag if the tag can move. A recovery record must identify artifacts precisely enough to restore them.

### 9.2. Applying gates according to plan

A design sequence:

~~~text
Block deployment paths outside exceptions
  → halt selection/write-back outside freeze scope
  → check other writers
  → audit in-flight operations and pending commits/PRs
  → confirm effective baseline
  → record effective_at
~~~

Exact sequencing must fit the system; for instance, locking merges may need to precede updating selectors. What matters is not calling an unobserved transition period a complete freeze.

### 9.3. Do not treat brief silence as sole proof

Zero commits for 30 seconds does not prove the bot read the new policy. Check:

- Does the live object reflect the new value?
- Has the controller observed/reconciled that configuration?
- Is any write-back operation currently running?
- Does the deployment branch revision stay at the accepted checkpoint?
- Were any new operations created after `requested_at`?

Without enough telemetry to prove an activity finished, enforce a write/deployment barrier matching freeze requirements rather than relying on time-based guesses.

## 10. Why rollbacks are easily reversed by the bot

A common scenario:

~~~text
R1: Git uses image 1.4.1, runtime healthy.
R2: Bot updates to 1.4.3, runtime fails.
Operator reverts to 1.4.1.
Policy still permits any stable 1.4.x.
Bot sees 1.4.3 as a valid candidate again.
~~~

Image Updater should not be assumed to automatically understand “this version was just rolled back so avoid it”. The [image update documentation](https://argocd-image-updater.readthedocs.io/en/stable/basics/update/#rollback-and-image-updates) notes limits in coordinating with rollbacks.

Therefore, handling requires both parts:

~~~text
restore the good artifact
+ update or hold policy so the faulty artifact does not return unintendedly
~~~

Do not rely on automated sync being off to assume image policy is safe. The bot can still generate new desired states or PRs while the cluster hasn't auto-deployed yet.

### 10.1. Excluding one faulty tag is not a full release freeze

Example:

~~~yaml
commonUpdateSettings:
  updateStrategy: semver
  ignoreTags:
    - "1.4.3"
~~~

This can exclude tag `1.4.3`, yet other tags within scope remain eligible candidates. If the goal is holding `1.4.1` during investigation, blacklisting `1.4.3` alone does not express that requirement.

With mutable tags, blocking a tag name also fails to capture content identity fully. If the faulty artifact carries multiple tags or a tag was overwritten, check both digests and release policies.

### 10.2. Do not use a “newer” selector as a default downgrade tool

Restricting candidates to a lower version does not prove the updater will move live state back to that version under every strategy. It is a policy-driven selection/update tool, not a general-purpose rollback runbook.

To roll back intentionally, fix the effective desired state or use a well-understood rollback operation, then verify runtime. Separate recovery decisions from the automatic image selection loop.

## 11. Choosing rollback method: editing Git vs. using Argo CD history

### 11.1. Restoring desired state with a Git change

With Git write-back, this is usually the clearest way to return the canonical source to the desired state:

~~~text
R1: good image
R2: faulty image
R3: commit restoring good image and required configurations
~~~

R3 is a new commit. It does not need to erase R2's history.

Before reverting or editing:

- Check whether R2 changed only the image or other things too.
- Identify which file actually takes effect.
- Inspect overrides such as `.argocd-source-<appName>.yaml`.
- Check Helm values, parameters, Kustomize images, or plugin inputs.
- Review impacts on other applications in the same commit.

Reverting an entire commit can undo more than the image. When necessary, craft a targeted change instead of reverting every file without reading the diff.

Do not re-enable the updater until policy and write permissions align with recovery intent.

### 11.2. Rolling back by Argo CD History ID

Argo CD provides a command to roll back to a historical deployment:

~~~bash
argocd app history catalog-prod --app-namespace argocd
~~~

After selecting a verified History ID:

~~~bash
argocd app rollback catalog-prod 17 \
  --app-namespace argocd \
  --timeout 300
~~~

`17` is an illustrative ID; replace it with a real entry holding verified good source/revision and artifact. Never pick “the previous entry” blindly when multiple rollouts or edits occurred close together.

The [rollback command reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/) describes History ID operations. Never add a `--dry-run` flag absent from your CLI version or blindly enable `--prune` without reviewing resources that might be deleted.

### 11.3. Conditions and limits of history rollback

In [Argo CD v3.5.8 server code](https://github.com/argoproj/argo-cd/blob/v3.5.8/server/application/application.go), rollback is rejected when automated sync is enabled and creates an operation using source/revision from history. It does not create a commit fixing the canonical repository.

Therefore you must:

- Disable automated sync at its owning source before calling rollback as required by that version.
- Verify execution permissions and related gates.
- Inspect source, image, and all impacts of the history entry.
- After quick recovery, bring the canonical source back to the good state.
- Re-enable automated sync only once canonical state is right.

Do not assume the rollback command automatically adjusts updater policy or handles disabling automation for the operator.

### 11.4. Rollback is more than an image tag

An older entry can carry different charts, parameters, and manifests. Older artifacts may have been purged by the registry. Databases or external systems may have received irreversible changes.

Do not rely on the word “rollback” to expect automatic reverse migrations, compensating jobs, or data restoration. Those steps require a separately tested runbook.

## 12. Verifying recovery when Git and runtime temporarily diverge

After a history rollback, the cluster may be running the older good config while the Application still tracks Git holding the faulty config. OutOfSync at that moment can accurately reflect that difference.

Do not mechanically wait for `Synced` and conclude rollback failed. Verify the operation and runtime first.

Example:

~~~bash
argocd app wait catalog-prod \
  --app-namespace argocd \
  --operation \
  --health \
  --timeout 300
~~~

Options for [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/) must match your CLI version. That command checks specified conditions and does not replace artifact verification or functional checks.

Inspect images on the Deployment:

~~~bash
kubectl --context prod-cluster \
  -n catalog-prod get deployment catalog \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'
~~~

Inspect images and image IDs on Pods:

~~~bash
kubectl --context prod-cluster \
  -n catalog-prod get pods \
  -l app.kubernetes.io/name=catalog \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .status.containerStatuses[*]}{"  "}{.name}{" image="}{.image}{" imageID="}{.imageID}{"\n"}{end}{end}'
~~~

Adapt context, namespace, resource, and labels to your environment. A healthy Deployment template while Pods from the faulty rollout linger may mean recovery is incomplete.

[Kubernetes Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) describes rollouts and replica states. Combine controller data with live application request checks.

### 12.1. An old tag is not necessarily the old artifact

If tag `1.4.1` was overwritten, reverting to that string may fail to retrieve the content that previously ran well.

[Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) distinguishes tags from digests. For recovery plans requiring exact reproducibility, record artifacts by appropriate immutable identifiers and retain artifacts under retention policies.

For multi-architecture images, index digests and per-platform digests can differ. Match the right object when using `imageID` as evidence.

### 12.2. Reconciling canonical state

After runtime has recovered:

1. Create or merge a canonical change restoring the good artifact.
2. Verify desired output from that new revision.
3. Run an appropriate sync so source and live state converge.
4. Confirm Synced/Healthy alongside runtime checks per criteria.
5. Keep the updater within controlled scope until policy is ready to resume.

Never re-enable automated sync while Git still depicts the faulty artifact expecting it to realize a rollback just happened.

## 13. Example runbook for a faulty image

Assumptions:

~~~text
Application: catalog-prod
Good image: 1.4.1, artifact D1
Faulty image: 1.4.3, artifact D3
Write-back: Git
Deployment branch: main
Effective image source: identified via render
~~~

`D1` and `D3` are explanatory labels, not valid digests to copy into manifests.

### 13.1. Isolating changes

- Record current revision, image, and operation.
- Block further deployments outside defined exceptions.
- Put the image/application updater into a state where it stops selecting or writing unintended changes.
- Inspect commits/PRs already generated by the bot.
- Confirm no other writer is changing the same image.

Never start by deleting Pods trying to “get the old image back”. New Pods can simply spawn from the faulty desired template.

### 13.2. Restoring the good artifact

Pick a verified path:

~~~text
Fix canonical Git to D1
  → review
  → sync with appropriate permissions and gates
  → verify runtime
~~~

or:

~~~text
History rollback for fast recovery
  → verify operation and runtime
  → fix canonical Git to D1
  → converge desired and live state
~~~

Do not mix both paths with concurrent mutation commands before knowing which command owns the operation or desired image.

### 13.3. Updating policy after the incident

If D1 must stay during investigation, keep an appropriate freeze in place. When preparing to open a fix `1.4.4`, you can craft a narrow policy for only the verified candidate.

Illustrative direction for the semver strategy:

~~~yaml
commonUpdateSettings:
  updateStrategy: semver
  allowTags: 'regexp:^1\.4\.4$'
  ignoreTags:
    - "1.4.3"
~~~

This policy expresses accepting only that specific tag in the example, rather than opening the entire 1.4 branch. Re-verify `imageName` constraints, platforms, and other conditions before use.

It also does not verify `1.4.4` passed testing. Release records must attach to the actual artifact, not just a tag name matching regex.

## 14. Emergency exceptions during a freeze

A practical freeze must allow scoped incident response instead of forcing operators to open all of production.

Minimum exception record:

~~~text
incident/change:
Application and cluster:
permitted artifact/revision:
reason:
executor and approver per process:
which gate is modified:
duration/expiration:
completion criteria:
how gate is restored:
runtime evidence:
~~~

If `manualSync: true` is enabled on a broad window, manual sync capability can apply to many Applications inside that window, not just the single command you are preparing.

Always verify the scope of an exception and operator permissions. Do not open a project-wide wildcard to handle one Application without proper justification.

After the action, read back the gate. A deployment command succeeding does not prove the freeze was restored.

Never tweak schedules with obscure timestamps or hypothetical timezones to carve out an unrecorded temporary hole. Explicit exceptions are far easier to audit than an edited cron schedule that gets forgotten.

## 15. Reopening releases in a controlled manner

Unfreezing should not be a one-step deletion of `ignoreTags: ["*"]` letting everything fire simultaneously.

A designed sequence:

1. Check canonical Git and effective images.
2. Audit the PR/commit backlog and close or supersede stale proposals.
3. Confirm faulty artifacts are excluded from policy in the right scope.
4. Pick the first approved artifact or candidate set.
5. Check candidate compatibility, schema, and rendering.
6. Open selection/write-back for a narrow scope.
7. Review the resulting desired-state change.
8. Open the deployment path via an appropriate window or exception.
9. Verify sync, health, and runtime.
10. Restore broader automation cadence once criteria are met.

Steps can be arranged differently per architecture, provided one principle holds: artifacts are approved before workloads move to them.

### 15.1. Do not blindly restore an outdated baseline

During a freeze, things may have changed:

- Images were revoked.
- Credentials or policies changed.
- Newer tags passed or failed testing.
- Dependencies or database schemas differ from before.
- A new AppProject or ApplicationSet took effect.

The old baseline is reference data, not necessarily a configuration safe to turn back on untouched.

### 15.2. Do not let a scheduled opening substitute for a release decision

An expiring deny window only changes a scheduled gate condition. It does not prove the backlog was reviewed.

If the process requires human approval of candidates before opening, enforce a gate representing that approval. Never treat a wall clock as evidence of quality approval.

## 16. Hands-on exercise: freeze, rollback, and restoring automation

Use a dedicated lab Application and repository. Never test creating faulty versions in production.

Prepare clearly identifiable artifacts:

~~~text
A: returns good version information.
B: represents a controlled test failure.
C: verified fix build.
~~~

You can use a demo app displaying its version or a dedicated test configuration. Keep old artifacts available for recovery.

### 16.1. Testing a freeze at the selection layer

1. Run A and record revision/digest.
2. Apply the ignore-all-tags policy or designed freeze selector.
3. Wait to confirm the controller picked up the config and check in-flight work.
4. Publish a new candidate in the lab.
5. Confirm no unintended write-back occurs.
6. Confirm no other writer path alters the desired image.

### 16.2. Testing blocking sync alone to observe backlog

In a separate test pass:

1. Let the updater continue generating desired state.
2. Block sync via the lab mechanism.
3. Produce another new candidate.
4. Observe Git or Application parameters change.
5. Confirm the workload has not changed.
6. Audit the candidate before intentionally opening the gate.

This pass proves “not deployed yet” differs from “desired state unchanged”.

### 16.3. Testing rollback without re-selection

1. Move the lab to B per the test procedure.
2. Record failure signals.
3. Control updater and sync per runbook.
4. Restore A via a chosen path.
5. Verify healthy runtime.
6. Return canonical state to A if not done yet.
7. Keep B excluded from policy and verify through one subsequent cycle.
8. Only open C once approval evidence exists.

You do not need many consecutive rollback commands to prove resilience. The goal is proving that after recovery, all controllers converge on the approved state.

### 16.4. Evidence table

| Scenario | Permitted image | Desired image | Runtime image | New write-back | Operation |
|---|---|---|---|---|---|
| Normal | Per policy | A | A | Per design | No errors |
| Selection freeze | No new candidates | A | A | Nothing unintended | Per baseline |
| Sync-only freeze | May allow B | B may be pending | A | May occur | Gated |
| Recovery | A or frozen | A after reconciliation | A | Controlled | Verified |
| Reopened | Approved C | C | C post-sync | Recorded | Succeeded |

Record unrun or insufficiently evidenced cases as well. Never fill runtime with the desired image merely because manifest rendering looks right.

## 17. Signs of incomplete coordination

| Sign | Gap to examine |
|---|---|
| Frozen yet bot still commits to deployment branch | Sync blocked, desired state unblocked |
| Rolled back then faulty image returned | Policy or writer not controlled |
| Edited values yet rendered image stays old/faulty | Effective override lives elsewhere |
| Child Application loses freeze settings | ApplicationSet / App of Apps source not updated |
| Lifting freeze causes mass rollouts | Backlog unreviewed and reopening scope too wide |
| Healthy yet user-facing errors persist | Runtime criteria missing or health checks insufficient |
| No updates occurred so assumed frozen | Haven't proved controller received gate |
| Deleted faulty tag to roll back yet lost good artifact | Registry retention and artifact identity unmanaged |
| Turned off updater yet workload still changed | In-flight operation or another writer active |
| Using cron schedules alone for all exceptions | Release decisions and operational permissions unclear |

A workflow meets its goal when it maintains consistency across image policy, desired state, and deployment permissions through all three states: normal, frozen, and recovery. Operators must be able to identify who selects images, who writes configuration, and who delivers that configuration into the cluster, then verify all components align behind the approved artifact.
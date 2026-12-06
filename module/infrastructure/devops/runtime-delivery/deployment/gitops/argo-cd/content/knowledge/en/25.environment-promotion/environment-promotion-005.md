# Distinguishing AllAtOnce, RollingSync, and External Release Orchestration

A GitOps change can give multiple Applications a new desired state. However, when an Application spec updates, when a sync starts, and when the workload actually becomes healthy are three distinct events. Choosing a release mechanism must depend on which event must be controlled and what evidence must pass before proceeding.

In ApplicationSet, `AllAtOnce` does not order groups like RollingSync. `RollingSync` orchestrates Application syncs by group and status. An external release system can additionally control artifacts, approvals, tests, metrics, and changes outside Argo CD.

This lesson compares these three approaches, clarifies boundaries with sync waves, Deployment RollingUpdate, and traffic canaries, and then builds a lab to observe a step held by `maxUpdate: 0`.

## 1. Separate the orchestration units

Multiple layers share the words "rolling" or "progressive":

| Mechanism | Primary Unit | What Not to Infer |
|---|---|---|
| ApplicationSet AllAtOnce | Set of Applications created/updated per desired state | Not automatically an atomic workload transaction |
| ApplicationSet RollingSync | Groups of Applications and their sync operations | Does not count Pod or traffic percentages |
| Sync phases/waves | Resources within a single Application sync | Does not coordinate independent Applications across a set |
| Deployment RollingUpdate | ReplicaSets/Pods of one Deployment | Does not manage promotion across environments |
| Argo Rollouts | Workload rollout, configurable canary/blue-green strategies | Not synonymous with ApplicationSet RollingSync |
| External orchestration | Release/candidate, Git changes, operations, and integrated gates | Should not create a second desired state conflicting with Git |

Argo Rollouts is a separate controller and mechanism for workload progressive delivery. It can work alongside Argo CD, but it is not another name for RollingSync. [Argo Rollouts concepts](https://argo-rollouts.readthedocs.io/en/stable/concepts/).

A system can use RollingSync across multiple clusters while each Application deploys a Deployment RollingUpdate or a canary Rollout internally. Layers must have clear responsibilities rather than lumping them together as one "auto-safe rollout."

## 2. Three timestamps that must be observed separately

~~~text
Application spec is updated
    → Application detects desired/live difference
    → sync operation is initiated
    → resources are applied
    → workload/health report changes
    → tests and business metrics provide sufficient evidence
~~~

Example:

~~~text
prod-a:
  spec.targetRevision = R2
  live ConfigMap still from R1
  no operation yet for R2
~~~

This can be a valid waiting state. Never report "prod-a deployed R2" solely from `spec.source.targetRevision`.

With RollingSync, do not assume Applications in later steps always keep the old revision in their specs. In Argo CD `v3.6.0` as referenced, the controller flow still updates desired Application specs per update policy; progressive sync logic decides which Applications get a sync operation attached in that step. [ApplicationSet controller v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/applicationset_controller.go), [progressive sync manager](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/progressivesync/progressive_sync.go).

When evaluating a different version, verify behavior directly rather than using a spec snapshot as runtime evidence.

## 3. AllAtOnce: no barrier between Application groups

Configuration:

~~~yaml
spec:
  strategy:
    type: AllAtOnce
~~~

This is the default option described in ApplicationSet documentation. Applications in the desired set can be created or updated without group-by-group staging like RollingSync.

"All at once" here does not guarantee every Kubernetes write happens at the exact same instant or every workload switches versions in the same second. Controllers, queues, target APIs, and workloads each have their own latencies. There is also no transactional rollback if one target fails after another succeeds.

### When children have no autosync

AllAtOnce can update the source spec of multiple Applications, while workloads still wait for manual operations or another tool.

~~~text
Template changes R1 → R2
    → Applications have desired R2
    → not necessarily any workload synced to R2 yet
~~~

### When children have autosync

Applications can auto-sync when autosync conditions are met. There is no built-in group gate forcing production to wait for canary to pass business tests.

An Application with its own sync window, permissions, or target error may be held while other Applications proceed. AllAtOnce does not remove those conditions.

### When is it suitable?

It can suit independent changes, accepted blast radii, or cases where sync ordering is decided externally. It can also serve as the foundation for a pipeline triggering Applications manually, provided children lack competing automation that bypasses the plan.

Do not pick AllAtOnce and rely on "maybe the controller processes the name canary first" as a release mechanism.

## 4. RollingSync: ApplicationSet schedules syncs by group

RollingSync selects generated Applications by labels on the Applications themselves, organizes them into steps, and limits how many Applications update concurrently within a step.

Example:

~~~text
Step 1: canary
    → meets progression criteria
Step 2: qa, held for controlled execution
    → meets progression criteria
Step 3: prod, at most one Application updating per mechanism
~~~

Per referenced documentation:

- Progressive Syncs must be explicitly enabled and are described as experimental depending on the corresponding release/docs.
- RollingSync disables autosync on the Applications it manages so the set itself orchestrates operations.
- It watches for changes/OutOfSync states, including source changes outside the manifest set.
- Syncs are initiated via Application operations and respect sync windows per documented behavior.
- Applications not belonging to any step are not automatically processed by rolling sync; a separate workflow is needed.
- Status gates do not automatically cover all business tests or SLOs.

Verify the image, controller flags, CRDs, and documentation for your exact release before using. Do not simply add `strategy.type: RollingSync` and assume the feature is active. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/).

### Enable the feature

One documented configuration approach merges into `argocd-cmd-params-cm`:

~~~yaml
data:
  applicationsetcontroller.enable.progressive.syncs: "true"
~~~

Corresponding flags or environment variables also exist depending on the installation method. This is not an instruction to replace the entire shared ConfigMap. Administrators must apply it through the installation source, confirm the rollout/runtime picked up the new setting, and verify in a lab.

`kubectl apply --dry-run=server` can assist with schema validation, but does not prove the rollout scheduler is enabled or working properly.

## 5. Labels and maxUpdate decide which Applications advance

Strategy snippet:

~~~yaml
strategy:
  type: RollingSync
  rollingSync:
    steps:
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["canary"]
        maxUpdate: 1
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["qa"]
        maxUpdate: 0
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["prod"]
        maxUpdate: 1
~~~

The label must appear on `template.metadata.labels` or the corresponding generated Application output. Labels present only on Pods or cluster Secrets do not automatically become Application labels; map them explicitly if sourced from cluster metadata.

### Meaning of maxUpdate

| Value | Meaning in Group |
|---|---|
| Unset | Defaults to allowing the entire group per documented semantics |
| `1` | Limits concurrent updating Applications to one per controller counting logic |
| `"10%"` | Limits by percentage of Applications in the group |
| `0` | Does not automatically grant updates to Applications matching this step |

For positive percentages, documentation describes rounding down with a minimum of one Application. For example, 10% of a three-Application group can still allow one Application. It is not 0.3 Applications.

Important notes:

- The unit is an Application, not Pods, replicas, requests, or users.
- One Application may contain workloads far larger than every other Application in the group.
- Controller limits do not automatically govern manual operations or external actors outside the mechanism.
- `maxUpdate: 0` is a rollout control, not an ACL blocking users who have sync permissions.
- Invalid selector/maxUpdate configurations must be checked; never assume every invalid config fails closed safely.

Use disjoint rings and verify each Application belongs to its intended step. Avoid empty or overlapping selectors that make an Application match multiple steps; check version-specific validation conditions and logs.

## 6. Health gates and limits to understand

RollingSync uses Application status to decide step progression. In the referenced `v3.6.0` implementation, internal states such as Waiting, Pending, Progressing, and Healthy are stored in ApplicationSet status; transitioning from Progressing to Healthy evaluates Application sync/health per release logic.

Do not confuse three things:

~~~text
ApplicationSet.status.applicationStatus
Application.status.sync / health
Service/SLO evidence outside Argo CD
~~~

A Healthy Application may still be insufficient to conclude:

- The exact artifact from staging is running on every Pod.
- Post-rollout error rates have stabilized.
- Data migrations met business criteria.
- Canary traffic received enough samples for evaluation.
- A system outside Kubernetes completed its change.
- Human approval remains valid for the exact candidate.

If those gates are needed, integrate appropriate verification or use external orchestration. Resource hooks can support certain checks during a sync, but require designing timeouts, idempotency, and side effects; do not treat hooks as a complete release approval system. [Resource hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_hooks/).

Do not rely on timeout descriptions from an older version to assume a step automatically counts as successful after a number of seconds. Cross-check the exact running release and active health checks.

## 7. RollingSync does not automatically freeze candidates

If a source tracks a branch, the branch can advance mid-rollout. You must know which candidate is rolling out and which revision each operation uses.

In the referenced `v3.6.0` code, sync operations created by RollingSync attach the revision/revisions recorded for the Application when the step opens. This is an implementation detail worth verifying rather than turning into a universal guarantee across all versions or non-Git inputs.

Your release process should still:

- Record the candidate artifact and config revision.
- Hold or serialize changes during controlled rollout windows.
- Inspect actual operations and runtime state.
- Handle a new candidate arriving mid-flight per clear policy.
- Avoid using a generic "current release" label that mixes evidence from two candidates.

If your goal is promoting a verified artifact, keep artifact identity inside each Application/source input; RollingSync only orchestrates syncs and does not create artifact provenance or approvals.

## 8. External release orchestration outside Argo CD

A pipeline or release system can orchestrate:

~~~text
Select candidate
    → verify provenance/artifact
    → open PR updating dev
    → wait for deploy and dev tests
    → staging approval
    → staging PR/operation
    → metric/functional gate
    → prod approval
    → prod PR/operation
    → verify and close release
~~~

Argo CD remains responsible for reconciling Kubernetes resources. The external system owns multi-step orchestration and evidence that Argo CD does not natively possess.

### Two common integration patterns

| Pattern | When Does Desired State Change? | Who Initiates Sync? |
|---|---|---|
| Pipeline updates Git per group, children use autosync | When the group is permitted to receive the candidate | Argo CD after Git changes and policy permits |
| Pipeline keeps controlled source, children lack autosync | Per chosen pinning/config model | Pipeline requests sync per group |

In the second pattern, use AllAtOnce or an Application generation setup that does not compete to issue operations. Do not let both a pipeline and RollingSync independently decide syncs across steps without clear role separation.

Intentional combinations are possible: RollingSync manages canary/prod, while a `maxUpdate: 0` step is synced only by the pipeline after an external gate. In that case, document strictly which step the pipeline opens and which permissions prevent other actors from bypassing the flow.

### External orchestration must keep Git as the clear control source

Avoid patterns where a pipeline runs `kubectl set image` against targets while Argo CD still desires the old artifact. Self-heal or another sync can revert to the old state.

Update the Git/Application source managed by the system, then observe Argo CD. When using revision-targeted operations, understand that specifies the revision for that operation rather than changing the Application's desired tracking policy.

## 9. Compare the three options

| Question | AllAtOnce | RollingSync | External Orchestration |
|---|---|---|---|
| Built-in Application group ordering? | Not via RollingSync mechanics | Yes | Defined by workflow |
| Auto-syncs children? | Depends on autosync/operations | Set can issue operations even when child autosync is off | Depends on integration |
| Concurrency limit per Application | No equivalent step maxUpdate | Yes, per group | Via workflow/concurrency policy |
| Human approval | Not built in | maxUpdate 0 needs extra workflow | Can be integrated |
| SLO/metric/functional gates | Not built in | Does not cover all gates automatically | Can be integrated |
| Percentage-based traffic shifting | No | No | Needs suitable traffic controller/system |
| Non-Kubernetes changes | Not orchestrated | Not covered | Can be integrated |
| Complexity | Minimal group config | Adds feature flags/labels/status/policy | Adds workflows, credentials, retries, and audit |
| Partial failure accountability | Needs separate workflow | Holds/advances per status and incident plan | Workflow must handle explicitly |
| Atomic multi-target rollback | No | No | Does not exist automatically just because a workflow exists |

"External" is not inherently better. If you only have independent Applications, complex workflow machinery may not pay off. If you require approvals, integration tests, and cross-system SLOs, RollingSync's health gate may not suffice.

## 10. Lab: observe AllAtOnce and RollingSync

The lab uses a ConfigMap to clearly observe operations and revisions without fully simulating service health/runtime. Ring names are strictly lab labels.

### 10.1. Prerequisites

You need:

- A lab Argo CD instance with compatible ApplicationSet/CRDs.
- Progressive Syncs enabled and verified by an administrator.
- `create-update` policy effective.
- Four namespaces: `rollout-canary`, `rollout-qa`, `rollout-prod-a`, `rollout-prod-b`.
- Project `rollout-lab` allowing the exact repo, destinations, and ConfigMaps.
- Appropriate target rights and observation access.
- A repo containing `workload/configmap.yaml`.
- No other actor syncing or editing lab Applications.

Initial source:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rollout-proof
data:
  release: "one"
~~~

Commit/push and record full SHA R1. Then create a commit R2 changing `release: "two"`. Placeholders in manifests must be replaced with real SHAs.

### 10.2. AllAtOnce baseline without autosync

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: rollout-comparison
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - id: canary
            ring: canary
            namespace: rollout-canary
          - id: qa
            ring: qa
            namespace: rollout-qa
          - id: prod-a
            ring: prod
            namespace: rollout-prod-a
          - id: prod-b
            ring: prod
            namespace: rollout-prod-b
  strategy:
    type: AllAtOnce
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'rollout-{{.id}}'
      labels:
        delivery.example.com/lab: rollout-comparison
        delivery.example.com/ring: '{{.ring}}'
    spec:
      project: rollout-lab
      source:
        repoURL: https://github.com/example/rollout-comparison.git
        targetRevision: "<FULL_R1_COMMIT>"
        path: workload
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

Replace repo/SHA, save `rollout-comparison.yaml`, preview, and apply:

~~~bash
argocd appset generate rollout-comparison.yaml -o yaml

kubectl --context=argocd-lab apply -f rollout-comparison.yaml
~~~

Expect four Applications to be created. Because automated sync is absent from the template, do not assume the four ConfigMaps are deployed yet.

Explicitly sync the baseline:

~~~bash
argocd app sync rollout-canary
argocd app sync rollout-qa
argocd app sync rollout-prod-a
argocd app sync rollout-prod-b
~~~

Verify all four namespaces have `rollout-proof` with `release: one` and the Applications reflect revision R1 properly.

Observation: AllAtOnce created/updated the Applications but did not automatically sync workloads in this baseline configuration.

### 10.3. Switch to RollingSync while keeping R1

Replace `strategy` with:

~~~yaml
strategy:
  type: RollingSync
  rollingSync:
    steps:
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["canary"]
        maxUpdate: 1
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["qa"]
        maxUpdate: 0
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["prod"]
        maxUpdate: 1
~~~

Apply via the lab management source. Check statuses and logs for absence of feature, selector, or validation errors. Because the baseline already matches R1, do not expect every Application to receive a new operation solely from changing the strategy.

Now update `template.spec.source.targetRevision` to published R2 and apply.

### 10.4. Observe spec, operation, and runtime separately

~~~bash
kubectl --context=argocd-lab -n argocd get applications \
  -l delivery.example.com/lab=rollout-comparison -o json |
  jq '.items[] | {
    name: .metadata.name,
    ring: .metadata.labels["delivery.example.com/ring"],
    desired: .spec.source.targetRevision,
    sync: .status.sync,
    health: .status.health,
    operation: .operation,
    lastOperation: .status.operationState
  }'

kubectl --context=argocd-lab -n argocd \
  get applicationset rollout-comparison -o json |
  jq '{
    conditions: .status.conditions,
    rollout: .status.applicationStatus
  }'
~~~

Expected outcomes to verify on your release:

1. Canary is granted an operation by the controller per rollout logic.
2. Canary reaches the corresponding status conditions for R2.
3. QA waits due to `maxUpdate: 0`.
4. Prod does not automatically advance past QA.
5. QA/prod specs may already show R2 while live ConfigMaps remain `one`.

Inspect runtime:

~~~bash
kubectl --context=argocd-lab -n rollout-canary \
  get configmap rollout-proof -o jsonpath='{.data.release}'

kubectl --context=argocd-lab -n rollout-qa \
  get configmap rollout-proof -o jsonpath='{.data.release}'

kubectl --context=argocd-lab -n rollout-prod-a \
  get configmap rollout-proof -o jsonpath='{.data.release}'
~~~

ConfigMaps sync very quickly, so a single list command might miss transient intermediate states. Use logs, timestamps, and operation records. The lab does not prove soak windows or SLOs because ConfigMaps do not emit those signals.

### 10.5. Advance QA via an authorized operation

After the defined lab gate:

~~~bash
argocd app diff rollout-qa
argocd app sync rollout-qa
argocd app wait rollout-qa --sync --health --timeout 120
~~~

Once QA is manually synced and achieves the required status, subsequent steps can proceed under RollingSync. Prod has two Applications with `maxUpdate: 1`; the controller advances them within the concurrency limit and status checks.

Do not promise `prod-a` always precedes `prod-b` without a specific ordering contract. Inspect logs and operations rather than relying on naming.

With fast syncs, deeper concurrency testing can use a lab workload with controlled Progressing health, though that is a separate test with explicit timeouts and cleanup. Never slow down or break production workloads to test.

### 10.6. maxUpdate 0 is not a permission blocking sync

Anyone with permission to sync a later Application can request an operation independently. Therefore, never test bypasses on production; in the lab, simply note this as a permission requiring governance.

If your process mandates QA approval before prod, combine RBAC, Git/set update permissions, policies, and audit to control who can sync prod or alter rings/strategies. A rollout field does not replace an ACL.

## 11. Compare with external orchestration

To let an external system own sync ordering instead of RollingSync, set up a model without competing schedulers. For example:

~~~text
ApplicationSet AllAtOnce
    +
children without autosync
    +
pipeline syncs each group only after gates
~~~

Pseudocode:

~~~text
candidate = selected artifact/config
lock rollout for this scope

assert desired inputs still match candidate
sync canary group
wait for sync + health + exact revision
run smoke tests and observe
require canary gate PASS

request/validate QA approval
sync QA
verify exact candidate and integration tests

require production gate PASS
sync prod-a
verify
sync prod-b
verify

record evidence and close rollout
~~~

External orchestration must handle:

- Timeouts, retries, and partial results.
- Distinguishing missing gate data from a gate PASS.
- A new candidate arriving mid-execution.
- Binding approvals to the exact artifact/config/target.
- Idempotency when jobs rerun.
- Least-privilege permissions scoped as needed.
- Reverting desired state and handling data impacts if necessary.

If choosing per-group Git updates combined with autosync, the pipeline may not need Argo CD API sync permissions. Still, permission to merge desired state remains deployment authority and requires governance.

Do not merely flip strategy from RollingSync to AllAtOnce to "pause." If the template retains previously configured autosync, changing strategy can alter child behavior. Inspect desired/live policies and test in a lab before transferring orchestration control.

## 12. Interactions with waves, hooks, and sync windows

### Sync waves inside one Application

Waves can deploy ConfigMaps, Deployments, migrations, or other resources sequentially inside a single Application. RollingSync picks which Application starts; waves govern order inside that operation.

Resource waves do not queue independent Applications across a fleet. For App of Apps and health customizations, design explicitly; do not infer a system-wide gate from one annotation. [Sync phases and waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### Hooks

A hook running migrations or tests can participate in an Application operation. Know when hooks rerun, whether retries repeat side effects, and what happens if the controller or target loses connectivity.

Do not put a non-idempotent migration into multiple Applications and assume `maxUpdate` guarantees a single system-wide data effect.

### Sync windows

RollingSync respects sync windows per documented behavior. A step may be selected while its operation remains blocked by time or permission constraints.

A window is not a business approval and does not prove an artifact was verified. External pipelines must also respect windows or handle override permissions per policy. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

## 13. When a rollout stalls or partially fails

Before retrying or opening a step:

~~~text
Which candidate?
Which Application?
Which desired spec?
Which revision is the operation using?
Which sync/health states and timestamps?
Which live artifact/resources?
Which gate has not passed?
Who holds orchestration authority?
~~~

Diagnostic table:

| Symptom | Checks |
|---|---|
| No RollingSync operation | Feature flag, strategy, selector, OutOfSync status, and update policy |
| QA stuck waiting | Intentional `maxUpdate: 0`, manual operation, or unmet health/sync |
| Prod runs too early | Overlapping labels/steps, manual sync, autosync/other actor |
| `maxUpdate` behaves unexpectedly | Application unit, percent rounding, actual group membership, Pending/Progressing states |
| App spec updated but workload old | Possibly waiting for an operation, not necessarily a source update error |
| Canary Healthy yet service fails | Health check does not cover business logic or wrong candidate |
| Step selected but sync doesn't run | Sync window, permissions, another active operation, or target issue |
| New commit alters mid-rollout state | Desired input/candidate changed mid-rollout; verify versions and operations |

Never resolve every failure by manually syncing the entire fleet. Doing so can bypass the mechanism meant to limit initial blast radius.

To restore an old release, fix the proper desired source and inspect automation and data. RollingSync does not provide a transactional rollback across all Applications. Already-changed resources or executed hooks may require separate handling.

## 14. Control sources and one decision-maker per step

A design should answer:

| Decision | Owner |
|---|---|
| Which artifact/config is released? | Candidate/promotion process |
| Which ring does an Application belong to? | Controlled inventory/template |
| When can a group begin syncing? | RollingSync or external workflow per role split |
| In what order do resources apply inside an Application? | Sync phases/waves/hooks and workload controllers |
| How does traffic shift? | Configured traffic/rollout system |
| Did service gates pass? | Defined verification/approval suite |

Multiple systems can collaborate, provided each decision has a single accountable owner. Never let manual sync, autosync, RollingSync, and pipelines independently issue updates for the same group without an explicit contract.

Permission to edit rings, strategies, or templates can alter the deployment path. Review these as operational changes, not decorative metadata.

## 15. Lab completion criteria

Learners should have evidence of:

1. AllAtOnce creating/updating Applications without auto-syncing workloads when children lack autosync.
2. Progressive Syncs actually enabled on the lab release.
3. Each Application belonging to its single intended step.
4. RollingSync issuing an operation for canary despite the template omitting autosync.
5. QA held by `maxUpdate: 0` as designed.
6. Clear separation between desired spec and live resources.
7. After authorized QA sync, prod advancing according to `maxUpdate`.
8. Not equating Application percentages with traffic percentages.
9. Having a workflow preventing external actors from unintentionally bypassing gates.
10. Knowing when external orchestration/gates are needed and how to avoid competing writers.

Clean up the lab after identifying which controllers could still issue operations or recreate Applications. Inventory resources retained by preserve policies, clean up target namespaces, and keep target credentials until all connection-dependent cleanup finishes.

## 16. Self-check questions

1. Why might AllAtOnce not make every workload automatically deploy?
2. At what levels does RollingSync coordinate specs, operations, and runtime?
3. How does `maxUpdate: 10%` calculated on Applications differ from 10% traffic?
4. Why is `maxUpdate: 0` not a security gate?
5. Can Pod labels automatically be used for step selection?
6. Why is Healthy insufficient for all release verification?
7. What must be recorded and checked when a branch advances mid-rollout?
8. Why shouldn't a pipeline and RollingSync independently decide every operation?
9. How do sync waves and Deployment RollingUpdate differ from RollingSync?
10. When a rollout fails partially, why is there no automatic transactional rollback across all targets?

## References

- [ApplicationSet Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/): AllAtOnce, RollingSync, maxUpdate, and feature enablement.
- [Progressive sync manager v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/progressivesync/progressive_sync.go), [ApplicationSet controller v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/applicationset_controller.go): verifying spec updates, status, and operations.
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): Application management policies.
- [Sync phases and waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/), [Resource hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_hooks/): ordering and tasks within an Application sync.
- [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/): sync timing constraints.
- [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/): waiting for Application conditions.
- [Argo Rollouts concepts](https://argo-rollouts.readthedocs.io/en/stable/concepts/): workload progressive delivery and scope differences.
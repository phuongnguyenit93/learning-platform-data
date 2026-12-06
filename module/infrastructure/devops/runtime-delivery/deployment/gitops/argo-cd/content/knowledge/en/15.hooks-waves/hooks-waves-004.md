# Coordinating Phase, Wave, Resource Kind, and Health in Apply Order

A sync operation typically includes multiple resource types: configurations, access permissions, preparation Jobs, workloads, and post-deployment checks. Argo CD needs an order to submit those operations and a way to know the preceding step satisfies the conditions to move forward.

Phase determines the stage, wave subdivides ordering within the stage, kind and name help sort the remaining tasks, and health or completion status provides the wait signal. Setting wave numbers without designing completion signals can cause a workflow to run too early or wait indefinitely. This lesson combines those elements into an observable plan.

## 1. Separating Apply Order from Task Completion

There are two distinct questions:

| Question | Example |
| --- | --- |
| Which resource is submitted for processing first? | ConfigMap before the Job that uses it |
| When is the work considered to meet its condition? | Job completes, Deployment reaches appropriate ready state |

The API accepting a Deployment does not mean the Pod has pulled its image and become Ready. Creating a custom resource does not mean the operator has provisioned external resources. Creating a Service does not prove the application behind it returns the right response.

You can visualize this as:

~~~text
Sort tasks to be executed
        |
        v
Send operations to the Kubernetes API
        |
        v
Kubernetes controller / operator reconciles
        |
        v
Argo CD observes status/health or hook completion
        |
        v
Decide whether to advance according to the plan
~~~

Wave numbers assist ordering, while status data and health assessments determine whether Argo CD has sufficient signals to wait.

## 2. Baseline Order: Phase, Wave, Kind, Name

The baseline order is described in four layers:

1. Phase.
2. Wave within the phase.
3. Kind ordering defined by the tool.
4. Resource name when earlier layers are equal.

Example:

| Resource | Phase | Wave |
| --- | --- | ---: |
| Pre-check Job | PreSync | 10 |
| ConfigMap | Sync | -2 |
| Preparation Job | Sync | -1 |
| Deployment | Sync | 0 |
| Post-check Job | PostSync | -10 |

PreSync wave 10 still precedes Sync wave -2. PostSync wave -10 still belongs to the stage after Sync and does not jump ahead merely because its number is smaller.

Do not read waves as a single number line across all phases. Sort by phase first, then compare waves within the phase.

The task-sorting code expresses this baseline order along with several special dependency adjustments. Operational documentation should be cross-checked against the version in use when investigating specific cases. [Sync task ordering](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_tasks.go)

## 3. Phase Defines Stage Purpose

Common phases in a sync operation:

| Phase / hook type | Role |
| --- | --- |
| PreSync | Checks or preparation before the main sync stage |
| Sync | Applying regular resources and Sync hooks |
| PostSync | Work after prior deployment conditions are met under sync rules |
| SyncFail | Work executed when sync fails |
| Skip | Marks a resource not to be applied under that mechanism |

Annotation example:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
~~~

Regular resources without a hook annotation participate in the Sync stage. Hooks can be various resource kinds, though Jobs are typically suitable when representing a task with a completion outcome.

Do not turn everything into a hook just to impose order. Regular ConfigMaps and Deployments can still be assigned waves; hooks should represent lifecycle roles within an operation.

If a PreSync check fails, the main sync stage does not proceed as a successful run. If PostSync fails, earlier resources may already have been deployed; a failed operation status does not automatically roll them back. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

Hooks for Application deletion belong to a different lifecycle; do not use them in place of apply ordering in this lesson.

## 4. Waves Subdivide a Phase

Annotation:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-2"
~~~

A wave is an integer represented as an annotation string. When omitted, the default wave is 0. Negative numbers can be used for steps needed before wave 0 within the same phase.

A readable breakdown:

~~~text
Sync wave -2: configuration and input prerequisites
Sync wave -1: preparation task that must complete
Sync wave  0: main workload
Sync wave  1: downstream dependent component, if justified
~~~

You do not need a separate wave per resource. Too many levels lengthen the plan and make circular dependencies easier to introduce. Independent resources in the same step can share a wave.

Do not use filenames like `00-config.yaml` or YAML document order as a substitute for waves. Argo CD builds tasks from manifests and sorts them by its own rules; filenames are not a sync contract.

Nor is a wave a recurring schedule. A Job in wave -1 does not automatically run every minute; it still belongs to an operation and the resource/hook lifecycle.

## 5. Kind and Name Are Sorted After Phase/Wave

Within the same phase and wave, the sync engine has a defined kind ordering. Kinds such as Namespace, configurations, permissions, and workloads are processed according to the version's list, and name breaks ties at the same level.

This does not mean alphabetical order of kinds decides everything. Nor should you rename resources to `aaa-...` to model a critical dependency.

For example, if a Job must finish before a Deployment, place them in two waves with clear completion signals. Naming a Job `aaa-prepare` does not make it a reliable wait barrier while both resources remain at the same processing level.

Within the same wave, multiple operations may be processed closely together or in parallel as a group. Do not treat the sorted list as a promise of:

~~~text
Create resource A -> wait for A Healthy -> create resource B -> wait for B Healthy
~~~

for every pair in the same wave.

If a wait boundary is needed between A and B, express it via appropriate phases/waves and status signals. Kind/name supports baseline ordering; it does not replace the application's dependency model.

## 6. Special Adjustments Exist, Not a General Dependency Graph

The sync engine has special handling for important Kubernetes relationships, such as Namespace before resources referencing that namespace, and CRDs before corresponding custom resources. This can adjust task placement relative to the baseline order.

Do not infer that Argo CD automatically parses every reference such as:

- A Job needing a Secret via an environment variable.
- An application needing a database to finish a migration.
- A custom resource needing an operator to become Ready.
- A Deployment needing a ConfigMap containing compatible data.
- A PostSync task needing an external service to have picked up configuration.

Those relationships must be designed and verified explicitly. Do not intentionally place a Namespace/CRD in a contradictory position and rely on an internal engine adjustment as a universal orchestrator.

For the lab, the namespace is created beforehand to focus on phase, wave, and health. In real environments, bootstrapping Namespaces, CRDs, and operators requires an explicit plan, especially when API/controller readiness lags behind resource creation.

There is no general dependency graph automatically built from names, labels, or reference fields across arbitrary manifests.

## 7. Health Makes Transitions Meaningful

After sending operations, Argo CD observes resource status and hook results to advance through the plan. A resource still Progressing in a prior step can hold back subsequent steps from executing.

Example:

~~~text
Sync -2: ConfigMap created
          |
          v
Sync -1: Job running -> workload not transitioned yet
          |
          v
Sync 0:  Deployment applied but not Ready yet
          |
          v
PostSync: waits for prior conditions before running
~~~

Health must be read at the right layer. A resource's health is not automatically inherited recursively from every child resource. The resource's controller must publish the needed signals in status so Argo CD's health assessment can use them.

A custom resource without a suitable health check may fail to create the wait gate the team expects. If you want to wait for an operator to finish work, you need a status contract and matching health assessment, not merely placing the CR in a lower wave. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Conversely, a health check that always returns Healthy can allow later steps to run even though the real work has not finished. Wait design depends on signal quality, not just annotation structure.

## 8. Operation Succeeded Does Not Replace Final Health Verification

Do not oversimplify every case to "sync always waits for all resources to be Healthy before Succeeded."

Some processing branches, such as when the final wave contains only regular resources and no further tasks require advancing, can finish the operation once applying succeeds. Workloads may continue starting up or fail afterward.

When a PostSync hook exists, transitioning to that phase enforces conditions around Sync completion and corresponding health. The lab uses PostSync to observe that transition condition. Even so, after an operation you must still check sync/health separately and test the application when required.

If a workflow needs to wait for overall state, you can use:

~~~shell
argocd app wait phase-wave-lab --sync --health --operation --timeout 300
~~~

`wait` does not by itself prove the right revision or business result. Cross-check `operationState` and resource states afterward.

The wave-completion branches in the sync engine code help explain why operation phase and health are not a single piece of information. [Phase/wave progress handling](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

## 9. Distinguish Inter-Wave Delay from Readiness

Argo CD has a delay buffer between waves to give other controllers a chance to update status. Its value and configuration must be checked against your installation; do not use that buffer as a business-completion wait timer.

A pause of a few seconds does not prove:

- The database has the new schema.
- A certificate has been issued.
- An image has finished pulling.
- A Service has endpoints responding properly.
- An external API has finished an operation.

If a task takes 40 seconds, raising the system-wide delay to 40 seconds for every wave is an imprecise orchestration approach. Use a Job with a completion outcome or a controller with accurate status and health to wait for real conditions.

If status is failing or not updating, increasing the delay will not produce the missing signal. First inspect messages, `observedGeneration`, conditions, and relevant controller logs.

Similarly, reducing the delay to "deploy faster" can cause the system to read stale status sooner. Measure the slow part and understand the status contract before tuning system-wide parameters.

## 10. Avoid Circular Dependencies and Wrong-Phase Dependencies

Example of a wrong-phase dependency:

~~~text
PreSync Job needs Secret created at Sync wave -20
~~~

The number -20 does not move a regular Secret across the phase boundary to exist before PreSync. On the first deployment, the Secret may not exist yet. On later runs, the Job may read an old value instead of the new configuration.

Design options include managing that input ahead of time, placing the preparation component in an appropriate phase with a verified lifecycle, or moving the Job to a Sync wave after the config. Choose based on purpose and actual lifecycle, not by adding negative numbers until one test happens to work.

Example of a circular dependency:

~~~text
Database CR at wave -1 is Ready only when the application exists
Application Deployment at wave 0 waits for Database CR Healthy
~~~

Neither step can satisfy the condition to create the other. You must separate bootstrap conditions from serving conditions or change how responsibilities are split.

A workflow can apply sequentially, but it cannot resolve an un-designed logical dependency cycle.

## 11. Scope Within One Application vs. Multiple Applications

Waves on resources primarily orchestrate tasks of that Application's operation. Do not put wave 0 on `app-a` and wave 1 on `app-b` and assume global ordering between two independent controller loops.

In app-of-apps, child Applications are resources of the parent. Creating or updating a child Application does not by itself prove the child's workload is Healthy. If the parent must wait for the child's health, there must be a suitable health mechanism for the Application resource and a clear management process.

Similarly, an ApplicationSet generating a group of Applications does not turn every internal wave of the children into a group-wide release sequence. Use an orchestration mechanism suited to multi-Application scope if the goal is grouped or per-cluster rollouts.

The lab uses only one Application so phase/wave relationships can be observed directly, without mixing in generator or parent Application flows.

## 12. Preparing the Lab Environment

Use:

~~~text
Application: phase-wave-lab
Namespace holding Application: argocd
Workload namespace: phase-wave-lab
Source: dedicated test repository/path
Sync: manual, whole Application
~~~

Create the lab namespace first following your environment's procedure. If it does not exist yet and you have permission in a test cluster:

~~~shell
kubectl create namespace phase-wave-lab
~~~

Point the Application to the directory containing the manifests below, with destination namespace `phase-wave-lab`. Do not enable auto-sync, Force, Replace, or skip-health in the baseline case.

The image `busybox:1.36.1` is an example for the lesson's shell commands. Verify it can be pulled and meets cluster policy before measuring order. You can substitute an approved shell image if you preserve the command semantics.

All tasks only log messages, read a ConfigMap, and wait on local signals. They do not call databases or external services. The exercise does not simulate a production transaction and does not provide real HTTP testing.

Place manifests in the Git source; do not apply files individually with `kubectl` and call that proof of Argo CD ordering.

## 13. PreSync with a Large Wave Still Runs Before Sync

Job manifest:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: before-check
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "10"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo phase-presync-start; sleep 5; echo phase-presync-complete
~~~

The Job is self-contained and does not read the ConfigMap created in the later phase. Wave 10 is intentional to demonstrate that phase is evaluated before wave.

`BeforeHookCreation` allows subsequent syncs to run a hook of the same name by replacing the old hook under that lifecycle. The exercise keeps objects/logs after execution for observation and avoids automatic TTL cleanup.

Do not add `HookSucceeded` in the baseline exercise if the goal is to read logs after the operation. In real environments, cleanup policy must balance evidence retention against leftover resources.

## 14. ConfigMap at Sync Wave -2

Manifest:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-2"
data:
  message: input-for-sync-job
~~~

Without a hook annotation, this is a regular resource in the Sync stage. Wave -2 does not place it before PreSync wave 10.

Creating the ConfigMap does not mean any service has finished work. It simply provides data for the task in the next wave.

If replaced with a Secret or configuration with external dependencies, design readiness conditions for the producer. Do not infer every existing ConfigMap/Secret holds valid values merely because the API saved it successfully.

## 15. Sync Hook Job at Wave -1 Waiting for Input Data

Manifest:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: prepare-check
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/sync-wave: "-1"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: prepare
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - test -s /settings/message && cat /settings/message && sleep 10 && echo phase-sync-job-complete
          volumeMounts:
            - name: settings
              mountPath: /settings
              readOnly: true
      volumes:
        - name: settings
          configMap:
            name: lab-settings
~~~

The Job reads the ConfigMap placed in the previous wave. The command checks that the file is non-empty, prints the value, and finishes after an illustrative wait.

Job completion is the signal for Argo CD to advance hook progress. If mounting fails or the command returns a non-zero exit code, later parts are not treated as a successful chain.

In a real environment, a migration Job must verify work outcomes, enforce timeouts, and handle safe re-execution. Exit code 0 is only as meaningful as the logic the Job performed; the exercise does not use an `echo` line to pretend to validate business data.

## 16. Deployment Wave 0 with Observable Readiness

Manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: delayed-workload
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: delayed-workload
  template:
    metadata:
      labels:
        app: delayed-workload
    spec:
      containers:
        - name: worker
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - sleep 20; touch /tmp/ready; sleep 3600
          readinessProbe:
            exec:
              command:
                - sh
                - -c
                - test -f /tmp/ready
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 3
~~~

The Pod starts, but readiness is not met until the file is created. Kubernetes updates readiness status, the Deployment controller updates its status, and Argo CD applies its corresponding health assessment.

Kubernetes distinguishes readiness from liveness; the exercise only needs a readiness signal for observation, without using liveness to trigger restart loops. [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

The lab application has no HTTP server. Ready here is a learning condition represented by a local file, not proof of an endpoint serving users.

The 20-second value only creates an observation window, not a promise of total rollout time. Image pulls, scheduling, controllers, and cluster conditions can make it take longer.

## 17. PostSync with a Negative Wave Still Runs After Sync

Manifest:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: after-check
  namespace: phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/sync-wave: "-10"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: observe
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo phase-postsync-observed
~~~

This Job records that it reached the PostSync phase. Wave -10 does not move it ahead of Sync ConfigMap -2 or PreSync 10.

This is a marker for observing Argo CD flow, not a smoke test of the Deployment. If you need a real smoke test, replace the logic with a specific endpoint/behavior check with clear criteria.

PostSync successfully creating a Job also does not prove the system will stay healthy forever. Resources can fail later; runtime observability and post-deployment testing still have their own roles.

## 18. Running and Reconstructing the Timeline

Commit/push all manifests to the lab Application source and record the full revision. Inspect rendered manifests first:

~~~shell
argocd app manifests phase-wave-lab --app-namespace argocd
argocd app diff phase-wave-lab --app-namespace argocd
~~~

Send a full Application sync:

~~~shell
argocd app sync phase-wave-lab --app-namespace argocd --async --prune=false --dry-run=false
~~~

Observe:

~~~shell
argocd app get phase-wave-lab --app-namespace argocd --show-operation -o yaml
kubectl -n phase-wave-lab get jobs,pods,deployments
~~~

While the Deployment is not yet Ready, read the health message and check whether `after-check` has a new run yet. After completion:

~~~shell
argocd app wait phase-wave-lab --app-namespace argocd --sync --health --operation --timeout 300
kubectl -n phase-wave-lab logs job/before-check
kubectl -n phase-wave-lab logs job/prepare-check
kubectl -n phase-wave-lab logs job/after-check
~~~

Check the exit code of each command. Read Job `startTime`/`completionTime`, Pod conditions, operation resource messages, and revision to build a table:

| Order to explain | Evidence |
| --- | --- |
| PreSync before Sync despite larger wave | `before-check` Job and operation phase |
| ConfigMap before `prepare-check` | Data mounted/read in declared waves |
| Preparation completes before later workload | Completion and task status |
| Deployment waits on readiness | Pod/Deployment status and health |
| PostSync after prior-step conditions | `after-check` Job of the current operation |

Timestamps have varying granularity and update times; do not use them to claim every API call must be separated by a fixed number of milliseconds.

## 19. PreSync Failure Case: Blocking Before the Main Deployment

In a separate test revision, change the `before-check` command to:

~~~yaml
command:
  - sh
  - -c
  - echo presync-failed-for-lab; exit 1
~~~

At the same time, change a marker in the Deployment Pod template so there is evidence of a new change to apply, for example:

~~~yaml
metadata:
  annotations:
    lab.example.com/release: blocked-by-presync
~~~

That annotation is in `Deployment.spec.template.metadata`, not a hook annotation.

Sync the full Application and observe the operation. Expect the new PreSync to fail and the main deployment stage of that run not to continue as a successful operation.

If the workload/ConfigMap from the baseline still remains, that is not evidence that the later phase was just applied. They may be resources from the previous run. Compare the template marker, operation revision, UID, and timestamps of the new hook.

Do not delete the baseline to make the output blank if the goal is to learn how to read partial states. Record which objects already existed and which changes were not deployed.

Restore PreSync to a succeeding command at the source before continuing the exercise. Do not use selective sync on the Deployment to bypass PreSync and call it a test of the same workflow.

## 20. Health-Not-Met Case: PostSync Has No New Run

After the baseline is healthy again, create a lab revision where readiness never succeeds, for example by changing the check path to a file that the command never creates:

~~~yaml
readinessProbe:
  exec:
    command:
      - sh
      - -c
      - test -f /tmp/never-created
~~~

Keep the workload command creating only `/tmp/ready` as before. Sync the full Application and observe the Deployment and operation.

Expect health of the new rollout not to meet the condition needed for a normal transition to PostSync. Read the actual message; after the progress deadline, the Deployment may report an error per the controller and version's health assessment.

The key check is that `after-check` has no new run belonging to this operation. The baseline `after-check` hook may still exist because `BeforeHookCreation` runs only when reaching the step to create the new hook. Compare UID, `creationTimestamp`, Job `startTime`, and operation resource results, rather than using name presence alone to conclude it ran.

Restore readiness to the correct path in Git, check the diff, and run again per plan. After recovery, verify the new PostSync run.

Failure exercises only use local signals in the lab namespace; do not disrupt real applications to learn how health blocks progression.

## 21. Options That Can Change Behavior

| Option | Effect to understand |
| --- | --- |
| Selective sync by selecting resources | Hooks do not run per the full sync flow |
| Apply-only strategy | May not execute hooks as designed in the workflow |
| Skip-health option | May alter the wait condition being demonstrated |
| Custom health override | May alter Healthy/Progressing conclusions |
| Force/Replace | May alter object lifecycle and re-execution work |
| Hook Job TTL cleanup | May remove resources/logs needed for reading |
| Auto-sync or concurrent actions | Multiple operations/timelines may interleave |
| Ignore/optimization scope | May cause resources not to be processed as assumed |

Selective sync does not run hooks per documentation; therefore this lesson requires a full Application sync. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Do not use dry-run as evidence of runtime completion order. Dry-run does not actually execute Jobs, start Pods, or wait for readiness as a real deployment does.

If results differ from expectations, check options and version before changing waves. Some differences stem from altered execution paths rather than misreading -1 or 0.

## 22. Prune Order Must Be Evaluated Separately

During prune, wave order can be reversed compared to creation: resources at higher waves are processed first under sync rules. The goal is to reduce the risk of removing inputs before dependent components.

Even so, do not infer every data relationship is protected solely by reversing numbers. A Job that modified a database, a custom resource with a finalizer, or external resources still require dedicated lifecycle processes.

`PruneLast`, propagation policy, and resource protection/confirmation options can make deletion plans differ from apply plans. The lab disables prune on the sync command to focus on apply order.

When cleaning up the lab, inspect what resources were created, which hooks still hold logs, and what the Git source requests. Do not use deleting the namespace as proof that the wave plan processed every resource in order.

## 23. Diagnosing by the Blocking Step

| Symptom | What to inspect |
| --- | --- |
| Negative wave still runs after positive-wave hook | Phase of each task |
| Same-wave resources do not wait for each other as expected | Are you confusing sort order with a health gate? |
| Job lacks inputs | Phase/wave of ConfigMap, Secret, permissions, and mounts |
| Stuck waiting at an early wave | Health messages, conditions, controller logs |
| Custom resource created and next step runs early | Does the health check truly reflect completion? |
| PostSync exists even though new rollout is not done | Do its UID/timestamp belong to the previous operation? |
| Hook does not run | Selective sync, strategy, rendered annotations, and operation |
| Operation Succeeded but app is not healthy | Apply-completion branch, runtime health, and wait conditions |
| Namespace/CRD placed differently than simple prediction | Sync engine dependency adjustments and actual manifests |
| Chain cannot advance | Circular dependency or condition that can never be met |

Do not just raise a wave to 100 or lower it to -100 to fix a broken health signal. Larger/smaller numbers only shift position within the corresponding scope; they do not make a controller publish missing data.

A good plan has only as many levels as needed, each with a clear purpose and verifiable transition criteria.

## 24. Completion Criteria

Deliverables after this lesson include:

- A resource table with phase, wave, kind, and purpose.
- An explanation of why PreSync wave 10 precedes Sync wave -2.
- Evidence that the preparation Job completed and the Deployment passed through a non-Ready state.
- Evidence of PostSync belonging to the right operation.
- Outcomes of the PreSync failure case and the readiness-not-met case.
- A description of limits regarding health, selective sync, and multi-Application scope.
- How to return the lab source to a well-defined state after experiments.

You understand coordination when you can answer two questions with data: "Why was this resource queued for processing here?" and "Which signal is Argo CD relying on to move to the next step?". Ordering and completion conditions must be designed together so the deployment workflow makes operational sense.

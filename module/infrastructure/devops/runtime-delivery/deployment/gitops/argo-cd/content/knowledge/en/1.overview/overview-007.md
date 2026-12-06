# Distinguishing Argo CD, Argo Workflows, Argo Rollouts, and Image Updater

## Lesson Objectives

After this lesson, you will be able to assign the right responsibilities to each tool in a Kubernetes delivery flow; recognize resources such as `Application`, `Workflow`, `Rollout`, and `ImageUpdater`; and explain how they collaborate from image building to deployment and release evaluation.

This lesson belongs to the **Overview** chapter of the `DEVOPS_ARGO_CD` module. The module focuses on Argo CD and GitOps; the remaining tools are placed alongside Argo CD to clarify responsibility boundaries and avoid misplaced expectations when designing Applications, automating image updates, or troubleshooting rollouts.

## 1. Four Tools Answering Four Questions

| Tool | Core question | Typical responsibilities |
| --- | --- | --- |
| **Argo CD** | Does the cluster match the desired deployment configuration? | Read config sources, render manifests, compare, and sync |
| **Argo Workflows** | In what order and dependencies must job steps run? | Orchestrate Kubernetes tasks via steps or DAGs |
| **Argo Rollouts** | By what strategy should traffic shift from stable to new version? | Canary, blue/green, pauses, analysis, and rollout progression control |
| **Argo CD Image Updater** | Which image satisfies update policies and where should that choice be written? | Watch images and update Application deployment inputs |

Four easy-to-remember verbs are **reconcile — execute — shift versions — update image references**. They describe primary roles; one tool may invoke another when configured, but that does not merge their roles automatically.

For instance, a development team wants to release `catalog-api:1.4.2`. Questions to settle include: who runs tests and builds; who records the chosen image; who delivers manifests to the cluster; and who decides how to gradually open traffic to the new version. Different tools can handle individual steps, and installing all four is not mandatory.

## 2. Argo CD: Managing Deployment State via GitOps

Argo CD is a declarative continuous delivery tool for Kubernetes. An `Application` specifies configuration source, revision, deployment target, and policy. Argo CD compares desired manifests against live resources, reports differences, and supports manual or automated sync. [Argo CD Overview](https://argo-cd.readthedocs.io/en/stable/).

Illustrative Application example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-prod
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: environments/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-prod
  syncPolicy: {}
```

This is a sample configuration: replace the repository with a real source; Argo CD, CRDs, access permissions, and the target namespace must be prepared. This Application does not enable automated sync yet.

If the source directory produces a Deployment, Argo CD manages that Deployment. If it produces a `Rollout`, Argo CD can deliver the `Rollout`, and the Argo Rollouts controller handles its rollout strategy. Application is the unit linking source to target, not another name for a Pod or a build pipeline.

Argo CD needs to be informed of the desired configuration. New source code or a new image appearing in a registry does not automatically mean the Application changes versions. For example, if Git still requests image `1.4.1`, an Application tracking that source can still be `Synced` even though `1.4.2` exists in the registry.

Sync status must also be read alongside health status: matching configuration does not prove all business behavior is working. [Sync and Health Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

## 3. Argo Workflows: Running Job Sequences on Kubernetes

Argo Workflows is a workflow engine for jobs running on Kubernetes. Workflows can be described as sequential steps or DAGs, where nodes represent tasks and dependencies. It is used for data pipelines, parallel processing, machine learning, and CI tasks. [Argo Workflows Introduction](https://argo-workflows.readthedocs.io/en/latest/).

Example task graph for a CI pipeline:

```mermaid
flowchart LR
    C[Fetch source code] --> T[Run unit tests]
    C --> S[Check code and dependencies]
    T --> B[Build image]
    S --> B
    B --> P[Push image to registry]
    P --> U[Create deployment config change]
```

Workflows orchestrates what runs first, what can run in parallel, and conditions for subsequent steps to proceed. Exact contents of each step must still be defined: tool image, command, inputs/outputs, service account, permissions, and artifact storage if needed.

Common resource names:

| Resource | Meaning |
| --- | --- |
| `Workflow` | A single workflow execution with run status |
| `WorkflowTemplate` | Reusable workflow definition |
| `CronWorkflow` | Workflow declaration scheduled periodically |

A run can be pictured as:

```text
Workflow/catalog-ci-abc123
  ├─ tests: Succeeded
  ├─ scan: Succeeded
  ├─ build: Succeeded
  └─ publish: Succeeded
```

That represents the outcome of one execution run. If hours later someone edits the Deployment image directly on the cluster, a finished workflow does not become a GitOps reconciliation loop to fix drift.

Workflows can run API calls or manipulate resources if you write steps for that and grant permissions. In a GitOps design, one pattern is having the workflow publish the image and create a Git change while Argo CD handles delivering the chosen configuration to the cluster. If a team already has a capable CI system, it can keep that system and simply add Argo CD.

## 4. Argo Rollouts: Controlling How a New Version Enters Service

Argo Rollouts is a controller and CRD suite adding progressive delivery capabilities such as canary, blue/green, metric analysis, and traffic-shifting progression control. It manages ReplicaSets from a `Rollout` with a declared Pod template and rollout strategy. It can integrate with ingress controllers or service meshes for traffic control. [Argo Rollouts Introduction](https://argo-rollouts.readthedocs.io/en/stable/).

Distinguish two tasks:

- Argo CD decides whether live resources align with selected manifests and executes sync.
- Argo Rollouts executes the workload version-transition strategy after the `Rollout` is created or updated.

A canary strategy snippet might look like:

```yaml
# Excerpt of spec.strategy from a Rollout
strategy:
  canary:
    steps:
      - setWeight: 20
      - pause:
          duration: 1m
      - setWeight: 50
      - pause: {}
      - setWeight: 100
```

These steps express intent to gradually increase weight, wait one minute, and then pause at a point requiring manual continuation per workflow. This is an excerpt, not a complete Rollout manifest.

Without traffic management integration, weights are approximated through replica counts across versions. Do not interpret `setWeight: 20` as a guarantee of exactly 20% of requests in every setup. Actual traffic splitting depends on routing configuration and replica counts. [Canary Strategy](https://argo-rollouts.readthedocs.io/en/stable/features/canary/).

### What Does Analysis Evaluate?

`AnalysisTemplate` defines what to measure, frequency, and evaluation criteria; `AnalysisRun` represents a single analysis execution. Rollouts can use outcomes to promote or abort progression per configuration. [Analysis Mechanism](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/).

Illustrative evaluation intent, not directly applicable configuration:

```text
After opening canary traffic:
  measure error rate of the new version
  wait for enough data over observation window
  compare against threshold and allowed failure count
  continue, pause, or abort based on result and policy
```

Thresholds must match real applications. Simply adding a controller does not generate accurate metrics or determine which release is safe.

Argo Rollouts can operate independently of Argo CD. In multi-cluster setups, the Rollouts controller must exist in whichever clusters run `Rollout` workloads. [Argo Rollouts Scope](https://argo-rollouts.readthedocs.io/en/stable/best-practices/).

## 5. Image Updater: Automatically Selecting and Recording Image Versions

Argo CD Image Updater monitors configured images and updates image inputs for applications managed by Argo CD. It selects versions per policy; selecting a new image and actually syncing to the cluster are distinct steps. [Image Updater Overview](https://argocd-image-updater.readthedocs.io/en/stable/).

Conceptual policy example:

```text
Target application: catalog-dev
Tracked image: registry.example.com/catalog-api
Allowed version line: patches within 1.4.x
Write-back method: Git write-back
Write target: configuration source actually read by the Application
```

Suppose the registry holds `1.4.1`, `1.4.2`, and `2.0.0`. A policy allowing only `1.4.x` can pick `1.4.2` instead of `2.0.0`. "Latest" carries meaning according to the chosen strategy and constraints—not by default the highest numeric tag or most recently pushed image.

Strategies can evaluate semantic versions, build timestamps, digests, or tag sorting. For mutable tags like `latest`, understand digest-based strategies instead of assuming immutable tags. [Update Strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/).

### Two Write-Back Directions to Distinguish

| Write-back direction | Where changes are stored | Consequences to understand |
| --- | --- | --- |
| `git` write-back | Commits to the configuration repository per settings | Changes are persisted in Git for Argo CD to read |
| `argocd` write-back | Application source parameters in the cluster | Does not become a Git commit; can be overwritten by other declarative configs |

With `argocd` write-back, deleting and recreating the Application or re-syncing it from Git can wipe out updates not stored in that source. `git` write-back fits requirements to keep image selections in configuration history; specify the exact repository, branch, and write target. [Write-Back Methods](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/).

Current documentation uses the `ImageUpdater` custom resource to target Applications and configure updates. When reading older annotation-based examples, cross-check against your deployed version and schema. [Configuring Applications for Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/).

Image Updater does not build or test images. An image discovered in a registry is also not automatically cleared for production: teams must define version selection constraints and change approval points.

## 6. Comparing Inputs, Outputs, and Lifecycles

| Criterion | Argo CD | Argo Workflows | Argo Rollouts | Image Updater |
| --- | --- | --- | --- | --- |
| Primary inputs | Manifest source, revision, target, and policy | Task definitions, parameters, artifacts | Pod template, rollout strategy, analysis signals | Selected Applications/images, registry, policy, write-back |
| Typical outputs | Synced resources and Application status | Run execution, step outcomes, artifacts | Version transition progress and Rollout status | Updated image references or parameters |
| Identifying resources | `Application`, `ApplicationSet` | `Workflow`, `WorkflowTemplate`, `CronWorkflow` | `Rollout`, `AnalysisTemplate`, `AnalysisRun` | `ImageUpdater` per current documentation |
| Operational cadence | Continuous deployment state reconciliation | Per-execution lifecycle and outcome | Workload reconciliation, rollout orchestration | Periodic image checks and configured write-backs |
| Builds images itself? | Requires separate build tool | Can orchestrate user-defined build steps | Requires separate build tool | Requires pre-published images |
| Requires Argo CD? | It is the CD layer itself | Can operate standalone | Can operate standalone | Designed to update Argo CD-managed apps |

Sharing YAML and running on Kubernetes does not mean they share one controller or identical permissions. During installation, separate each component's APIs/CRDs, service accounts, and configurations.

## 7. Collaborating Within a Delivery Pipeline

There are two common ways to generate image updates in Git:

1. CI creates the configuration change right after build and tests succeed.
2. Image Updater monitors the registry, selects qualifying images, and writes changes per policy.

Teams must define who owns each field. If both CI and Image Updater modify the same value under different policies, results may conflict or flip back and forth.

```mermaid
flowchart LR
    SRC[Source Git] --> CI[CI: Workflows or another system]
    CI --> REG[Registry with new image]
    CI -->|CI update option| GIT[Deployment config Git]
    REG --> IU[Image Updater]
    IU -->|Git write-back option| GIT
    GIT --> CD[Argo CD Application]
    CD --> RO[Rollout resource in cluster]
    RO --> RC[Argo Rollouts controller]
    RC --> POD[ReplicaSet and Pods]
    RC --> ROUTE[Traffic control when integrated]
    METRIC[Metrics and analysis system] --> RC
```

The two arrows updating Git represent design choices, not a requirement to enable both. For workloads using standard Deployments, everything after Argo CD is handled by Kubernetes's Deployment controller; Rollouts is unnecessary merely to practice GitOps.

If Image Updater writes to a branch not tracked by the Application, the change does not become that Application's target state. If the Application uses manual sync, a new image commit creates `OutOfSync` and waits for sync. Factor these into release processes.

## 8. Release Example: `catalog-api:1.4.2`

Suppose production stably runs `1.4.1`, the Application pulls config from Git, and the workload is declared as a `Rollout`.

1. Developer merges new source code.
2. Workflows or existing CI runs tests, builds, and publishes `1.4.2`.
3. CI or Image Updater creates the image selection change per agreed ownership.
4. Configuration change is approved per environment process and enters the revision tracked by Argo CD.
5. Argo CD renders manifests, sees the Rollout's Pod template changed, and syncs per policy.
6. Argo Rollouts creates a new ReplicaSet, walks through canary steps, and runs analysis if configured.
7. The team monitors Argo CD state, Rollout state, and service signals to judge release outcome.

These milestones are distinct outcomes:

```text
Workflow succeeded     → Defined steps of the run succeeded
Image update recorded  → Image selection recorded in config location
Application synced     → Compared resources match target state
Rollout completed      → Rollout progression finished per strategy
Service meets targets  → Business/operational signals meet requirements
```

One milestone does not prove all subsequent milestones. For instance, a successful pipeline does not prove the rollout completed; an `Application` being `Synced` does not mean the canary was promoted or the system is free of business bugs.

## 9. Rollback Means Different Things at Different Layers

| Situation | Action to consider | Related tools |
| --- | --- | --- |
| Build or test pipeline failed | Investigate failed step, fix or rerun per design | Workflows/CI |
| Git currently selects the wrong image | Revert or update managed configuration | Git and Argo CD |
| Canary shows bad signals | Pause/abort progression and protect stable version per policy | Rollouts |
| Image Updater keeps re-selecting faulty version | Adjust constraints or image selection rules | Image Updater and config workflow |

Rolling back Git configuration and aborting a rollout are not the same operation. Rollouts does not rewrite image choices in Git; it controls rollout state inside the cluster. Update the desired source with the recovery decision so the system reflects true release intent. [FAQ on Argo Rollouts and Argo CD Integration](https://argo-rollouts.readthedocs.io/en/stable/FAQ/).

Argo CD also has a rollback operation based on app history, with limitations when automated sync is enabled. When used in incidents, coordinate sync policy and configuration source. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Reverting an image or traffic does not automatically undo written data or database migrations. If the old version is incompatible with the new schema, resolve it through application design and data procedures.

## 10. Choosing Tools Based on Real Needs

| Need | Suitable starting point |
| --- | --- |
| Review config in Git, surface drift, and deploy to clusters | Argo CD |
| Run multiple container tasks with dependencies or parallelism | Argo Workflows |
| Gradual release with pauses and signal evaluation before expanding | Argo Rollouts |
| Automatically pick qualifying images and update Application inputs | Image Updater |
| Already have stable CI, just need GitOps CD | Add Argo CD and keep existing CI |
| Only need basic Deployment rolling updates | Use Argo CD with Deployment, evaluate Rollouts later |

Start with the missing responsibility. Installing extra tools adds controllers, permissions, configurations, and operational signals to maintain. A small system can practice full GitOps without needing a workflow engine or progressive delivery for every workload.

## 11. Identifying Which Layer to Investigate During Issues

| Symptom | Question to ask first |
| --- | --- |
| No new image in registry | Did Workflow/CI run and publish successfully? |
| Registry has image, yet config stays old | Is CI or Image Updater responsible for updating, and did the image pass filters? |
| Git changed, yet Application has no desired diff | Are repository, revision, path, and parameters accurate? |
| Manifest changed, yet not applied | What are sync policy, sync conditions, and operation results? |
| Application synced, yet canary stalls at a step | Is Rollout paused, analysis failing, or experiencing controller errors? |
| Abort keeps stable traffic, yet Git still lists bad image | Has the recovery decision been written to the managed source? |

Beyond tool statuses, inspect Kubernetes events and logs. Pods failing to pull images or pass readiness can stall a rollout even if the Git update succeeded.

## 12. Role-Assignment Exercise

For each requirement below, pick the primary responsible component:

1. Run three test suites in parallel, then build if all succeed.
2. Detect that a live Deployment has a different image from the approved manifest.
3. Select a new patch in the `1.4.x` line and save the choice to Git.
4. Gradually shift traffic to the new version, stopping if analysis fails.
5. Deliver updated Rollout manifests from Git into the cluster.
6. Decide whether a version is allowed into production after review.

Hints: Workflows handles task graphs; Argo CD detects differences and delivers manifests; Image Updater selects and records images; Rollouts controls release progression. Production approval belongs to team processes and policies enforced through appropriate control gates.

When designing a deployment flow, explicitly document **who runs jobs, who selects images, who manages declarative state, and who controls version transitions**. This division of labor ensures Argo CD is used for its intended purpose and integrates smoothly with the remaining tools when needs arise.
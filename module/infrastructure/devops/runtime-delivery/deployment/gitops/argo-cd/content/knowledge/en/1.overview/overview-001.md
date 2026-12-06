# What Is Argo CD and Its Role in GitOps Kubernetes Deployment

## Lesson Objectives

After this lesson, you will be able to explain Argo CD's position in the Kubernetes application delivery flow; distinguish between desired state, live state, sync, and health; read a simple `Application` configuration; and identify the responsibilities of Git, CI, Argo CD, and Kubernetes controllers.

This lesson belongs to the **Overview** chapter of the `DEVOPS_ARGO_CD` module. The focus is on the operational model to prepare for learning Application, ApplicationSet, Helm/Kustomize, RBAC, drift, rollback, and troubleshooting.

## 1. From Deployment Commands to Managed State

Suppose the development team operates a service called `catalog-api`. The pipeline builds a new image and then runs a deploy command to the cluster. A successful command indicates that the operation was just accepted, but it does not answer the following questions:

- Which approved change does the configuration currently running in the cluster correspond to?
- Who edited the replica count or image directly after the deployment?
- When the cluster and the approved configuration differ, does the system detect and handle it?
- How do you reproduce the same configuration in another cluster?

Argo CD is a **GitOps continuous delivery tool for Kubernetes** that operates based on declarative configuration. It monitors configuration sources, compares live resources, and provides mechanisms to bring the application to its desired state. Git stores version-controlled intent; Argo CD connects that intent to Kubernetes. [Argo CD Overview Documentation](https://argo-cd.readthedocs.io/en/stable/).

The shift in workflow is that a release becomes a configuration change that can be reviewed and traced. For example, a pull request updates the `catalog-api` image from `1.4.1` to `1.4.2`; once merged, Argo CD uses the new configuration as the reconciliation target for the corresponding environment.

## 2. GitOps and the Meaning of the Source of Desired State

OpenGitOps defines four principles: state is declared; stored with version history and immutability; agents pull declarations automatically; and live state is continuously observed and reconciled. [OpenGitOps Principles](https://opengitops.dev/).

| Principle | Applied to the `catalog-api` example |
| --- | --- |
| Declarative | Manifests describe the required Deployment, Service, image, and replica count |
| Versioned and immutable | Each commit identifies a configuration version for verification |
| Pulled automatically | Argo CD reads registered configuration sources |
| Continuously reconciled | The system continuously compares resources against the target configuration |

Within the scope of this lesson, Git is where approved deployment configurations are stored. Application source code and deployment configuration can reside in the same or separate repositories. Images are stored in a container registry; Git usually only stores references to images. Secrets require dedicated management, such as storing references to a secret management system or appropriately encrypted data; do not place plaintext credentials in the repository.

A commit only helps reproduce a configuration if the remaining inputs are also deterministic. For example, a manifest using the `latest` tag may point to different image contents tomorrow even if Git has not changed. In practice, you should choose digests or immutable tag policies while also controlling chart versions and rendering inputs.

The phrase "Git is the source of truth" is an operational convention for desired state. Kubernetes still holds the live state and controller-generated fields. Git does not need to contain Pods spawned by a Deployment or the entire `status` field of resources.

## 3. Where Does Argo CD Sit in the Delivery Chain?

```mermaid
flowchart LR
    DEV[Developer] --> SRC[Source Git]
    SRC --> CI[CI: test and build]
    CI --> REG[Container registry]
    CI --> PR[PR to update deployment config]
    PR --> CFG[Approved config Git]
    CFG -->|Read revision and render| ARGO[Argo CD]
    ARGO -->|Reconcile and sync| API[Kubernetes API]
    API --> CTRL[Kubernetes controllers]
    CTRL --> POD[Application Pods]
    REG -->|Kubelet pulls image| POD
    API -->|Live state| ARGO
```

The diagram illustrates the logical flow. Argo CD can run in the target cluster or in a management cluster connecting to multiple registered clusters. The pull model here refers to the agent fetching configuration from the source; it does not mean every component must reside inside the application cluster.

| Component | Primary responsibility in the example |
| --- | --- |
| Source Git | Stores application code and change history |
| CI | Tests, builds, scans, and publishes images; may open PRs to update configuration |
| Config Git | Stores image versions and selected configurations per environment |
| Argo CD | Renders configuration, compares, displays diffs, and orchestrates sync |
| Kubernetes | Accepts resources; controllers and kubelet handle workload execution |
| Observability system | Measures latency, error rates, business behavior, and operational signals |

With auto-sync, CI can finish the deployment portion by updating Git without directly calling the Argo CD API to trigger a deployment. Permissions to create PRs and merge into the configuration repository must still be governed. [Automated Sync Integration](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Argo CD does not build images automatically when source code changes. A successful build pipeline does not change the cluster version if the configuration tracked by the Application still references the old image.

## 4. Reconciliation Model: Desired, Live, Diff, and Sync

Consider the following desired configuration:

```yaml
# Deployment snippet in Git
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: catalog-api
          image: registry.example.com/catalog-api:1.4.2
```

Suppose the cluster currently has a Deployment with `replicas: 2` and image `1.4.1`. There are two differences to address: replica count and image version.

| Concept | Meaning |
| --- | --- |
| Desired/target state | Target state generated from the Application's configuration source |
| Live state | Resources currently existing in Kubernetes |
| Diff | Differences detected by the comparison process |
| Refresh | Updates the comparison to reflect the current state |
| Sync | Operation to bring resources to the target state |
| Reconciliation | Loop of observing, comparing, and acting according to policy |

These are foundational concepts in [Argo CD Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

The loop can be visualized as follows:

1. Identify the source revision tracked by the Application.
2. Generate desired manifests, directly from YAML or via rendering tools.
3. Read live resources from the cluster.
4. Compare and update status.
5. If requested or permitted by policy, perform sync.
6. Re-observe the result and continue reconciling.

A refresh operation only reveals the latest differences; it does not mean a deployment has occurred. Sync can be triggered by an operator or automated. Syncing can also fail due to insufficient permissions, invalid manifests, or an unreachable Kubernetes API.

An example of drift: someone runs a command to scale the Deployment directly from three to five replicas. If Git still requests three and this field is within the comparison scope, Argo CD can detect the discrepancy. Whether it automatically corrects it depends on policy. With HPA, the team must clearly define which party owns `replicas` and configure comparison appropriately so two controllers do not continuously overwrite each other.

## 5. Reading Sync Status and Health Status Correctly

Argo CD provides information about configuration alignment and resource health. These two signals answer two separate questions:

- **Sync status:** Do the compared resources match the target state?
- **Health status:** Have the resources reached readiness according to health assessments?

| Situation | Interpretation |
| --- | --- |
| `Synced` and `Healthy` | Configuration matches and health checks are passing |
| `Synced` but `Progressing` | Configuration has been applied, but the workload may still be rolling out |
| `Synced` but `Degraded` | Manifests may have been applied properly, yet resources are encountering issues |
| `OutOfSync` but `Healthy` | The current version may still be running fine while differing from the target configuration |

Specific labels and evaluation logic depend on the resource kind and health check configuration. [Status Concepts in Argo CD](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

For example, Git has updated the image to `1.4.2` without syncing yet: the old `1.4.1` application still serves requests normally while the configuration is marked out of sync. Conversely, manifests have been applied, but Pods cannot pull the image: declaring the right image does not guarantee startup will succeed.

Even `Healthy` does not prove all business logic is correct. A Deployment may be ready while the API calculates prices incorrectly. Post-deployment tests, metrics, logs, traces, and checks tied to service objectives are required.

## 6. Application: The Declarative Unit of Deployment

`Application` is an Argo CD custom resource describing a group of Kubernetes resources from a configuration source to a target environment. The primary fields to read first are project, source, revision, path, destination, and sync policy. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

The following illustrative example assumes Argo CD is installed in namespace `argocd`, the example repository is replaced with a real repository, and the target namespace `catalog-dev` already exists:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-dev
  syncPolicy: {}
```

How to read the configuration:

- `metadata.namespace` is where the Application object resides, distinct from the workload namespace.
- `source` instructs reading the `environments/dev` directory on the `main` branch of the repository.
- `destination.server` in this example points to the Kubernetes API of the cluster where Argo CD is running.
- `destination.namespace` selects the target namespace for namespaced resources when manifests do not specify their own namespace.
- `syncPolicy: {}` does not enable automated sync. Operators inspect diffs and request sync per workflow.

`default` keeps the example concise; in multi-team systems, create projects with clear source and destination restrictions. Cluster permissions, Git connectivity, and the existence of the source directory are prerequisites external to this manifest.

Tracking `main` means the target state can change when new commits land on the branch. Pinning to a commit identifies a specific revision; moving to the next release requires updating the revision or corresponding configuration inputs. `targetRevision` describes the version of the configuration source, not necessarily the application's image tag.

An Application can include Deployments, Services, ConfigMaps, and related resources. It does not necessarily correspond to a single Pod, nor does it have to represent an entire product.

## 7. Core Components to Know

| Component | Role |
| --- | --- |
| API server | Serves UI/CLI/API, handles authentication, authorization, and receives operational requests |
| Repository server | Accesses and caches sources; generates manifests from revision, path, and parameters |
| Application controller | Monitors Applications, compares against the cluster, and orchestrates sync |

This is the high-level separation of responsibilities according to [Argo CD Architecture](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

When troubleshooting, this separation helps ask the right questions. If manifests cannot be generated, check the source and rendering step. If manifests generate fine but cannot be written to the cluster, check connectivity and permissions. If writing succeeds but the workload is not ready, investigate Kubernetes resources and the application.

The UI is a window for observation and interaction. The reconciliation loop is handled by the controller; closing the browser does not stop managing the Application.

## 8. What Do ApplicationSet, Helm/Kustomize, and AppProject Add?

### ApplicationSet: Managing Multiple Applications from a Template

When dealing with many environments or clusters, manually copying dozens of Applications easily causes inconsistencies. `ApplicationSet` combines generators and templates to create and update a set of Applications. The Application controller continues managing the workloads of each Application. [ApplicationSet Introduction](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/).

For example, a template can generate `catalog-dev`, `catalog-staging`, and `catalog-prod` from an environment list. Configuration changes must be made in the appropriate managing source; editing a generated Application directly may be overwritten by the ApplicationSet controller.

### Helm and Kustomize: Generating Desired Manifests

Helm and Kustomize help organize or transform configurations. Only after the manifest generation step does Argo CD have inputs to reconcile. With Helm integration, Argo CD uses Helm to render charts while Argo CD manages the deployment lifecycle. Do not assume operations will appear like a Helm release installed via `helm install`. [Helm Integration](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

For example, `values-dev.yaml` and `values-prod.yaml` can select different resources; Kustomize can use a shared base and per-environment overlays. Teams must review rendered manifest outputs, because a concise input configuration can still generate many critical resources.

### AppProject: Restricting Deployment Scope

`AppProject` groups Applications and can restrict source repositories, target clusters/namespaces, resource types, and application operation permissions. [Projects Documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

For instance, the catalog team only needs to deploy into its own namespaces from trusted repositories. Git policies, Argo CD permissions, and Kubernetes RBAC must work together; permission to merge deployment configurations can impact which resources Argo CD is allowed to create.

## 9. Automation Must Go Hand in Hand with Clear Policies

Three common options need to be understood separately:

| Option | Meaning |
| --- | --- |
| Automated sync | Allows automatic syncing when changes meet policy conditions |
| `selfHeal` | Allows automatically correcting discrepancies caused by live state changes |
| `prune` | Allows deleting resources managed by the Application when they are no longer in the target state |

Enabling auto-sync does not enable self-heal and prune by default. In particular, deleting YAML from Git does not mean resources are automatically deleted unless an appropriate prune policy is configured. Inspect diffs and the impact of changes. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

In a learning environment, you can start with manual sync to clearly observe the relationship between commits, diffs, and live changes. When enabling automation, agree on PR review practices, handling of fields owned by other controllers, and emergency intervention procedures.

If you hotfix directly on the cluster while self-heal remains active, the hotfix configuration can quickly be reverted. The sustainable approach is to bring valid changes back into the managed configuration source and clearly define when automation should be restored.

## 10. A Release and a Rollback Seen Through GitOps

For `catalog-api`, the team can execute the following flow:

1. CI tests, builds, and publishes image `1.4.2`.
2. A PR updates the dev environment configuration to reference the new image.
3. Reviewers inspect the change; the PR is merged.
4. Argo CD reads the new revision, generates manifests, and detects differences.
5. The Application is synced manually or automatically according to policy.
6. The team verifies rollout, health, and service signals before promoting the same image to the next environment.

If `1.4.2` causes an issue, the team can create a commit reverting the configuration to an appropriate version and re-sync. This preserves the recovery decision in Git history. Reverting configuration must be evaluated alongside data compatibility; switching back to an older image does not automatically reverse database migrations or changed user data.

Argo CD provides a rollback action based on deployment history, but documentation specifies not performing rollbacks while automated sync is enabled. If this mechanism must be used during an incident, policies must be coordinated and the desired source updated so the next reconciliation does not bring the system back to the faulty version. [Rollback Limitations with Auto-Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Upgrading managed applications and upgrading Argo CD itself are two separate tasks. This lesson describes the application flow; upgrading the controller requires checking compatibility, configuration, and corresponding release guides.

## 11. When Is This Model Useful?

Argo CD is especially useful when teams need to know which environment is running which configuration revision, require review of deployment changes, detect configuration drift, or standardize delivery across multiple clusters.

In return, teams need to invest in repository structure, access control, manifest determinism, and observability. An erroneously merged Git change can be automatically deployed very quickly; automation makes review processes and scope restrictions even more valuable.

Limitations to keep in mind:

- Resources outside an Application's management and comparison scope do not automatically become controlled by Argo CD.
- Git storing configurations does not replace application data backups.
- A successful sync does not replace business testing and monitoring.
- Canary or blue/green deployments require rollout design, measurement, and potentially specialized tools.

## 12. Thought Exercise

Suppose Git declares three replicas with image `1.4.2`, the cluster currently has five replicas with image `1.4.1`, and the Application does not have auto-sync enabled.

1. Does merely refreshing the Application change the image?
2. Does the cluster still serving requests well prove the Application is Synced?
3. If sync succeeds but Pods cannot pull the image, which layer needs to be checked next?
4. If five replicas need to be kept long-term, where should that decision be recorded?
5. When does an HPA configuration require additional conditions in answering about replica count?

Hints: refresh updates the comparison; health and sync reflect two distinct aspects; image pull errors require checking Pod events, image references, and registry access permissions; desired changes must be recorded in the appropriate managed source; with HPA, field ownership and comparison policies must be clearly defined.

After this lesson, you should be able to explain the flow **approved change in Git → manifest generation → comparison with cluster → sync per policy → observe result**. This is the foundation for reading Argo CD states accurately and designing subsequent operational labs.
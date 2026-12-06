# GitOps Describes Desired State in a Version-Controlled Source

In traditional deployments, a pipeline may connect directly to a cluster and run commands to update workloads. This approach works, but the actual state of the environment can gradually diverge from the configuration the team thinks it released. A manual operation, an emergency script, or another pipeline may modify resources without updating the original configuration files. When that happens, figuring out which decision the running system reflects and restoring the desired state becomes difficult.

GitOps addresses this problem by storing the **desired state** of the system in a version-controlled source, typically Git. A controller in the target environment continuously reads that state, compares it with the running state, and applies or proposes changes so the two converge. Git becomes the system of record for reviewed, traceable configuration; the controller is responsible for synchronizing that configuration into the environment.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, GitOps is the model that connects artifacts, configuration, target environments, and rollouts. It adds a controlled way to deploy: desired changes are expressed as commits, vetted through a review process, and applied and continuously monitored by a controller.

## 1. What Is GitOps?

GitOps is an operating and deployment model in which a system's desired state is described declaratively, stored in a version-control system, and automatically synchronized to the runtime environment.

A GitOps model typically has four characteristics:

1. **Declarative:** describes the target outcome, such as replica counts, images, services, policies, and configuration, rather than merely listing imperative commands to run.
2. **Versioned:** the desired state is stored in Git or an equivalent source with history, review, and traceability.
3. **Automatically applied:** an agent/controller observes the configuration source and applies changes to the target environment.
4. **Continuously reconciled:** the controller monitors differences between the desired state and the live state, then synchronizes or alerts according to policy.

For example, a repository declares that the orders API should run three replicas with a specific image digest. The GitOps controller reads that configuration and ensures the Deployment in Kubernetes reflects this intent. If a Pod fails, Kubernetes creates a replacement Pod; if someone manually edits the Deployment to two replicas, the GitOps controller can detect the drift and restore the configuration to three replicas depending on the sync policy.

## 2. Desired State and Live State

Two core concepts:

- **Desired state:** the state the team wants the environment to achieve, described in the repository or managed configuration source.
- **Live state:** the actual state currently existing in the cluster or target platform.

Example desired state:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...full-digest
          ports:
            - containerPort: 8080
~~~

The YAML above describes the intended outcome: a Deployment named `orders-api`, in the `orders` namespace, with three replicas and an image identified by digest. It does not describe a sequence of commands to create each Pod.

The live state can differ from the desired state because:

- An operator edits a resource directly using `kubectl` or a console.
- Another controller modifies a configuration field.
- An autoscaler adjusts the replica count based on load.
- A resource is deleted or modified unexpectedly.
- The GitOps controller has not yet synchronized a new commit.
- An apply operation failed partway through.

This difference is called **configuration drift**. Drift is not always an error: some fields are designed to change dynamically, such as `replicas` managed by an HPA. You need to distinguish which fields GitOps is responsible for managing and which fields are delegated to another controller.

## 3. The Reconciliation Loop

A GitOps controller typically operates in a loop:

1. Read the revision or desired state from the repository.
2. Render manifests if the configuration uses Helm, Kustomize, or a similar tool.
3. Read the live state from the target environment's API.
4. Compare the desired state and live state.
5. Calculate the required changes.
6. Apply the changes or wait for approval depending on policy.
7. Monitor sync status and workload health.
8. Repeat when there is a new commit, a live-state change, or on the next check interval.

~~~mermaid
flowchart TD
    A["Git repository: desired state"] --> B["GitOps controller reads revision"]
    B --> C["Render and validate manifests"]
    C --> D["Read live state from cluster"]
    D --> E["Compare desired and live"]
    E --> F{"Drift or new revision?"}
    F -- "No" --> G["Mark Synced / monitor health"]
    G --> B
    F -- "Yes" --> H{"Automatic policy?"}
    H -- "Yes" --> I["Apply changes"]
    H -- "No" --> J["Wait for review / manual sync"]
    J --> I
    I --> K["Monitor rollout and health"]
    K --> B
~~~

Reconciliation is a recurring process, not a one-off script execution. If a change has not converged, the controller can continue retrying or report an error. Therefore, you must observe sync status, application health, and the reason why a controller cannot apply a manifest.

## 4. Pull-Based Deployment vs. Push-Based Deployment

In a push-based model, an external pipeline connects to the cluster and sends deployment commands. The pipeline needs credentials and access permissions to the target environment.

In a pull-based GitOps model, a controller runs inside or near the target environment, actively fetches configuration from the repository, and applies it. The CI system primarily builds, verifies artifacts, and updates the desired reference in Git. The controller in the target environment detects the commit and synchronizes.

| Aspect | Push-based | Pull-based GitOps |
| --- | --- | --- |
| Who initiates changes | External pipeline or operator | Controller in the target environment |
| Cluster access credentials | Typically held in the pipeline/runner | Primarily held in the controller's environment |
| Source of desired state | May be scattered across scripts and pipelines | Version-controlled repository |
| Drift | Requires a separate mechanism to detect | Controller can continuously reconcile |
| Audit | Depends on pipeline and platform logs | Commits/reviews combined with controller events |
| Network | Runner needs network access to the cluster | Controller needs access to the repository and target API |

Pull-based deployment can reduce the need to open cluster access from external runners, but it does not automatically make the system secure. The controller still needs appropriately scoped credentials; the repository and the pipelines updating configuration must also be protected.

Some systems support both approaches or a hybrid model. What matters is clearly defining which component is the source of truth for state and avoiding having multiple pipelines/controllers write to the same resource without ownership rules.

## 5. Roles of Git, CI, and the GitOps Controller

A GitOps workflow typically divides responsibilities as follows:

**CI pipeline**

- Receives source code changes.
- Builds and tests the application.
- Runs security scans and policy checks.
- Produces an immutable artifact.
- Records the digest, provenance, and test results.
- Updates the artifact reference in the configuration repository via a controlled pull request or commit.

**Git repository**

- Stores desired state per environment.
- Stores manifests, Helm values, Kustomize overlays, or configuration references.
- Retains change history, reviews, and approvals.
- Serves as the traceability source for releases.

**GitOps controller**

- Tracks the repository and revisions.
- Renders configuration.
- Reconciles desired state against live state.
- Synchronizes resources according to policy.
- Reports sync, health, and drift status.

**Target platform**

- Executes workloads.
- Manages scheduling, networking, storage, and health.
- Exposes state for the controller to observe.

GitOps does not replace CI. CI typically builds artifacts and validates source code; GitOps manages delivering desired state to environments. The two parts work together to carry the exact same tested artifact across environments.

## 6. GitOps Repository Structure

There are multiple ways to organize repositories. A common pattern is separating source code from deployment configuration:

~~~text
orders-api/
  src/
  tests/
  Dockerfile

platform-config/
  apps/
    orders-api/
      base/
        deployment.yaml
        service.yaml
      overlays/
        development/
          kustomization.yaml
        staging/
          kustomization.yaml
        production/
          kustomization.yaml
~~~

The application repository contains source code and build logic. The configuration repository contains the desired state of environments. After producing an artifact, CI can open a pull request updating the digest in the staging overlay. Once staging is verified, the same digest is promoted to production through a reviewed change.

### Single Repository or Multiple Repositories?

A **configuration monorepo** can make it easy to view the state of many applications and environments in one place, convenient for coordinated changes. However, directory- or project-level permissions must be controlled so one team does not accidentally modify another team's resources.

**Multiple repositories** help isolate permissions, owners, and lifecycles per application or environment. However, they can increase repository sprawl, complicate promotion workflows, and make cross-service change tracking harder.

No single structure fits every organization. Choose based on ownership boundaries, number of environments, security requirements, and review workflows.

### Environment Separation

You can use separate directories, branches, or repositories for each environment. Whichever approach you choose, ensure:

- Production only receives changes through an approved workflow.
- The applied commit/revision is clearly identified.
- Mutable aliases are not used as the sole identifier for artifacts.
- Write permissions to production configuration are restricted.
- Differences between staging and production can be compared.

Using a separate branch per environment can make merging and change tracking difficult. Overlay directories or separate repositories often provide clearer representation, though the choice should fit the team's workflow.

## 7. Helm and Kustomize in GitOps

A GitOps repository can hold plain Kubernetes manifests or use manifest generation tools.

**Kustomize** lets you use a shared base and overlays to customize per environment. For example, the base defines the application while staging/production overlays change replicas, hostnames, or resource limits.

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: deployment-patch.yaml
~~~

**Helm** uses charts and values to render resources based on configuration. One chart can be reused with separate values for development, staging, and production.

~~~yaml
replicaCount: 3
image:
  repository: registry.example.com/orders-api
  digest: sha256:4d3f...full-digest
service:
  port: 8080
~~~

When using Helm or Kustomize, inspect the rendered manifests rather than checking only the input files. An incorrect values entry or misapplied patch can produce resources different from what you expect.

## 8. Promoting Artifacts Across Environments

GitOps does not mean building a different image for each environment. A reliable workflow typically builds one artifact, validates that artifact, and promotes the same digest across environments.

Example:

1. CI builds the orders API from commit A.
2. The image is stored in the registry with digest D.
3. CI runs tests, scans, and records provenance for D.
4. A pull request updates the development overlay to D.
5. The GitOps controller syncs development; the team runs verification tests.
6. A subsequent pull request promotes D to staging.
7. Once staging passes, a production configuration change referencing the same D is reviewed and approved.
8. The production controller syncs the approved revision.

This establishes a link between source revision, artifact digest, configuration revision, and environment. If you rebuild a separate image for production, the team loses evidence that production is running the exact artifact that was tested.

## 9. Sync Policy: Automatic or Requiring Approval?

GitOps controllers typically offer automatic or manual sync policies.

**Automatic sync** allows the controller to apply changes automatically when the desired state in Git changes. This works well when pre-merge quality gates, reviews, and policies are sufficiently trustworthy.

**Manual sync** requires an operator or an authorized process to confirm when synchronization happens. It is useful for environments with change windows or requiring separate production approval.

Some controllers also support options such as:

- **Prune:** deletes live resources that are no longer declared in the desired state.
- **Self-heal:** restores resources modified outside Git back to the managed state.
- **Retry:** retries sync operations upon transient errors.
- **Health assessment:** evaluates resource health after applying changes.

Prune requires special caution. Deleting a manifest from Git can delete a real resource if pruning is enabled. For resources containing data or having independent lifecycles, protection rules and review are required before allowing automatic deletion.

Self-heal also needs to distinguish unintended drift from fields managed by another controller. If an HPA is responsible for adjusting replicas, GitOps should not repeatedly overwrite the replica count to a fixed value unless intentionally designed that way.

## 10. Drift Detection and Managing Changes Outside Git

Drift occurs when the live state differs from the desired state. Causes may include:

- An operator making direct edits with `kubectl`.
- Another tool updating the resource.
- A controller automatically adjusting a field within GitOps's management scope.
- A resource being manually deleted or modified.
- A sync operation applying incompletely.

When drift is detected, you should:

1. Identify which field differs.
2. Identify the actor or controller that made the change if audit logs are available.
3. Determine whether the change is legitimate or out-of-process.
4. If legitimate, update the desired state in Git through review.
5. If illegitimate, let the controller self-heal or perform a controlled sync.
6. Verify the application after the state converges.

Do not treat every difference as an error to overwrite immediately. Some fields may come from Kubernetes defaulting, status fields, or updates from other controllers. Configure ignore/diff rules intentionally and document the owner of those fields.

## 11. GitOps Security

Git becomes the source describing production state, so write access to the configuration repository can be equivalent to permission to change the environment.

Necessary safeguards include:

- Protect the production branch with pull requests and reviews.
- Require status checks and policy gates before merging.
- Restrict who can approve or bypass branch protections.
- Use `CODEOWNERS` or an equivalent ownership mechanism for critical configuration areas.
- Separate repository read permissions from edit and merge permissions.
- Verify commits, artifact digests, and build sources where appropriate.
- Scope the GitOps controller's permissions to the namespaces/resources it needs to manage.
- Protect the tokens or deploy keys the controller uses to read the repository.
- Audit changes and alert on unusual modifications.

If an attacker can merge a malicious manifest into the production branch, the controller may apply it automatically. Therefore, securing the repository, reviewer identities, and config-updating pipelines is just as critical as securing the cluster.

### Secrets in Git

Do not commit plaintext secrets into a repository, even a private one. Secrets can be copied into clones, caches, logs, or commit history and are very hard to revoke completely.

Common management approaches:

- External secret manager, with the controller syncing only references.
- External Secrets Operator or an equivalent mechanism.
- Sealed/encrypted secrets with decryption keys managed separately.
- Workload identity so applications fetch secrets at runtime.

Git can contain secret names, paths, or version references. Sensitive values must be encrypted and managed through a system with dedicated access controls, rotation, and auditing.

## 12. Rollback in GitOps

Because desired state is version-controlled, a common recovery method is reverting the commit that introduced the faulty configuration into the repository. The controller detects the new revision and synchronizes the previous desired state.

Illustrative workflow:

1. Detect that a new release is causing errors via metrics or smoke tests.
2. Stop expanding traffic or continuing the rollout.
3. Create a revert commit for the configuration or artifact digest change.
4. Review/approve according to the defined emergency process.
5. Merge the revert into the environment branch.
6. The GitOps controller syncs the restored revision.
7. Verify workloads, routing, and business functionality after rollback.

Rolling back via Git preserves change history. However, it does not automatically reverse all side effects. If the new version ran a destructive database migration, wrote data in a new schema, or published incompatible messages, reverting the manifest cannot automatically restore the data. Backward-compatible migrations, backup/restore, or a separate roll-forward plan are required.

Do not rewrite production Git history with a force push to erase change traces. A revert commit creates a clearer history and is easier to audit.

## 13. GitOps and Other Controllers

A Kubernetes cluster has multiple controllers operating concurrently:

- The Deployment controller creates and updates ReplicaSets/Pods.
- The HPA adjusts replicas based on metrics.
- `cert-manager` manages certificates.
- The External Secrets controller synchronizes secrets.
- The GitOps controller manages desired state from Git.

Multiple controllers may observe or update the same resource. Without clearly defined field ownership, they can overwrite each other or create reconciliation loops.

For example, Git declares `replicas: 3`, while the HPA scales to 6. If GitOps self-heal continuously resets `replicas` to 3, the two controllers will conflict. Either let the HPA own the `replicas` field or configure GitOps to ignore that field using its supported mechanism.

Similarly, a Secret created by the External Secrets controller should not be pruned or modified by GitOps if GitOps is not the owner of that Secret object. Clearly define resource ownership and dependency ordering.

## 14. GitOps Does Not Replace Every Part of CI/CD

GitOps focuses on desired state and reconciliation in the target environment. It does not automatically solve:

- Building and unit testing source code.
- Vulnerability scanning and SBOM generation.
- Artifact quality checks.
- Source code change approval.
- End-to-end business logic testing.
- Managing incompatible database migrations.
- Observing SLIs/SLOs and handling incidents.

Those activities still require CI pipelines, release management systems, policy engines, and appropriate operational processes.

One way to divide responsibilities:

| Component | Primary Responsibility |
| --- | --- |
| CI | Build, test, scan, and publish artifacts |
| Git/config repository | Store desired state and change history |
| Review/policy | Verify and approve configuration changes |
| GitOps controller | Reconcile desired state into the environment |
| Kubernetes/platform | Run workloads and expose live state |
| Observability | Evaluate health and user behavior |
| Release process | Decide on rollouts, traffic expansion, or recovery |

## 15. Example: Deploying Orders API with GitOps

A team wants to release a new version of the orders API to staging and then production.

1. A developer merges source code after CI runs unit tests, integration tests, and security scans.
2. CI builds an immutable image with digest D and stores provenance.
3. CI opens a pull request updating digest D in the `platform-config` repository under the staging overlay.
4. A reviewer checks the changes, target, resource limits, and config references, then merges.
5. The staging GitOps controller detects the new commit, renders manifests, and syncs.
6. The team verifies Pod readiness, runs smoke tests against the staging domain, and checks metrics.
7. After passing, a pull request promotes the same digest D to the production overlay.
8. A production approver reviews release evidence and approves.
9. The production GitOps controller syncs the merged commit and deploys according to the rollout strategy.
10. The system monitors error rate, latency, and release ID. If errors occur, the team reverts the commit or performs a roll-forward per the runbook.

Here, CI does not need cluster admin credentials to update the Deployment directly. CI builds the artifact and modifies the configuration repository; the controller inside the cluster reads the desired state and performs the sync. Write permissions to the production repository remain strictly controlled because they can lead to environment changes.

## 16. Common Pitfalls

**Treating GitOps as just storing YAML in Git:** without controller reconciliation, reviews, and a sync workflow, that is merely managing manifests in Git.

**Allowing multiple tools to own the same field:** an HPA and GitOps can overwrite each other's `replicas`. Define field/resource ownership clearly.

**Committing plaintext secrets to a private repository:** Git history and clones can retain secrets long-term. Use a secret manager or an appropriate encryption mechanism.

**Enabling prune without evaluating resource lifecycles:** deleting a file can delete live resources. Protect stateful/data resources and review deletion changes.

**Granting the controller unnecessary `cluster-admin` permissions:** if the repository or controller is compromised, the blast radius is huge. Use least privilege.

**Using mutable image tags:** the controller may pull different content from the tested artifact. Pin digests or immutable identifiers.

**Editing live state without updating Git:** self-heal can revert manual changes. If a change is valid, record the desired state in the repository.

**Assuming a revert commit rolls back databases:** Git only restores declarative desired state. Side effects and data require dedicated plans.

**Not inspecting rendered manifests:** Helm values or Kustomize overlays can generate unexpected resources. Inspect the output before merging.

**Not monitoring sync and health status:** a merged commit does not mean the controller applied it successfully or that the application is serving properly.

## 17. Checklist for Designing a GitOps Model

- [ ] Desired state is declared and stored in a version-controlled repository.
- [ ] The repository has appropriate owners, branch protection, and review workflows.
- [ ] Artifacts are identified by immutable digests or versions.
- [ ] The same artifact is promoted across environments.
- [ ] The GitOps controller has least-privilege permissions on the resources it manages.
- [ ] Repository access paths and controller credentials are protected.
- [ ] Secrets are not stored in plaintext in Git.
- [ ] Sync policies, manual approvals, and automatic sync are defined per environment.
- [ ] Prune and self-heal are enabled with intentional scope.
- [ ] Field ownership with HPAs and other controllers is defined.
- [ ] Drift is detected, classified, and handled through a clear process.
- [ ] Rendered manifests are inspected before merging.
- [ ] Sync status, health, rollout, and release ID are observed.
- [ ] Rollback by revert is tested, with separate plans for database/data side effects.
- [ ] A runbook exists for controller failures, unreachable repositories, or stuck reconciliations.

## Conclusion

GitOps describes desired state in a version-controlled source and uses a controller to continuously bring the actual environment into alignment with that state. Git provides history, review, and traceability; the controller performs reconciliation, detects drift, and reports sync status. When combined with CI producing immutable artifacts, protected repository permissions, separately managed secrets, and clear ownership between controllers, GitOps makes deployments more repeatable, auditable, and recoverable in a controlled manner.

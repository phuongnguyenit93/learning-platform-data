# Separation of Responsibilities Between CI, Configuration Repository, and Argo CD

In a GitOps Kubernetes application delivery workflow, CI produces what can be deployed, the configuration repository records what is permitted to run in each environment, and Argo CD reconciles and brings the cluster to the declared state. This boundary enables a team to clearly answer three questions: has the build passed requirements, which version should the environment run, and is the cluster actually executing that decision?

This lesson belongs to the **Overview** section of the Argo CD module. The focus is on designing the handoff flow between components before diving into Application, ApplicationSet, Helm/Kustomize, access control, and troubleshooting.

After this lesson, you will be able to:

- Assign the right tasks to CI, the configuration repository, and Argo CD in a release.
- Distinguish source code, artifacts, desired state, and live state.
- Design a traceable workflow for image updates, approvals, promotion, and rollback.
- Recognize situations where two tools modify the same resource or a pipeline reports success while the application is not functioning.

## 1. Three Sequential Responsibilities

Consider an order management service named `orders`. Developers modify code, and CI tests and publishes container images. An image existing in the registry only proves there is an artifact available to use; it is not yet a decision to put that artifact into production.

A deployment decision is expressed via a configuration change, such as updating the dev environment's image in Git. Once the change lands in the revision tracked by the Application, Argo CD fetches the configuration, generates manifests, compares against Kubernetes, and performs sync if policy permits.

~~~mermaid
flowchart LR
    Dev["Developer"] --> Src["Source Git"]
    Src --> CI["CI: test and build"]
    CI --> Reg["Container registry"]
    CI --> PR["Propose configuration update"]
    PR --> Review["Review and approval"]
    Review --> Config["Environment config Git"]
    Argo["Argo CD"] -->|"read revision and render"| Config
    Argo -->|"read status and apply manifests"| Kube["Kubernetes API"]
    Kube --> Work["Controllers and workloads"]
    Work -->|"pull image when running Pods"| Reg
~~~

The arrow from Argo CD to Git represents **reading the configuration source**. In this flow, Argo CD does not build images and does not automatically select a new image simply because a new tag appeared in the registry. Either a deployment input change or a specifically designed image update mechanism is required.

In the official CI integration guide, Argo CD describes a flow of building/pushing an image, updating manifests in Git, and then syncing the Application; calling sync from CI is optional when automated sync is enabled. [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/)

### Responsibility Boundary Table

| Component | Primary responsibility | Handoff output | Completion signal |
|---|---|---|---|
| Source code CI | Inspects code, runs tests, builds, publishes artifacts and test evidence | Clearly identified image linked to commit and test results | Artifact published, quality gates passed |
| Config repository and review process | Declares accepted versions and parameters per environment | Configuration commit approved per policy | Change landed in revision tracked by environment |
| Argo CD | Reads config source, renders, compares, syncs, and reports status | Applied resources along with sync/health status | Expected revision reconciled; outcome observed |
| Kubernetes | Accepts resources, schedules, creates Pods, and runs controllers | Running workloads or events explaining failures | Resources reach appropriate readiness conditions |
| Service owning team | Accepts operational outcome and service quality | Business check results, metrics, and release decision | Service meets real-world criteria |

A Git repository does not approve changes by itself. The phrase "the config repository is responsible" here encompasses branch rules, automated checks, and authorized human reviewers.

## 2. CI Builds Artifacts; Configuration Selects Artifacts

### 2.1. What Should CI Know?

CI needs to know how to turn source code into a distributable artifact:

1. Check out the exact source commit.
2. Install dependencies using the project's version-locking mechanism.
3. Run checks specified by the team.
4. Build the container image.
5. Push the image to the registry and retrieve the pushed image's identifier.
6. Publish results, such as source commit, image digest, and pipeline URL.
7. If authorized, open a pull request updating the configuration repository.

Creating a configuration pull request is a logical handoff step for CI. It does not mean CI should hold production kubeconfig or run `kubectl apply` directly.

A single pipeline can contain both a build job and a release-proposal job. What needs to be separated are the responsibilities, permissions, and trigger conditions of those jobs. For example, the build job has permission to push to the registry, whereas the pull request job may only modify image references within a defined configuration scope.

### 2.2. What Should the Configuration Repository Describe?

For each application and environment, Git needs to contain sufficient inputs to determine desired manifests, for example:

- Selected image reference.
- Deployment, Service, and related resource configurations.
- Helm chart and values, or Kustomize base and overlays.
- Namespace, environment parameters, requests/limits, and team-managed settings.
- Application or ApplicationSet definitions when they are also managed in Git.
- References to an appropriate secret provisioning mechanism instead of plaintext passwords.

Not every cluster state needs to be recorded in Git. New Pods created by a Deployment, readiness statuses, or metric values are operational outputs. If an HPA manages replica count, the team must clearly define how to prevent Git and the HPA from competing for control over the same data field.

### 2.3. Three Identifiers to Distinguish

| Identifier | Question answered | Illustrative example |
|---|---|---|
| Source commit | Which code produced the artifact? | `a1b2c3d` |
| Image digest | What is the exact image content? | A `sha256:…` value retrieved from the registry |
| Config repo commit | Who changed the deployment decision and what changed? | `f4e5d6a` updating dev overlay |

Shortened values in the table are for explanation only; when storing release evidence, preserve full identifiers.

Image tags make reading and communication easier, but registries may allow changing the image behind a tag. Digests identify content and are suited when exact artifact reproducibility is needed. Therefore, promotion flows should preserve the tested digest; if tags are used, rules must ensure tags are not overwritten. [Kubernetes: Images](https://kubernetes.io/docs/concepts/containers/images/)

Do not equate "latest source commit" with "desired production version." Production may intentionally run an older artifact while a newer build is being tested in staging.

## 3. Organizing Source and Configuration Repositories

A simple layout for the `orders` example:

~~~text
orders-source/
├── src/
├── tests/
├── Dockerfile
└── ci/

runtime-config/
├── apps/
│   └── orders/
│       ├── base/
│       │   ├── deployment.yaml
│       │   └── kustomization.yaml
│       └── overlays/
│           ├── dev/
│           │   └── kustomization.yaml
│           └── prod/
│               └── kustomization.yaml
└── argocd/
    └── applications/
        ├── orders-dev.yaml
        └── orders-prod.yaml
~~~

In this design:

- Changes to `src/` trigger code checks and image builds.
- Changes to overlays trigger configuration checks.
- Updating replica counts or resources does not require rebuilding code.
- Approval permissions for production configuration can differ from permissions to merge source code.

Argo CD documentation recommends separating the configuration repository from the source repository to keep change history clear, manage access control, and avoid CI loops where pipelines commit back into the same repo that triggers builds. This is an organizational recommendation, not a strict requirement for Argo CD to function. [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/)

A small team can still use a single repository with separate source and config directories. In that case, path filters, permission rules, and job trigger conditions must be clear enough—for example, a bot commit updating only `deploy/` must not cause a build job to re-run and endlessly generate config commits.

### Environment Decisions Must Be Intentional

In the example, both dev and production can track the `main` branch while using different overlays. Merging a change to the dev overlay does not automatically mean the production overlay changes along with it.

However, a change in `base/` referenced by both overlays can affect both environments. Review rules must consider environments impacted by shared components rather than relying solely on the name of the modified file.

If each environment tracks a separate branch or pinned commit, the promotion flow will differ. The operations team must choose a revision-tracking model before building configuration update pipelines.

## 4. Handoff Example Using Kustomize and Application

The domains, images, and repository names below are illustrative data. Replace them with real resources to try them out. The example assumes namespace `orders-dev` already exists, Argo CD can access the repository, and AppProject `orders` is configured to permit the corresponding source and deployment destination.

### 4.1. Base Declares Workload Shape

File `apps/orders/base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/team/orders:bootstrap
          ports:
            - containerPort: 8080
~~~

File `apps/orders/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
~~~

This is a minimal workload to illustrate responsibility boundaries. Real applications need probes, configurations, resource limits, and a Service as needed. The `bootstrap` tag must be replaced by the environment overlay with the selected artifact.

### 4.2. Overlay Selects Version for Dev

File `apps/orders/overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: orders-dev
resources:
  - ../../base
images:
  - name: registry.example.com/team/orders
    newTag: git-a1b2c3d
~~~

The example uses a tag for readability and assumes the registry prohibits overwriting that tag. When locking by content, specify `digest` using the actual value returned by the registry and remove `newTag` in this image entry.

Configuration CI can run:

~~~sh
kustomize build apps/orders/overlays/dev
~~~

This command validates rendering and allows inspecting the final image. It does not send manifests to the cluster. Successful rendering also does not prove the cluster has sufficient quota, API permissions, or ability to pull the image.

Argo CD supports rendering a Kustomize directory containing `kustomization.yaml`. Thus, CI validates the same kind of input Argo CD will read; the team still needs to control tool versions to minimize rendering discrepancies. [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/)

### 4.3. Application Describes What Source Argo CD Tracks

File `argocd/applications/orders-dev.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/platform/runtime-config.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
~~~

There are three kinds of decisions here:

- `source` selects repository, revision, and configuration path.
- `destination` selects target cluster and namespace.
- `syncPolicy` defines how Argo CD executes reconciliation.

With this configuration, a change merged into the relevant source section can be synced automatically. `selfHeal: true` allows Argo CD to automatically fix drift in managed resources. `prune: false` prevents auto-sync from deleting resources just because they were removed from the source; deletions must be handled via a separate process. Enabling auto-sync does not mean enabling all automated behaviors. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

The platform team needs to bootstrap the Application into Argo CD using the chosen mechanism. Placing an Application file in Git does not automatically make that object appear in the cluster. If an Application is generated by an ApplicationSet, permanent changes should be made in the ApplicationSet's template or source data.

### 4.4. How Does the Full Release Proceed?

1. Developer merges source code `a1b2c3d`.
2. CI tests code, builds, and pushes image `git-a1b2c3d`.
3. Bot opens a pull request modifying only the dev overlay's image reference.
4. Config CI renders manifests, running schema and policy checks as required.
5. Authorized reviewers or delegated automation rules approve the change.
6. Pull request is merged, creating configuration commit `f4e5d6a`.
7. Argo CD detects the source changed, renders the overlay, and reconciles with the cluster.
8. Kubernetes performs a rollout per the Deployment.
9. Service team observes status and checks functionality.

CI completing step 2 cannot stand in for step 9. Each stage requires its own outcome and evidence.

## 5. Do Responsibilities Change When Using Helm or ApplicationSet?

### Helm

With Helm, the configuration repository stores or references the chart, chart version, and environment values. CI still produces artifacts; pull requests still select the image or chart version to use; Argo CD still reconciles the output.

Argo CD uses Helm to render charts via `helm template` and manages resource lifecycles through Argo CD's mechanisms. Consequently, if a workload is already managed by an Application, running `helm upgrade` directly on the same resource set creates two conflicting state-change paths. [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)

Upgrading a chart version and upgrading a container image are two different changes. Do not simply write "deploy new version" while omitting which chart, which values, and which image produced the final manifests.

### ApplicationSet

ApplicationSet helps generate multiple Applications from templates and inputs, such as environment lists or Git directories. It scales managing the number of Applications; it does not replace CI's image build jobs.

In a model using ApplicationSet, define who can modify generators, templates, and input data. A small change in a template can affect many Applications, so review scope must match impact scope.

These two tools do not alter the handoff contract: **tested artifact → approved configuration → reconciled to cluster**.

## 6. Approval Gates, Promotion, and Deployment Outcomes

### 6.1. Where Do Approvals Sit?

Gates can be placed before merging production configuration, before syncing, or a combination of both as needed. What needs to be clear is what condition turns a proposal into a state permitted to be applied.

Example:

| Environment | Configuration update | Sync | Promotion condition |
|---|---|---|---|
| Dev | Bot opens pull request; may auto-merge after checks | Auto-sync | Workload ready and smoke tests pass |
| Staging | Pull request selects artifact that passed dev | Auto-sync or per team workflow | Integration tests and release criteria met |
| Production | Authorized reviewers approve | Auto-sync after merge or controlled sync | Monitor rollout, service metrics, and business outcomes |

This is an illustrative design. GitOps does not force every environment to use the same approval policy.

When production uses auto-sync, permission to merge into the configuration tracked by production carries actual deployment authority. Branch review and protection are therefore part of the operational permission boundary.

### 6.2. Promotion Transfers a Decision, Not Necessarily a Rebuild

Suppose an image with digest D has been tested in staging. The production pull request should reference that exact digest D, accompanied by necessary environment configuration differences.

Rebuilding the same commit for production can produce a different artifact due to changes in dependencies, base images, or build environments. If a rebuild is unavoidable, the new artifact must be treated as a new output with appropriate test evidence.

Promoting by copying all dev values over to production can also accidentally overwrite endpoints, replicas, or resource limits. Bots should update only the assigned fields so diffs clearly highlight the change.

### 6.3. Distinguishing Three Levels of Success

- **Build succeeded:** code passed checks and an artifact was created.
- **Sync/health met expectations:** manifests reconciled and resources reached a status Argo CD considers appropriate.
- **Service met criteria:** critical functions and actual serving metrics meet requirements.

`Synced` speaks to alignment between desired state and compared state. Health is a separate evaluation based on resources. A Deployment can receive the right image while Pods still fail to start; business verification requires observations beyond manifest comparison. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

If CI needs to wait for deployment results, a job can be added to read Argo CD status or receive events. That job must verify the expected target revision, as the tracked branch may have moved forward while the job was waiting.

## 7. Designing Permissions Along the Handoff Path

| Actor | Typically required permissions in illustrative design | Boundaries to state clearly |
|---|---|---|
| Build job | Read source code, push images to assigned registry repository | No cluster write access by default |
| Config update bot | Create branches/pull requests in config repo | Modify only delegated scope; respect branch protection |
| Config validation CI | Read config and run render/validate tools | Needs no deploy rights to run static checks |
| Production reviewer | Approve configuration per responsibility | No shared accounts or approving out-of-scope changes |
| Argo CD | Read required sources, interact with Kubernetes within allowed scope | Restrict repositories, clusters, namespaces, and resource kinds |
| On-call operator | Observe, diagnose; incident mitigation permissions per policy | Any emergency change must be recorded and reconciled with Git |

AppProject can restrict source repositories, deployment targets, and resource kinds Applications may use. Coordinate these limits with Argo CD RBAC and Kubernetes RBAC; read access to Git does not imply write access to every namespace. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Three distinct connections are easily confused:

1. **CI to registry:** to publish artifacts.
2. **Argo CD to repository:** to fetch configuration, charts, or dependencies needed for rendering.
3. **Kubernetes nodes to registry:** to pull workload images when creating Pods.

Argo CD being able to read Git does not mean Pods can pull from a private image registry. Similarly, CI pushing an image successfully does not mean nodes hold credentials to pull that image.

Do not commit passwords or privileged kubeconfigs into the configuration repository. GitOps requires managing secret referencing and provisioning along with appropriate access controls and rotation mechanisms.

## 8. Common Design Pitfalls

### Two Parties Deploying to the Same Resource

CI runs `kubectl set image` after a build, while Argo CD continues tracking a different image in Git. The result is that the cluster diverges from the desired source; when self-heal runs, Argo CD may revert the image back to Git's value.

The solution is choosing an intentional change path: CI proposes Git changes, and Argo CD executes them. During an incident requiring direct intervention, operators must manage reconciliation controls and bring the final decision back to the managed source.

### New Version in Registry While Git Is Unchanged

CI pushed `orders:v2`, yet the overlay still states `orders:v1`. Argo CD continuing to keep v1 is the correct behavior for that configuration.

To select images automatically, you need a bot or tool like Argo CD Image Updater with an explicitly configured policy. Such a tool is an add-on component; do not assume core Argo CD automatically scans registries and selects release versions.

### Two Pipelines Completing Out of Order

The pipeline for newer commit B finishes before the pipeline for older commit A. If both bots write "my image" into the same overlay, A may overwrite the decision to use B even though A is older code.

Risk can be reduced via per-environment update queues, release recency checks before merging, or overwrite protection based on current revision. Git only stores history; it does not inherently understand which artifact is the business-desired version.

### Validating Only the Modified File

A pull request editing a shared Kustomize base or Helm values file can alter manifests across multiple environments. Config CI should account for dependent overlays or applications rather than rendering just one convenient directory.

### Calling Sync and Considering It Done

Sync can successfully apply a Deployment pointing to a nonexistent image. The error then surfaces during image pull or Pod startup. Rollouts and service checks must be monitored after syncing.

## 9. Troubleshooting by Area of Responsibility

| Symptom | First place to check | Investigation direction |
|---|---|---|
| Tests or build fail | Source code CI | Test logs, dependencies, build configuration |
| Image pushed but no config pull request | Pipeline/bot handoff step | Git permissions, PR creation conditions, file update errors |
| Pull request merged but Application still sees old version | Application source | Repository, branch/commit, path, connectivity, and refresh |
| Argo CD cannot generate manifests | Config and rendering environment | Path, syntax, chart/dependencies, tool version |
| Application OutOfSync without syncing | Policy and operational conditions | Auto-sync, sync windows, permissions, previous operation errors |
| Apply rejected | Kubernetes API and permission scope | RBAC, admission policy, CRD, quota, or invalid resources |
| Pod ImagePullBackOff | Kubernetes and registry | Image/digest existence, pull permissions, network, image architecture |
| Manifests match but service fails | Workload and application | Events, logs, readiness, dependencies, and business metrics |
| Manual edit disappears | Reconciling controller | Argo CD self-heal, ApplicationSet, or another controller |

The table is a starting point for investigation, not a claim that each symptom has only one cause. Before fixing, collect the config commit, actual image, and Application status to avoid acting on the wrong version.

The inspection commands below assume the CLI is configured with appropriate permissions:

~~~sh
argocd app get orders-dev --refresh
argocd app diff orders-dev

kubectl -n argocd get application orders-dev \
  -o jsonpath='{.status.sync.revision}'

kubectl -n orders-dev get deployment orders \
  -o jsonpath='{.spec.template.spec.containers[0].image}'
~~~

The Application's revision and the Deployment's image answer two different questions. With multi-source Applications, inspect each corresponding revision instead of assuming a single commit.

## 10. Rollback and Emergency Changes

### Git-Flow Rollback

A recovery approach aligned with this model:

1. Identify the previously working artifact and configuration.
2. Create a Git change returning the image reference and required config to the chosen state.
3. Follow the organization's established emergency approval workflow.
4. Let Argo CD reconcile the new change.
5. Verify workload and service criteria have recovered.

Reverting a configuration commit creates a new commit, preserving an audit trail of who made the recovery decision. Inspect the diff before reverting, as one commit might contain changes beyond the image version.

Returning manifests to an older version does not automatically restore modified data. Database migrations, message formats, or external dependencies might prevent the old image from running; rollback plans must consider that compatibility.

### Direct Intervention During an Incident

Direct modification with kubectl may be necessary in situations authorized by operational procedures. The team must know which controller owns the resource, decide whether reconciliation needs temporary adjustment, and record the timestamp and purpose of intervention.

If Git still specifies the old state while self-heal is active, manual edits may be reverted. If the Application is managed by an ApplicationSet, editing the Application itself may also be overwritten by the generating source. Afterward, bring the long-term decision back to the proper managed source and restore agreed operational policies.

## 11. Hands-On: Observing Responsibility Boundaries

Practice in a dedicated dev environment with a real published image and resources you are permitted to modify. This example assumes the Deployment has no HPA or other controller managing replicas.

### Part A: Tracing an Update

1. Prepare the base, overlay, and Application as in the examples, replacing all illustrative addresses.
2. Use the environment's bootstrap mechanism to create the Application.
3. Run CI to produce a new image; record the source commit and image identifier.
4. Observe that having a new image in the registry is not enough to alter the overlay.
5. Create a pull request updating the dev overlay's image; inspect the rendered output before merging.
6. Merge and observe the config revision, diff, and Application sync process.
7. Compare the image declared in Git, the image in the Deployment, and the actual image of running Pods.
8. Verify service functionality in a manner appropriate for the application.

The evidence to record is the chain **source commit → artifact → config commit → deployed revision → operational outcome**.

### Part B: Observing Controlled Drift

Once the Application is synced, intentionally introduce drift in the practice namespace:

~~~sh
kubectl -n orders-dev scale deployment orders --replicas=5
~~~

Git in the example still declares two replicas. With `selfHeal: true` and reconciliation operating normally, Argo CD will restore the field it manages back to the desired state. Observation timing depends on reconciliation schedules and controller activity.

Afterward, to maintain the new replica count, modify the configuration in Git and follow the review process again. Both actions yield the same final value but differ in ownership: manual editing creates temporary divergence; editing Git alters the lasting decision.

### Part C: Proposing Promotion and Recovery

Create a pull request for the production overlay using the exact artifact that passed tests in dev or staging. Do not execute a production deployment solely to complete the exercise; evaluate the diff and rendered output in an equivalent practice environment.

Next, create a pull request reverting to the previous artifact reference. Clearly note the reason, scope of configuration changes, and verification conditions after syncing. Through this, the team practices routing both release and recovery decisions through the same traceable path.
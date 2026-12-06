# The Relationship Between IaC, Containers, Kubernetes, and GitOps

A modern application typically runs across multiple infrastructure layers: networking, servers or compute clusters, operating systems, container runtimes, Kubernetes, and supporting services. When deploying an application, teams also have to build images, store images, describe how the application runs, and keep configurations consistent across environments. Infrastructure as Code (IaC), containers, Kubernetes, and GitOps solve different parts of this problem and work together within a deployment workflow.

**IaC describes and provisions the infrastructure platform; containers package the application and required dependencies; Kubernetes orchestrates containers across a cluster; GitOps uses Git as the desired-state source and a controller to continuously reconcile the system to that state.** By delineating each layer's responsibilities clearly, teams can recreate environments, deploy applications consistently, and trace changes from source code to running infrastructure.

## Four concepts and their roles

### Infrastructure as Code

IaC is the practice of describing infrastructure with code and managing resource lifecycles through automation tools. IaC code can define networks, subnets, firewalls, virtual machines, Kubernetes clusters, node pools, registries, access permissions, load balancers, storage, and platform services.

With tools like Terraform or OpenTofu, teams declare the desired state. The tool reads the configuration, compares it against state and real infrastructure, generates a change plan, and executes it once approved. IaC standardizes how platforms are created and modified, manages dependencies across resources, and detects part of configuration drift.

IaC typically owns relatively long-lived resources such as networks, compute clusters, platform identities, and storage services. Exact scope varies by architecture. IaC can also manage certain Kubernetes objects via providers, though teams must explicitly define which tool owns each object to prevent multiple controllers from overwriting one configuration.

### Container

A container is a way to package and run an application process in an environment isolated using operating system features. A container image typically holds application code, runtime, libraries, and files needed to execute. Images are built from instructions such as a `Dockerfile`, then stored in a container registry and run on machines with a compatible container runtime.

Containers reduce differences across development, testing, and production environments because the application is distributed with a single packaged dependency set. An image can be built once and deployed across multiple environments. Environment-specific configuration, durable data, secrets, and access permissions are usually supplied at runtime rather than embedded in the image.

A container image is a software artifact, not the entire infrastructure running the application. Having an image does not create networks, clusters, registries, permissions, or scaling capacity. Those belong to the platform and infrastructure management tools.

### Kubernetes

Kubernetes is a container orchestration platform. Operators declare objects such as Deployment, Service, Ingress, ConfigMap, Secret, PersistentVolumeClaim, and related policies. The control plane and nodes handle scheduling, launching, monitoring, and replacing workloads to move toward the desired state.

For example, a Deployment declares replica count, the image to run, container ports, CPU/memory resources, and probes. Kubernetes monitors actual Pods and creates or replaces Pods when counts or status do not match declarations. A Service provides a stable access point to a group of Pods; an Ingress or Gateway API can route external traffic depending on installed components.

Kubernetes orchestrates workloads inside the cluster, yet the cluster still requires underlying infrastructure: compute, networking, storage, DNS, certificates, identities, and permissions. With managed Kubernetes services, the provider handles part of the control plane; the organization still configures the cluster, nodes, permissions, networking, workloads, and policies under the corresponding responsibility model.

### GitOps

GitOps is an operational approach in which the system's desired state is stored in Git, while a controller running inside or attached to the environment pulls configurations from the code repository and continuously reconciles them with actual state. When differences are detected, the controller can apply the configuration in Git to return the system to the declared state, subject to configured policies and scope.

In Kubernetes, GitOps tools such as Argo CD or Flux watch one or more Git repositories, read manifests, Helm charts, or Kustomize overlays, and sync objects to the cluster. Configuration changes pass through commits and reviews, providing history and traceability. The controller usually operates on a pull model: the controller inside the cluster actively pulls configuration from Git and applies it, rather than requiring CI systems to hold cluster admin credentials for every deployment.

GitOps does not replace Git, Kubernetes, or IaC. It is a model for managing and syncing desired state, commonly used to operate Kubernetes configurations and workloads. IaC can provision the cluster and install the GitOps controller; afterward, GitOps manages the applications and Kubernetes objects assigned to its scope.

## Distinguishing scopes of responsibility

| Component | Core question | Typically managed objects | Typical output |
|---|---|---|---|
| IaC | Which resources does the platform need? | Networks, machines, clusters, node pools, registries, IAM, storage, platform services | Provisioned infrastructure and platform configuration |
| Container | How should the application and dependencies be packaged? | Dockerfile, build context, image, tag, digest | Distributable image runnable on compatible runtimes |
| Kubernetes | How should workloads run and connect? | Deployment, Pod, Service, Ingress, config, volumes, policies | Workloads orchestrated on the cluster |
| GitOps | Which declarative config is the source of truth and how is it synced? | Config repository, manifests, charts, overlays, and sync policies | Cluster continuously reconciled against committed config |

These layers are interconnected but not synonymous. IaC does not package application source code into container images. Containers do not provide clusters. Kubernetes does not decide which config code gets approved in Git. GitOps does not replace tools that provision networks, servers, or cloud accounts.

Boundaries can be flexible. For instance, Terraform has providers to create some Kubernetes objects or install Helm charts; a GitOps tool can also manage Helm charts. What must be controlled is that **an object or attribute must have a clear configuration owner**. If Terraform and Argo CD both manage the same Deployment, the two tools may repeatedly overwrite each other's changes. Pick one tool as the source of truth for each scope.

## Coordination workflow from source code to running application

A deployment workflow typically starts from application source code, passes through image building, and then updates deployment configuration in Git. IaC ensures the required platform exists; GitOps brings workload configurations onto Kubernetes and maintains that state.

```mermaid
flowchart TD
    A[Application source code and Dockerfile] --> B[CI: test, scan, and build image]
    B --> C[Container registry: image by digest]
    C --> D[Pull request updating deployment config]
    D --> E[Git repository with manifests or Helm charts]
    F[IaC repository] --> G[CI: validate and plan infrastructure]
    G --> H[Approve and apply]
    H --> I[Cluster, network, nodes, and permissions]
    I --> J[GitOps controller]
    E --> J
    J --> K[Kubernetes API]
    K --> L[Running Pods and Services]
    L --> M[Monitoring, health checks, and feedback]
```

This flow can be organized into two linked tracks:

1. **Platform track:** IaC code is validated, planned, reviewed, and applied to provision or update networks, clusters, node pools, registries, identities, storage, and required services. Once the cluster is ready, a bootstrap step installs or configures the GitOps controller and grants it the minimum required permissions.
2. **Application track:** CI tests code, scans for vulnerabilities, builds the image, and pushes it to a registry. Once the image is identified by digest, a manifest or chart change referencing that digest is opened in the configuration repository. When reviewed and merged, the GitOps controller detects the new commit, syncs Kubernetes objects, and tracks rollout status.

After deployment, monitoring systems check Pod status, services, resources, logs, and metrics. Errors may lead to fixing application code, changing workload configuration, or modifying the platform. Each type of change must flow through its corresponding source of truth and owning workflow.

## Building and managing container images

Images should be built in a pipeline from controlled source code. Minimal example:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
CMD ["node", "server.js"]
```

This is an illustrative example only. Production applications should choose supported runtime versions, lock dependency versions, validate build inputs, exclude unnecessary files, run as a non-privileged user, and scan images before release. Multi-stage builds can separate build tools from the runtime application image.

Pipelines typically perform these steps:

1. Check out source code from an explicit commit.
2. Run unit tests, quality checks, and dependency scans.
3. Build the image using a Dockerfile or OCI-compatible tool.
4. Scan the image, check configuration, and generate SBOM or provenance if required by the workflow.
5. Push the image to a registry with a traceable tag, such as commit hash or release version.
6. Retrieve the image digest and use that digest in deployment configuration.

Tags are convenient for humans, yet can be repointed to a different image if the registry allows overwriting. Digests identify exact image contents, making deployment configuration more reproducible. Prefer references like `registry.example.com/team/service@sha256:...` for strictly controlled environments.

Do not place passwords, tokens, private keys, or environment data into images. Images are frequently shared via registries and may remain cached on many nodes. Secrets must be provided at runtime through a secret manager or appropriate security integration.

## How Kubernetes deploys containers

Kubernetes receives declared objects via the Kubernetes API. The scheduler selects a node for each Pod; kubelet on the node instructs the container runtime to pull the image and start containers; controllers watch objects to create or update required resources.

Simplified Deployment example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.example.com/team/web@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
```

In this example, the Deployment requests three replicas and references an image by digest. Kubernetes attempts to maintain three Pods matching the selector. `resources.requests` helps the scheduler allocate required resources; `limits` caps usage via runtime enforcement. The readiness probe indicates when a container is ready to receive traffic. A Service can select Pods carrying label `app: web` to provide a stable access address.

Kubernetes can only schedule workloads within the resource capacity and policies provided by the cluster. If nodes run out of CPU or memory, Pods cannot be scheduled. If an image cannot be pulled due to registry, credential, or network issues, Pods cannot start. If a PersistentVolume is not provisioned, workloads requiring volumes may fail to run. Therefore, IaC, registries, networking, storage, and Kubernetes must be designed as dependent layers.

## How GitOps keeps Kubernetes configuration consistent

In a GitOps model, a repository holds the desired configuration of workloads. A controller watches the repository and syncs that configuration with the cluster. Configurations can be written as raw YAML, organized with Kustomize, or packaged with Helm charts.

Example repository structure:

```text
platform-infra/
  modules/
  environments/
    dev/
    staging/
    production/

platform-config/
  apps/
    web/
      base/
      overlays/
        dev/
        staging/
        production/
  clusters/
    production/
      applications/

web-service/
  src/
  Dockerfile
  tests/
```

`platform-infra` can contain IaC code for networks, clusters, and foundational services. `platform-config` contains Kubernetes configurations managed by the GitOps controller. `web-service` holds application source code and image build rules. This is an illustrative layout; organizations can use a monorepo or multiple repositories depending on ownership, review flows, and release processes.

An Argo CD Application object can declare the Git source and destination cluster/namespace. Conceptual example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: web-production
  namespace: argocd
spec:
  source:
    repoURL: https://git.example.com/platform/platform-config.git
    targetRevision: main
    path: apps/web/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: production
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

This is a simplified example illustrating the concept. In real environments, configure repository access permissions, specify appropriate versions or commits, control destination scope, and carefully evaluate prune behavior. With `prune` enabled, resources removed from source configuration may be deleted from the cluster within the managed application scope. `selfHeal` allows the controller to correct direct cluster edits to converge back to Git. Both options should be applied according to each environment's policies and risk level.

GitOps brings several benefits:

- **Change history:** commits and pull requests record who proposed, who reviewed, and how configuration changed.
- **Continuous sync:** the controller detects changes in Git and applies them by policy, reducing manual `kubectl` operations.
- **Drift detection:** cluster state can be compared against source configuration; the controller reports out-of-sync status or self-syncs depending on settings.
- **Separation of deployment privileges:** image build pipelines do not necessarily need direct cluster admin permissions; the in-cluster controller pulls config and executes using its own identity.
- **Configuration reproducibility:** Kubernetes objects can be restored from the repository when a cluster or environment is recreated, provided external dependencies are also restored.

GitOps does not guarantee the application works properly merely because manifests are synced. The controller may report sync success while Pods crash, the service cannot reach its database, or the application returns errors. Combine sync status with health checks, rollout status, logs, metrics, and post-deployment tests.

## How IaC and GitOps coordinate to manage a cluster

A common design splits the lifecycle into two parts:

- IaC manages the platform: networks, clusters, node pools, IAM, registries, storage classes, or foundational services depending on scope.
- GitOps manages workloads and Kubernetes configurations: namespaces, Deployments, Services, Ingress, policies, Helm releases, and applications.

IaC can bootstrap the GitOps controller after the cluster is created. Bootstrapping can use a Kubernetes/Helm provider, a controlled script, or a platform installation process. After this step, the GitOps controller manages assigned application objects. Maintain a clear boundary so IaC does not repeatedly rewrite objects owned by GitOps.

Lifecycle diagram:

```mermaid
flowchart TD
    A[IaC code] --> B[Plan, review, and apply]
    B --> C[Network, IAM, registry, cluster, and nodes]
    C --> D[Bootstrap GitOps controller]
    E[Git repository for Kubernetes config] --> D
    D --> F[Sync manifests or Helm charts]
    F --> G[Deployments, Services, policies, and workloads]
    H[Container registry] --> G
    G --> I[Verify rollout and operate]
```

Several scenarios require tight coordination:

1. **Creating a new cluster:** IaC provisions the cluster and permissions; then the GitOps controller is installed and connected to the configuration repository. Workloads should deploy only once cluster, networking, DNS, storage, and required permissions are ready.
2. **Upgrading the cluster:** changing control plane or node pool versions usually belongs to the IaC/platform workflow. Workload configs managed by GitOps must be compatible with the new Kubernetes version. Check deprecated APIs, CRDs, controllers, and admission policies before upgrading.
3. **Changing application config:** update manifests or charts via pull request. GitOps syncs changes without editing cluster IaC code if the platform has not changed.
4. **Changing underlying infrastructure:** modifying subnets, node pools, storage, or permissions can impact workloads. Review the IaC plan alongside application state and coordinate deployment timing.
5. **Deleting an environment:** define deletion order for workloads, durable data, the GitOps controller, and infrastructure. Deleting a cluster before handling data resources can cause loss of management or access to them.

## State, desired state, and drift at each layer

The terms "state" and "desired state" appear across multiple layers with different meanings:

| Layer | Desired source | Observed actual state | How drift is handled |
|---|---|---|---|
| IaC | Infrastructure configuration code | Tool state and attributes read from providers/APIs | Generate plan, investigate drift, update code, or converge infrastructure |
| Kubernetes | Manifests, charts, or declared objects | Objects in Kubernetes API and Pod/controller status | Kubernetes controllers reconcile workloads; declarative changes should go through the chosen config source |
| GitOps | Configured commit/branch/tag or revision in Git | Object state observed in cluster by the GitOps controller | Report out-of-sync, resync, or self-heal according to policy |
| Container image | Dockerfile, dependency lock, and build workflow | Image artifact in registry and image running on nodes | Rebuild, scan, release new image, and update digest in config |

Terraform state is not the state of the Kubernetes API. Nor does Git hold runtime state such as how many Pods are Ready, which node was scheduled, or live traffic. Git stores definitions and change history; controllers and observability systems provide information on actual runtime state.

Drift can occur at multiple layers. For example, an operator edits a Deployment with `kubectl`; GitOps can detect and restore the config from Git. If an operator edits a node pool directly in the cloud console, the IaC tool can detect the difference on the next plan. If an image tag's contents are overwritten in the registry, YAML config may look unchanged even though a different actual image is pulled; referencing digests reduces this risk.

Do not enable unchecked automatic convergence. A manual action might be a temporary incident mitigation or an approved emergency change. Investigate the origin, assess the impact, and update the appropriate source of truth before letting a controller overwrite it.

## Testing and security across the workflow

Because layers depend on one another, testing must span application code, images, Kubernetes configuration, and infrastructure:

- **Application code:** unit tests, integration tests, dependency checks, and code quality checks.
- **Container images:** Dockerfile linting, vulnerability scanning, image provenance verification, SBOMs, and registry policies.
- **IaC code:** formatting, validation, linting, policy checks, planning, and reviewing create/delete/replace actions.
- **Kubernetes manifests:** schema validation, policies, resource requests/limits, probes, RBAC permissions, network policies, and storage configs.
- **GitOps:** checking source paths, revisions, destination clusters/namespaces, controller permissions, prune behavior, and self-heal settings.
- **Post-deployment:** checking rollout, health endpoints, service connectivity, logs, metrics, and user behavior.

Secrets management must be designed specifically for each layer:

1. Do not embed secrets in Dockerfiles, build arguments, image layers, public manifests, or plaintext Git commits.
2. Use a secret manager and workload identity to supply credentials when needed.
3. If secret references must live in Git, store only names or reference paths; controllers or an external secrets operator fetch values from the vault under granted permissions.
4. Restrict permissions of IaC providers, GitOps controllers, service accounts, and build pipelines strictly to their scope of responsibility.
5. Encrypt sensitive data and protect IaC state, registry credentials, logs, and backups.
6. Scan and update base images, dependencies, charts, providers, and controller versions on a schedule.

GitOps improves traceability, yet also makes the configuration repository a critical asset. Anyone with permission to merge changes can affect running workloads. Therefore, protect branches, require reviews, enforce policy checks, separate permissions by environment, and retain approval history.

## Example release flow for an application version

Suppose a team needs to release version `1.4.0` of a web service:

1. A developer merges application code into the release branch. CI runs tests and dependency checks.
2. CI builds the container image, scans it, and pushes it to the registry. The pipeline records the released image digest.
3. A pull request updates the staging environment manifest to reference the new digest. Review confirms the image, resources, probes, configuration, and policies are appropriate.
4. After merging, the GitOps controller detects the new revision and syncs the Deployment to the staging cluster.
5. Kubernetes creates a new ReplicaSet and Pods, pulls the image from the registry, waits for readiness probes, and manages the rollout according to the Deployment strategy.
6. The pipeline or release system checks rollout status, health endpoints, logs, metrics, and smoke tests.
7. Once staging passes criteria, a separate pull request updates production configuration. After approval, GitOps syncs the new version to the production cluster.
8. If the deployment fails, the team can open a configuration change reverting to the previous digest and review it per workflow. Rolling back to an old image does not automatically undo database schema changes or transformed data; those changes require separate compatibility and recovery plans.

In this flow, IaC already provisioned the cluster, nodes, networking, permissions, and registry beforehand. Releasing an application version primarily changes the image and workload configuration in the GitOps repository. If node pool capacity or networking needs to change, that is a platform change evaluated in the IaC workflow.

## Common design mistakes

- **Confusing containers with virtual machines:** containers share the host OS kernel and have a different isolation model from VMs. Do not assume containers provide the same security boundary as separate VMs.
- **Assuming the image contains all runtime configuration:** endpoints, secrets, volumes, and resource limits typically depend on the environment. Supply them via runtime configuration.
- **Using mutable tags in production:** the same tag can point to different contents over time. Use digests or immutable tag policies to identify artifacts.
- **Letting IaC and GitOps manage the same Deployment:** the two systems can overwrite each other. Split ownership by layer and object.
- **Installing the GitOps controller before the platform is ready:** missing DNS, networking, permissions, or registry access can prevent the controller from syncing workloads. Define dependencies and bootstrap order.
- **Treating Synced status as a healthy application:** syncing configuration does not prove the application serves requests successfully. Health checks and runtime monitoring are required.
- **Granting broad cluster-admin permissions to every pipeline:** this widens the blast radius if a workflow or credential is compromised. Prefer least privilege and dedicated identities.
- **Enabling prune and self-heal without understanding consequences:** the controller may delete objects removed from config or revert manual actions. Review scope and policies before enabling.
- **Storing secrets directly in Git:** repositories and commit histories can be cloned widely. Use a secret manager and controlled encryption mechanisms.
- **Failing to coordinate cluster upgrades with workloads:** newer Kubernetes versions may remove APIs or alter controller behavior. Test compatibility before upgrading.

## When should each component be used?

IaC fits when you need to create, change, and reproduce infrastructure with a clear lifecycle. Containers fit when you need to package and distribute applications with dependencies consistently. Kubernetes fits when you need to orchestrate many containers, manage rollouts, scale, and self-heal workloads on a cluster. GitOps fits when teams want to manage deployment configuration via Git, review changes, and continuously sync cluster state.

Not every application needs Kubernetes or GitOps. A small application can run on virtual machines or a managed container platform without operating your own cluster. A team can also start with IaC and simple deployment pipelines, then adopt Kubernetes or GitOps as the number of services, environments, and control requirements grow.

When combining components, explicitly define: which resources IaC manages; which pipeline builds images; which registry stores artifacts; which workloads Kubernetes manages; which repositories and scopes the GitOps controller watches; who has permission to change each source of truth; and how post-deployment status is verified. These answers form the operational contract between platform and application teams.

## Conclusion

IaC, containers, Kubernetes, and GitOps complement each other in building and operating applications. IaC prepares the platform, containers package the application, Kubernetes orchestrates workloads, and GitOps syncs declarative configuration from Git. Each layer has its own state, tools, access permissions, and lifecycle; therefore, clear sources of truth and owners must be established to prevent conflicts.

When coordinated properly, teams can trace changes from an application commit to the image, manifest, cluster, and underlying infrastructure. Verification steps, reviews, secrets management, permission controls, and post-deployment monitoring keep environments reproducible, changes consistent, and operations safer.

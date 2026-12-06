# Relationships Between Orchestration, Containerization, Deployment, and Infrastructure Management

In a modern system, putting an application onto a server is only part of operations work. Teams need to package applications so they run consistently, prepare environments with sufficient resources, release new versions safely, and keep multiple components working together. The four concepts—**containerization**, **deployment**, **infrastructure management**, and **orchestration**—address different tasks that are tightly linked in that process.

You can picture this relationship as follows: containerization produces a deployable software unit; infrastructure management provides the environment to run that unit; deployment delivers the desired version and configuration into the environment; orchestration coordinates workloads while they run and continuously brings actual state toward desired state. Kubernetes is a widely used orchestration platform, often used to orchestrate containerized workloads on a cluster.

In the **DevOps Orchestration Fundamentals** module, learners study how a cluster orchestrates workloads through desired state, scheduling, discovery, storage, rollouts, self-healing, autoscaling, and access control, while practicing troubleshooting. This overview situates those capabilities in relation to application packaging, version release, and managing the underlying platform.

## Learning Objectives

After this lesson, learners can:

- Distinguish the purpose and scope of containerization, deployment, infrastructure management, and orchestration.
- Describe how the four activities connect into a flow from source code to cluster operations.
- Explain the role of images, containers, clusters, workloads, Deployments, and Services in a Kubernetes example.
- Identify the layer most likely responsible for an incident based on initial application symptoms.

## 1. Four Concepts Solving Four Problem Domains

### Containerization: Packaging Applications to Run Consistently

**Containerization** is the practice of packaging an application together with the components required to run it—such as libraries, runtime, and default configuration files—into a **container image**. An image is used to instantiate containers in an execution environment that supports containers.

Images are typically built from source code and a specification such as a `Dockerfile`, then stored in an image registry. Because an image is a versioned artifact, the same image can be promoted through testing, staging, and production environments. This reduces "it works on my machine" issues caused by different dependency installations across environments.

Containers provide isolation boundaries for processes, filesystems, and resources at the operating system level. Unlike full virtual machines, containers usually share the host's kernel or the underlying VM environment's kernel. Consequently, containers start relatively quickly and pack more compactly, while still depending on the runtime environment's kernel, resources, and configuration.

Containerization answers the question: **What does the application need to run, and how do we package it into a reusable artifact?**

Containerization on its own does not decide which node a container runs on, how many replicas exist, what address exposes it, or how it gets restarted upon failure. Those concerns belong to workload operations and orchestration.

### Deployment: Delivering an Application Version into an Environment

**Deployment** is the process of releasing an application version along with its corresponding configuration to a target environment. This process can include fetching artifacts from a registry, updating manifests, supplying configuration, applying changes, verifying post-release health, and rolling back to a previous version if needed.

In a CI/CD workflow, a pipeline might perform steps such as:

1. Compile source code and run tests.
2. Build and version a container image.
3. Push the image to a registry.
4. Update image references or deployment configuration.
5. Submit changes to the target environment and verify the outcome.

Deployment answers the question: **Which version must be released, with what configuration, to which environment, and how do we confirm the release succeeded?**

In Kubernetes, `Deployment` is also the name of an API resource type. This resource describes the desired state of a group of Pods, such as image, replica count, and update strategy. Distinguish the broad meaning of deployment in release workflows from the specific `Deployment` resource in Kubernetes. A release pipeline can create or update this resource; Kubernetes controllers then maintain the state the resource describes.

### Infrastructure Management: Preparing and Maintaining the Execution Platform

**Infrastructure management** covers designing, provisioning, configuring, maintaining, and monitoring the foundational resources applications require. Depending on the system, infrastructure can include:

- Physical servers, virtual machines, or cluster nodes.
- Networks, subnets, routing, DNS, firewalls, and load balancers.
- Block, file, or object storage and backup policies.
- Identity, access permissions, certificates, and platform security controls.
- Kubernetes clusters, control planes, and supporting components.

Infrastructure can be managed manually, via cloud services, or with **Infrastructure as Code (IaC)**. IaC describes resources in code so environments can be reviewed, version-controlled, and recreated consistently. Infrastructure management continues after provisioning: teams must monitor capacity, patch systems, manage costs, handle node failures, protect data, and sustain availability.

Infrastructure management answers the question: **What platform provides the CPU, memory, networking, storage, and services required so workloads can run safely and reliably?**

A Kubernetes cluster requires suitable infrastructure, yet not every orchestration operation automatically creates infrastructure. For instance, the scheduler can assign a Pod to an existing node; adding new nodes usually requires a cluster management mechanism or separate cloud service. Some controllers and integrations can request cloud resources, depending on installed components and configuration.

### Orchestration: Coordinating Multiple Workloads Throughout Their Runtime Lifecycle

**Orchestration** is coordinating and automating the lifecycle of multiple workloads and their interdependencies. For containerized workloads, an orchestration platform typically handles:

- Placing workloads on nodes with sufficient resources that satisfy scheduling constraints.
- Maintaining replica counts according to desired state.
- Restarting or replacing workloads when processes or nodes fail.
- Providing service discovery and connectivity between workloads.
- Coordinating version updates, rollouts, and rollbacks according to configuration.
- Scaling workloads up or down based on counts or load signals.
- Enforcing policies on resources, access permissions, and operational configuration.

Orchestration answers the question: **How are multiple workloads scheduled, connected, updated, scaled, and kept operating in the desired state?**

In Kubernetes, operators declare the desired state through the API. Controllers continuously observe the actual state and take actions to close the gap between the two states. This mechanism is called the **reconciliation loop**. For instance, if a Deployment requests three Pods yet only two exist, the controller attempts to create a replacement Pod to reach the desired count, provided the cluster has conditions allowing it. If all three Pods exist yet one is not ready, the controller does not necessarily create a fourth Pod; you must inspect why that Pod is not Ready.

Orchestration does not replace image building or application design. Nor does it automatically guarantee business correctness. The platform can keep the required number of Pods running while the application still returns wrong results or depends on a failing external service.

## 2. Scope and Boundaries Between the Concepts

The four activities often appear in the same system, yet each manages a different kind of object and produces a different outcome.

| Activity | Primary objects | Question to answer | Typical outcome |
|---|---|---|---|
| Containerization | Source code, dependencies, images | How is the application packaged? | Versioned container image |
| Infrastructure management | Machines, networks, storage, clusters, platform permissions | What platform does the application run on? | Ready environment and resources |
| Deployment | Artifacts, release config, target environment | Which version is released and how? | Application version delivered into the environment |
| Orchestration | Pods, workloads, services, and cluster state | How are workloads maintained and coordinated? | Workloads scheduled, connected, and maintained per declarations |

These boundaries help identify the right place to act. If an image contains wrong dependencies, fix the build process or image. If the cluster lacks nodes or storage, address the infrastructure layer or cluster capacity. If a pipeline released the wrong image, review deployment. If Pods are not scheduled or replica counts are not maintained, examine orchestration and cluster conditions.

## 3. How the Four Activities Connect into a Flow

A typical flow begins at source code and ends at a system observed in production. Steps can span multiple tools and responsible teams.

```mermaid
flowchart TD
    A[Source code and dependencies] --> B[Containerization: build image]
    B --> C[Image registry]
    D[Infrastructure management: compute, network, storage, cluster] --> E[Runtime environment ready]
    C --> F[Deployment: select image and configuration]
    E --> F
    F --> G[Orchestration: apply desired state]
    G --> H[Workloads scheduled and connected]
    H --> I[Observability and operational feedback]
    I --> J[Adjust image, configuration, resources, or policies]
    J --> F
    J --> D
```

### Step 1: Package and Store the Image

The development team prepares source code, dependencies, and build instructions. The CI system builds the image, runs appropriate checks, and pushes the image to a registry. An image version should be clearly identified, such as `web:1.4.2`, so pipelines and operators know exactly which artifact is being released.

### Step 2: Prepare the Environment

The platform team provisions or updates servers, networks, storage, access permissions, and clusters. With Kubernetes, the environment needs a control plane, nodes capable of running workloads, and networking/storage components matching application requirements. The cluster must have enough resources and registry access to pull images.

### Step 3: Declare and Release a Version

The pipeline updates manifests or release parameters to point to the built image. It then applies configuration to the target environment. Changes can include replica counts, resource limits, environment variables, network configuration, and health checks.

### Step 4: Orchestration Brings Workloads to Desired State

Kubernetes receives the declared resources. The scheduler selects nodes for Pods based on resources and constraints. Kubelet on nodes coordinates with the container runtime to start containers. Controllers watch progress and create or replace Pods whenever actual state diverges from declared state.

Workloads needing to communicate can connect through a Service. Clients call a stable service address instead of knowing changing IP addresses of individual Pods. Depending on architecture, external cluster traffic may pass through Ingress, Gateway, or another load-balancing mechanism.

### Step 5: Observe and Adjust

Operations teams monitor Pod status, cluster events, logs, metrics, and traces. If the application lacks resources, is misconfigured, or has a bug in the new version, observability data helps pinpoint needed changes. Adjustments may lie in the image, manifests, orchestration policies, or underlying infrastructure.

Thus, this flow does not run only once. It forms a continuous loop: release, orchestrate, observe, learn from outcomes, and update the system.

## 4. Example: Releasing a Web Service to Kubernetes

Suppose a development team has a web service requiring three replicas to serve traffic. The service is packaged as image `registry.example.com/demo/web:1.4.2`. The Kubernetes cluster is provisioned and can pull images from the registry.

The manifest below illustrates two resources: `Deployment` describes the Pods to maintain; `Service` provides a stable address for other in-cluster components to reach them.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app: web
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
          image: registry.example.com/demo/web:1.4.2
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
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

In this example, each concept handles a distinct part:

- **Containerization:** image `web:1.4.2` contains the application and necessary dependencies. The image is stored in a registry so the cluster can pull it.
- **Infrastructure management:** the cluster supplies nodes, networking, CPU/memory capacity, and registry access permissions. If no suitable node exists, Pods may remain unscheduled despite a valid manifest.
- **Deployment:** the pipeline or operator applies the manifest to the cluster. Changing the image tag in the manifest is part of releasing a new version.
- **Orchestration:** Kubernetes works to maintain three Pods as declared. Readiness probes indicate when Pods are ready to receive traffic; liveness probes help detect containers needing restarts. Service selects Pods labeled `app: web` and provides a stable access point.

This example can be applied and monitored with the following commands:

```bash
kubectl apply -f web.yaml
kubectl rollout status deployment/web
kubectl get deployment,pods,service
```

If releasing a new version encounters problems during rollout, operators can inspect history and consider reverting to a prior revision:

```bash
kubectl rollout history deployment/web
kubectl rollout undo deployment/web
```

Rollback only restores the Deployment's previous revision configuration. It does not automatically reverse database changes or external side effects made by the new version. Data changes require separate compatibility and recovery planning.

## 5. How Orchestration Control Loops Differ from a Deployment Action

This distinction is critical when operating Kubernetes.

Deployment in a CI/CD pipeline is usually a **point-in-time action**: the pipeline pushes a new version and configuration to an environment. Once complete, the pipeline can exit.

Orchestration is a **continuous process**. After receiving configuration, controllers keep monitoring state. If a Pod is deleted, the controller can create another Pod. If replica count changes from three to five, the controller adjusts the count. If a node loses connectivity, control components can handle affected workloads according to policies and cluster state.

For example, when a manifest requests three replicas:

1. The operator declares `replicas: 3`.
2. The controller creates or adjusts a ReplicaSet to manage the corresponding Pod count.
3. The scheduler assigns unassigned Pods to suitable nodes.
4. The container runtime starts containers on the nodes.
5. The controller continues watching workload counts and status.
6. If a Pod disappears, the system attempts to create a replacement Pod to return to three replicas.

This is the **desired state** and **actual state** model. Operators declare the outcome to achieve; the control system continuously works to achieve and maintain that outcome. Recovery may be constrained by resources, configuration, permissions, image errors, or infrastructure failures. Thus, a valid declaration is necessary, though it does not guarantee every requirement can be satisfied immediately.

## 6. Real-World Scenarios and Identifying Which Layer to Inspect

When an application fails, outward symptoms may look similar even when root causes reside in different layers. The table below suggests initial inspection directions.

| Symptom | Layer to inspect first | Example causes |
|---|---|---|
| Cannot pull or start image | Containerization, registry, access permissions | Wrong image name/tag, unreachable registry, missing credentials |
| Pod stuck in `Pending` | Orchestration and cluster infrastructure | Insufficient CPU/memory, unmatched node constraints, missing required volume |
| Container repeatedly restarting | Application, image, and workload configuration | Application exiting with error, wrong environment variables, unsuitable liveness probe |
| Pod running but receiving no traffic | Orchestration and network configuration | Readiness failing, Service selector mismatching Pod labels, wrong routing |
| New version not released as expected | Deployment and release configuration | Pipeline pointing to wrong image, manifest not applied, rollout blocked |
| Multiple workloads disrupted simultaneously | Infrastructure and cluster health | Node or network outage, control plane unavailable, shared storage failure |

This is an initial triage guide, not a rigid rule. An incident can cascade across layers. For example, a node running out of memory is an infrastructure capacity issue; the scheduler cannot place Pods onto that node; ready replica counts drop; ultimately users see slow responses or downtime.

A systematic investigation moves from the symptom to the nearest layer and traces dependencies:

1. Identify which component is failing: image, container, Pod, Service, node, or cluster.
2. Check status and events to see where the latest operation failed.
3. Compare actual state with desired configuration.
4. Check dependencies of that layer, such as registry, node resources, volumes, DNS, or access permissions.
5. Apply changes at the right layer and verify again via status, logs, or client-side checks.

## 7. Common Misconceptions

**Assuming having containers means having orchestration.** A container can run directly on a single server. When multiple replicas, multi-node distribution, safe updates, and self-healing are needed, the system requires additional orchestration mechanisms.

**Assuming Kubernetes builds images.** Kubernetes orchestrates workloads based on referenced images. Compiling applications, packaging images, and pushing images to a registry are typically handled by build tools and CI pipelines.

**Assuming creating a Kubernetes Deployment creates infrastructure.** The `Deployment` resource describes a workload. It does not automatically provision servers, networks, clusters, or storage capacity required to run the workload.

**Assuming deployment is just one `kubectl apply` command.** That command submits configuration to the API server, yet software release also involves artifact management, configuration, verification, failure handling, and rollback strategies.

**Assuming orchestration guarantees the application is always correct and available.** Orchestration can maintain declared Pod counts, but does not replace business testing, data redundancy design, application observability, or external dependency management.

**Assuming autoscaling always adds servers automatically.** Horizontal Pod Autoscaler adjusts Pod counts based on metrics. Adding nodes to a cluster is a separate capability, usually requiring a cluster autoscaler or infrastructure provider mechanism. If the cluster lacks resources and cannot expand nodes, new Pods can still sit in Pending state.

## 8. Coordination Principles When Designing Systems

For the four activities to work well together, teams should align on several principles:

- **Traceable artifacts:** images need clear versioning linked to commits, builds, and test results. Avoid relying on mutable tags like `latest` in controlled release processes.
- **Reproducible environments:** describe infrastructure and cluster configuration as code where appropriate; manage changes via review and versioning.
- **Explicit workload declarations:** define replicas, resource requests/limits, probes, network configuration, and data handling suited to application characteristics.
- **Controlled releases:** roll out incrementally, monitor rollout progress, and maintain fallback plans when a new version fails requirements.
- **Cross-layer observability:** combine cluster status, events, logs, metrics, and traces to distinguish application bugs from platform issues.
- **Clear ownership:** agree on who manages images, pipelines, clusters, permissions, and data, while establishing coordination interfaces when incidents cross team boundaries.

No single tool solves all four problem domains completely. A Kubernetes platform can serve as the orchestration core, yet the system still needs image build pipelines, release mechanisms, underlying infrastructure, configuration management, and solid operational practices.

## Conclusion

Containerization standardizes application packaging; infrastructure management prepares and sustains the runtime environment; deployment delivers artifacts and configuration into that environment; and orchestration coordinates workloads and maintains desired state throughout operations. Understanding each part's role and boundaries allows teams to design consistent release flows, pinpoint failing layers accurately, and operate clusters more effectively.

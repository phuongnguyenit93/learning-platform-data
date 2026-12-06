# Distinguishing Docker from Orchestration Platforms and Container Services

An application packaged as a **container image** can run on a laptop via Docker, on a server cluster via Kubernetes, or on a cloud service such as Cloud Run. Even though all three use images, these solutions are responsible for **different parts of the application lifecycle**. Understanding those boundaries helps you select the right tool, design deployment workflows, and determine who handles failures when a container breaks.

Within the Docker module, you should master Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, and Compose before expanding into multi-host orchestration and managed container services.

## 1. Four Commonly Confused Layers

| Layer | Question answered | Examples | Primary responsibility |
| --- | --- | --- | --- |
| **Image packaging and storage** | What deployment package is built, and where is it stored? | Dockerfile, BuildKit, Docker Hub, OCI registries | Build images, assign tags/digests, store and distribute images |
| **Running containers on one host** | How are processes in a container created and managed? | Docker Engine, containerd, `runc`, CRI-O | Create containers, configure isolation, resources, networking, and host storage |
| **Multi-host orchestration** | Which node runs each container, how many replicas, and what if a node fails? | Kubernetes, Docker Swarm, HashiCorp Nomad, Amazon ECS | Scheduling, maintaining desired state, distributing and updating workloads |
| **Managed container services** | Which infrastructure components does the cloud provider operate for you? | GKE, EKS, AKS, Cloud Run, Azure Container Apps, ECS on Fargate | Provides deployment models and varying degrees of managed infrastructure |

These are **functional layers**, not four mutually exclusive one-for-one products. A single stack might use a Dockerfile to build, a registry to distribute images, Kubernetes to orchestrate, and GKE to manage the Kubernetes control plane. Conversely, a small application may need only Docker Engine and Docker Compose on a single server.

> **Quick distinction:** Docker Engine focuses on **running and managing containers on a host**; an orchestrator focuses on **managing workloads across a fleet of hosts**; cloud container services represent **how a provider delivers and operates one or more of those layers**.

## 2. What Does Docker Actually Include?

### Docker Engine, Docker CLI, and Container Runtime

The Docker CLI (`docker ...`) sends commands to the Docker daemon (`dockerd`) via an API. Docker Engine handles pulling images, creating containers, mapping ports, attaching volumes, configuring networks, and limiting CPU/RAM. On Linux, Docker Engine uses lower-level components such as **containerd** and **`runc`** to manage container lifecycles and launch containers according to the OCI runtime specification.

Fundamentally, a container is a group of processes using OS isolation and resource-control mechanisms, such as Linux namespaces and cgroups. It is **not a full virtual machine** with an independent kernel. Docker Desktop also provides a Docker environment for personal computers; on Windows/macOS, Linux containers typically run inside a virtualized Linux environment managed by Docker Desktop.

Example:

```bash
docker run -d --name web -p 8080:80 --memory=256m nginx:stable
docker ps
docker logs web
docker stop web
docker rm web
```

In this example, Docker manages the `web` container on the Docker host connected to the CLI. Running `docker run` does not form a server cluster, schedule across multiple machines, or automatically migrate the container to another host if the current host goes down.

### Dockerfile, BuildKit, Image, and Registry

- **Dockerfile** describes the steps to build an image; **BuildKit** is the build engine that optimizes caching, executes build steps efficiently, and supports advanced build features.
- **Image** is a content-immutable package containing layers and metadata to create containers. A tag like `demo-api:1.0` is a mutable reference name; a **digest** identifies the exact content of an image.
- **Registry** (such as Docker Hub or a private registry) stores and distributes images. A registry **does not run** applications.
- **Docker Engine** can build/pull images and run containers. Another system can also run OCI-compatible images; **installing Docker Engine on the target machine is not mandatory**.

Docker popularized container packaging and execution, yet **Docker, container images, and OCI standards are not synonymous**. Images can be built with non-Docker tools; lower-level runtimes can also be used without the Docker CLI.

### What Problem Does Docker Compose Solve?

Compose describes an application comprising multiple services, networks, and volumes in `compose.yaml`, and manages them through Docker Engine. For instance, a developer can launch an API, database, and message broker with a single `docker compose up -d`.

Compose supports declaring services, internal networking, restart policies, and instance counts within the connected Docker environment. However, **standard Compose is not a multi-node scheduler**: it does not provide cluster orchestration, automatic replacement of failed nodes, or load-based autoscaling like a dedicated platform. Setting `restart: unless-stopped` tells the daemon to restart containers under matching conditions, not recover when the entire host is lost.

Docker also includes **Swarm mode**, which provides multi-Engine orchestration using managers/workers, services, replicas, and placement rules. Therefore, distinguish **Docker Compose** (declaring/running an application) from **Docker Swarm** (orchestrating a Docker cluster).

## 3. What Do Orchestration Platforms Add?

Suppose an e-commerce application requires three API replicas running across multiple servers, updated without full downtime, and recovered when a node fails. Running three `docker run` commands across three machines only creates three isolated containers; the operations team must still answer manually:

1. Which node has enough free CPU/RAM for a new replica?
2. How is the actual replica count kept aligned with the desired count?
3. How do clients discover replicas when container IPs change?
4. How are new versions rolled out, health-checked, and rolled back when necessary?
5. How are data, secrets, configuration, access permissions, and observability managed?

An **orchestrator** provides mechanisms to solve these problems across multiple nodes. For example, with Kubernetes:

- Declare a **Deployment** with `replicas: 3`; controllers monitor actual state and create/replace Pods to converge toward desired state.
- The **Scheduler** picks suitable nodes; **kubelet** on each node interacts with a runtime via the **Container Runtime Interface (CRI)** to run containers.
- A **Service** provides a stable endpoint in front of a set of Pods; Ingress/Gateway and corresponding network components route external traffic inward.
- **Readiness/liveness probes**, rolling updates, resource limits, and **PersistentVolumeClaims** support workload operations when configured properly.
- **Horizontal Pod Autoscaler** can adjust replica counts from metrics, though it requires configuration and a metrics source; installing Kubernetes does not make apps autoscale automatically.

Modern Kubernetes typically uses **containerd** or **CRI-O** as its runtime via CRI. **Kubernetes does not require Docker Engine to run Pods.** The built-in `dockershim` was removed in Kubernetes 1.24; this does not prevent Kubernetes from running images built with Docker.

Orchestration also **does not automatically fix application-level problems**. For instance, adding replicas will not fix buggy transactions, out-of-sync caches, or an overloaded database. A recreated Pod does not imply its data is backed up; durable applications still require proper storage, backups, fault tolerance, security policies, and monitoring.

## 4. How Do Cloud Container Services Differ?

The phrase "container service" covers multiple management tiers. Some offer managed Kubernetes; some offer proprietary orchestration; some accept an image and expose a URL while hiding almost all underlying infrastructure.

| Service group | Examples | What users typically configure | What the provider mainly manages |
| --- | --- | --- | --- |
| **Managed Kubernetes** | Amazon EKS, Google GKE, Azure AKS | Kubernetes workloads, policies, networking, storage, nodes or compute modes | Kubernetes control plane and part of cluster operations depending on service tier |
| **Cloud-native container orchestration** | Amazon ECS | Task definitions, services, task counts, networking, IAM, and compute mode | ECS control plane and scheduling engine |
| **Managed container compute** | AWS Fargate used with ECS or EKS | Task/Pod resources, network config, and workload attributes | Underlying physical/virtual servers for workloads under the Fargate model |
| **High-level container app platforms** | Google Cloud Run, Azure Container Apps, AWS App Runner | Image/source, ports, environment, resources, access, scaling settings | Most server layers, scheduling, and revision management per platform capabilities |

The names in the table are **not at the same architectural level**:

- **ECS is an orchestration platform**, while **Fargate is a compute option** for ECS (and some EKS) workloads. Asking "ECS or Fargate?" is therefore usually a category mistake: many systems run **ECS on Fargate**.
- **EKS/GKE/AKS are managed Kubernetes services**, not runtimes replacing `containerd`/CRI-O. How much customers manage nodes, add-ons, versions, and settings varies across services and deployment modes.
- **Cloud Run/Container Apps/App Runner** suit APIs, web services, or jobs needing fast deployment with minimal cluster administration. Scale-to-zero behavior, request handling, jobs, networking, and runtime limits **depend on each specific service and configuration**.

No service is automatically "zero-operations" or "fully self-securing." Users remain responsible for configuring the application, images, secrets, IAM, access controls, data, budgets, monitoring, and updating components within their scope of responsibility.

## 5. One Image Across Different Environments

```mermaid
flowchart LR
    A["Source code + Dockerfile"] --> B["BuildKit / image build tool"]
    B --> C["Container image"]
    C --> D["Container registry"]
    D --> E["Docker Engine on one host"]
    D --> F["Kubernetes / ECS / Swarm"]
    D --> G["Managed container app service"]
    E --> H["Containers on host"]
    F --> I["Workloads across nodes"]
    G --> J["Workloads on provider infrastructure"]
```

The **critical separation** lies at the boundary between the **artifact** and **where the artifact is operated**. Development teams can produce one shared image across environments, while how ports, domains, replicas, secrets, storage, health checks, and rollbacks are declared depends on the target runtime platform.

Image portability **does not mean absolute system portability**. An image must still match the CPU architecture, operating system, user permissions, and runtime requirements; deployment configuration may also depend on cloud services like load balancers, identity providers, or databases.

### Step 1: Packaging a Minimal HTTP API

Create `app.py`:

```python
import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/healthz"):
            self.send_error(404)
            return

        payload = {"status": "ok", "hostname": socket.gethostname()}
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Create `Dockerfile` in the same directory:

```dockerfile
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY app.py ./app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
```

Build the image and run on a single machine:

```bash
docker build -t demo-api:1.0 .
docker run --rm -p 8080:8080 --memory=256m --cpus=1 demo-api:1.0
# Open another terminal:
curl http://localhost:8080/healthz
```

Docker Engine handles container execution, port mapping, and resource limits. `EXPOSE` in the Dockerfile only documents the intended port; `-p 8080:8080` actually publishes it to the host in this example. This is a minimal educational configuration; production apps need additional observability, security, and operational controls.

### Step 2: Using Compose to Manage Configuration on a Docker Host

Create `compose.yaml` in the same directory:

```yaml
services:
  api:
    build: .
    image: demo-api:1.0
    ports:
      - "8080:8080"
    restart: unless-stopped
```

Run:

```bash
docker compose up -d --build
docker compose ps
docker compose logs api
docker compose down
```

Compose makes declarations reusable and lets you expand the file with databases, caches, workers, or volumes. Even so, the `api` service still runs on the designated Docker Engine environment; this Compose file **does not provide a cluster scheduler**.

### Step 3: Keeping the Same Image While Deploying on Kubernetes

To run on Kubernetes, first push the image to a registry accessible by the cluster nodes. The example below uses an **illustrative** image name `registry.example.com/team/demo-api:1.0`: replace it with an actually pushed image and configure pull credentials if the registry is private.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-api
  template:
    metadata:
      labels:
        app: demo-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/demo-api:1.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /healthz
              port: 8080
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 256Mi
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
---
apiVersion: v1
kind: Service
metadata:
  name: demo-api
spec:
  selector:
    app: demo-api
  ports:
    - port: 80
      targetPort: 8080
  type: ClusterIP
```

Save the manifest as `k8s.yaml`, apply it to an existing cluster, and verify:

```bash
kubectl apply -f k8s.yaml
kubectl get deployment,pods,service
kubectl port-forward service/demo-api 8080:80
# Open another terminal to query http://localhost:8080/healthz
```

The Deployment requests **two Pods**; Kubernetes strives to maintain two replicas based on scheduling, cluster health, and declared configuration. The `ClusterIP` Service creates an internal endpoint; `kubectl port-forward` is strictly for testing and does not replace a production public endpoint. If testing Compose and `kubectl port-forward` on the same machine, stop one first because both bind port 8080.

In higher-level cloud environments, you can deploy the exact same image via Cloud Run or Container Apps configuration without writing Kubernetes Deployment/Service manifests directly. In exchange, you must follow the selected service's request, networking, resource, storage, and deployment model.

## 6. Comparison by Operational Problem

| Criterion | Docker Engine + Compose | Self-managed orchestrator, e.g., Kubernetes/Swarm | Managed container service |
| --- | --- | --- | --- |
| **Management scope** | Typically a single Docker environment/host | Multiple nodes within a cluster | Depends on service: managed cluster, tasks, services, or jobs |
| **Workload placement** | Operator selects the Docker host | Built-in scheduler/placement | Handled by cloud provider or service orchestrator |
| **Recovery on host loss** | Needs external mechanism to move workloads to another host | Can reschedule workloads on healthy nodes if capacity and config allow | Depends on service SLA, configuration, and operational model |
| **Scaling** | Run more containers; manually design traffic distribution | Declare replicas; autoscaling varies by solution and config | Many services include autoscaling with specific limits and rules |
| **Operational overhead** | Fewer moving parts, but manual host management, backups, patching | Greater control, requires cluster operations expertise | Lower infrastructure burden on managed parts; must control cloud spend and service limits |
| **Best suited for** | Learning, development, CI, small apps, or single servers | Multi-service/multi-node workloads, complex policies and controls | Accelerating delivery or offloading infrastructure operations |

Whenever you hear "managed," ask **managed up to what boundary**. Managed Kubernetes still requires understanding Pods, Services, IAM, storage, networking, and customer-operated components. A serverless container service drastically reduces node management, yet may constrain host control, request timeouts, network access, scaling behavior, or specialized workloads.

## 7. Choosing a Solution from Real-World Needs

**Scenario A — A developer running an API, Redis, and PostgreSQL on a laptop.** Use Docker Engine with Compose so services share a reproducible dev environment. Persist database data with volumes; there is no need to spin up a Kubernetes cluster just to run multiple containers on a laptop.

**Scenario B — A small internal app on a single VM.** Docker Engine + Compose can suffice if single-host availability is acceptable and backups, monitoring, and recovery procedures exist. If losing the VM breaches acceptable downtime, add an HA architecture or move to a suitable platform.

**Scenario C — A multi-service system needing multi-node deployment, rolling updates, isolation, and granular policies.** Evaluate Kubernetes (self-managed or managed), ECS, or an appropriate orchestrator. Account for operational cost, team skill set, and required integrations rather than merely whether it runs images.

**Scenario D — An HTTP API with a lean ops team and highly variable traffic.** Consider Cloud Run, Azure Container Apps, or an equivalent container app service. Confirm requirements such as scale-to-zero, cold starts, database connectivity, request duration, background jobs, and service-specific pricing rules.

**Scenario E — A team on AWS wanting to avoid server management for containers.** ECS with Fargate is one option; EKS with an appropriate compute mode is another when the Kubernetes API/ecosystem is needed. You do not have to pick Kubernetes solely because you use container images.

**Three quick decision questions:**

1. **How many hosts and what fault tolerance do you need?** One host favors Docker/Compose; multiple hosts and automated recovery point toward an orchestrator or managed service.
2. **What do you want to control yourself?** Fine-grained cluster/network/policy customization points to Kubernetes/ECS; offloading infrastructure points to higher-level managed platforms.
3. **What constraints does the workload have?** Request-driven APIs, short jobs, continuous daemons, and stateful databases have different needs for scaling, storage, shutdown, health checks, and cost.

## 8. Misconceptions to Avoid

| Common statement | Accurate understanding |
| --- | --- |
| "Kubernetes replaces Docker, so we stop using Dockerfiles." | Kubernetes orchestrates workloads; images can still be built from Dockerfiles using Docker/BuildKit and run by OCI-compliant runtimes. |
| "Using Docker Compose means we already have Kubernetes." | Compose manages apps within a Docker environment; Kubernetes provides a control plane, scheduler, and controllers for cluster workloads. |
| "Setting `restart: always` survives server hardware failure." | Restart policies do not migrate containers to another machine when the host becomes unavailable. |
| "Docker Hub is where the application runs." | Docker Hub is a registry; applications execute on Docker Engine, an orchestrator's runtime, or another compute service. |
| "Fargate competes directly with ECS." | ECS is orchestration; Fargate is a compute option usable alongside ECS. |
| "Managed Kubernetes means zero cluster administration." | The control plane is managed to a defined extent; workload config, security, data, and cost still require clear ownership. |
| "Three app replicas make the database safe too." | Application replicas do not replace durable storage, replication, backups, recovery, and database HA architecture. |
| "An image runs identically everywhere." | You must verify CPU/OS architecture, permissions, config, networking, storage, secrets, and target platform limits. |

## 9. End-to-End Security and Operations Linkage

Regardless of deployment layer, split responsibilities into two halves: **ensuring trustworthy images** and **ensuring a controlled runtime environment**.

- **At build time:** pick trusted base images, update dependencies, trim unnecessary files, never bake secrets into Dockerfiles/images, scan for vulnerabilities, and retain provenance/SBOM metadata when needed. Use digests when exact artifact redeployment is required.
- **At run time:** run as non-root when possible, limit CPU/RAM, configure networks and secrets, enforce registry permissions, and enable health checks and logging. Runtimes and orchestrators expose different controls that must be enabled and verified at the proper layer.
- **At orchestration time:** configure replicas, probes, rollouts, access controls, policies, monitoring, data recovery, and appropriate resources. A healthy control plane does not replace testing application resilience.
- **On managed cloud services:** understand the shared responsibility model; the provider operates committed components, while the app team remains responsible for source code, images, identities, configuration, data, and costs within its scope.

## 10. Knowledge Self-Check

1. You build an image with Docker on your laptop, while the Kubernetes cluster only has `containerd` installed. Can the cluster run that image? Under what conditions?
2. Why do `docker compose up -d` and `kubectl apply -f ...` both seem to "start the app," yet behave differently when a node goes down?
3. In an ECS-on-Fargate architecture, which component orchestrates tasks, and which provides compute?
4. Why is migrating an API from Docker Compose to Cloud Run not simply copying `compose.yaml`?
5. If an app has three replicas backed by a single unbacked-up database, has the system achieved high availability? Why or why not?

**Answer hints:** (1) Yes, if image/architecture match, nodes can pull the image, and the workload is configured properly; Docker Engine is not required on nodes. (2) Compose relies on a single running Docker environment, whereas Kubernetes reconciles desired state and schedules workloads onto healthy nodes when conditions allow. (3) ECS orchestrates; Fargate provides compute. (4) Cloud Run defines its own resource schema, request ingress, networking, identity, scaling, and deployment model. (5) No; the database is a single point of failure and risks data loss without HA, backups, and a recovery plan.

**Connecting to upcoming lessons:** Docker Engine provides host-level build, image, container, network, volume, and resource-control operations; Dockerfile/BuildKit creates deployment artifacts; Compose groups multi-service apps. Only when requirements expand across multiple hosts or demand offloading infrastructure operations do you layer on orchestrators and managed container services suited to those exact requirements.

# Knowledge Boundary Between Basic Containers and Orchestration Systems

In the **Containerization Fundamentals and Choosing Deployment Models** chapter, this lesson defines the foundational container knowledge required before moving on to workload orchestration systems. This is an important boundary in the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module: learners must understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and know how to build, distribute, and run images, as well as manage networking, storage, resources, security, and the deployment lifecycle.

Basic containers answer the question: **how do you package and run an application process consistently on a host?** Orchestration answers a larger-scale question: **how do you deploy and maintain many containerized workloads across one or more hosts in their desired state?** The two layers of knowledge are closely linked but address different responsibilities.

## Learning objectives

After this lesson, learners can:

- Explain how images, containers, and container runtimes work together to run an application.
- Identify what can be solved at the single-host level using a container runtime and application-composition tools.
- Describe the responsibilities an orchestration system adds when deploying multiple replicas across multiple hosts.
- Distinguish Docker Compose from a cluster orchestration platform such as Kubernetes or Docker Swarm.
- Determine when to learn and adopt orchestration based on actual operational requirements.

## 1. Basic containers focus on a workload on a host

A container is a way of packaging and executing an application process inside an isolated environment. The image provides the filesystem and metadata needed to launch the process; the container is an instance currently or previously created from the image; the runtime is responsible for creating and managing the execution environment on the host.

An image is typically built from multiple filesystem layers. Shared layers can be stored and reused, reducing data transfers and supporting incremental image builds. An image is released under a name and tag, then pushed to a registry so other environments can pull it. Tags are convenient for humans, while digests identify specific image content and are useful when reproducible deployments are required.

When launching a container, the runtime prepares the filesystem, network configuration, resource limits, and initial process according to the image metadata. On Linux, containers use the host machine's kernel. Mechanisms like namespaces create isolated views of PID, network, mount, IPC, UTS, and user spaces; cgroups track or limit the usage of CPU, memory, and certain other resources. Because of this, containers are typically lighter and start faster than virtual machines, though they are not computers with their own kernel like a VM.

This boundary defines the runtime's scope: the runtime creates and manages containers on a single node. By itself, the runtime does not decide which node in a cluster should run an application, how many replicas are needed cluster-wide, or how traffic should be distributed across nodes.

At the basic container level, operators must master the following skills and concepts:

| Capability | Questions to answer |
|---|---|
| Image and build | Where is the image built from, what layers does it have, and how do tags and digests differ? |
| Distribution | Which registry stores the image, and how are authentication and pulls handled? |
| Lifecycle | How do you create, start, inspect logs, inspect state, stop, and remove containers? |
| Networking | Which port does the container listen on, how are ports published to the host, and how do containers communicate? |
| Storage | Which data lives in the container-lifecycle filesystem, and which needs volumes or bind mounts? |
| Resources | How do you set CPU and memory limits, observe usage, and detect resource exhaustion? |
| Security | How can you run as an unprivileged user, drop capabilities, restrict the filesystem, and manage secrets? |
| Diagnostics | How do you inspect status, logs, processes, configuration, and why a container exited? |

This foundation is necessary regardless of whether the application later runs standalone, with Compose, or via an orchestration platform.

## 2. What changes as the number of containers and hosts grows?

On a single host, an operator can deliberately run a container, publish ports, attach volumes, and set resource limits. If there are several services, they can use a tool like Docker Compose to declare containers along with networks, volumes, and configurations and launch them together as one application.

When a system needs to run across multiple hosts, new questions arise:

- Which host still has enough CPU and memory to accept a new workload?
- If a host loses connectivity, where should its workloads be restarted?
- How do you maintain three API replicas when one replica fails?
- How do you roll out a new version in batches while keeping the service available?
- How do clients find a service's address when containers can be recreated and change addresses?
- How are configs, secrets, volumes, and network policies managed consistently across many nodes?

These questions go beyond the responsibility of a single runtime. They demand a management layer with visibility across multiple workloads and multiple nodes. That layer is the orchestration system.

## 3. Orchestration manages the desired state of workloads

Orchestration is the automated scheduling, deployment, and maintenance of containerized workloads according to declared rules or desired states. Operators describe how the application should run; the orchestration system monitors actual state and takes actions to bring the system closer to the desired state.

An orchestration platform typically provides the following functional groups:

1. **Scheduling:** selects suitable nodes based on available resources, node labels, placement constraints, and deployment policies.
2. **Maintaining replica counts:** ensures active instances match declared replicas; creates replacement instances when shortfalls are detected.
3. **Recovery and state reconciliation:** monitors workloads, detects drift, and performs recovery actions within policy limits.
4. **Scaling:** increases or decreases replica counts based on configuration or monitoring signals, depending on platform capabilities.
5. **Rollout and rollback:** updates versions according to a rollout strategy, monitors outcomes, and supports reverting to a prior version when needed.
6. **Service discovery and load balancing:** provides a stable way to access services even as backing containers are recreated or moved.
7. **Configuration and resource management:** distributes configs, secrets, volumes, network policies, and resource limits to workloads.

A core concept is **desired state**. For example, an operator declares that the API needs three replicas. A controller periodically compares the desired replica count against the actual replica count. If only two replicas remain, the system can create one more replica. This continuous loop of observing and adjusting is commonly called reconciliation.

Orchestration does not guarantee bug-free applications. It can restart or replace workloads per policy, but cannot fix logic bugs, corrupted data, slow queries, or a broken dependency on its own. Service resilience still depends on application design, storage, networking, health checks, and operational procedures.

## 4. Comparing responsibilities between basic containers and orchestration

| Aspect | Basic containers and runtime | Orchestration system |
|---|---|---|
| Primary unit of management | Containers and processes on a single host | Workloads, replicas, services, and nodes in a cluster |
| Running images | Pulls images and creates containers on the host | Coordinates which node runs the workload and instructs its runtime to create containers |
| Execution placement | Operator chooses the host or local tool executes | Scheduler selects nodes based on resources and constraints |
| Replica count | Operator manually creates and tracks | Controller maintains desired replica count |
| When a process stops | Runtime can apply a restart policy on the host | Controller can recreate the workload and, depending on context, place it on another node |
| Service networking | Configures bridges, port mappings, or networks on the host | Can provide service discovery, stable service addresses, and cluster-wide load balancing |
| Storage | Mounts volumes or bind mounts into containers | Can coordinate provisioning and attaching persistent volumes per cluster policy |
| Version updates | Operator stops and creates new containers manually per runbook | Can roll out in batches, track status, and support rollbacks |
| Operational scope | One host or a group of manually managed hosts | Multiple nodes with centrally managed state and policies |

The boundary is not merely container count. A single host might run dozens of containers without needing a cluster orchestrator. The key indicator is whether the system needs automated scheduling, state maintenance, recovery, and workload updates across multiple nodes.

## 5. Where does Docker Compose fit?

Docker Compose lets you describe a multi-container application in a configuration file. Developers can declare services, images or build contexts, ports, environments, networks, volumes, and certain startup conditions. This makes spinning up development, testing, or simple single-host deployments easy to repeat.

For example, an internal application with an API and a database can be declared as:

```yaml
services:
  api:
    image: registry.example.com/orders-api:1.4.2
    ports:
      - "8080:8080"
    environment:
      DB_HOST: db
      DB_NAME: orders
      DB_PASSWORD: ${DB_PASSWORD}
    depends_on:
      - db

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

The application can be started with `docker compose up -d`, checked with `docker compose ps`, and monitored with `docker compose logs`. Compose helps manage relationships between containers and their accompanying resources in supported environments.

However, short-form `depends_on` mainly expresses startup order. It does not prove the database is ready to accept queries. The application still needs appropriate retry logic or readiness checks. Environment variables are also just a way to pass configuration; in production environments, secrets must be protected and distributed via mechanisms suited to the deployment platform.

Compose is typically used for local development and compact single-host deployments. It does not provide a full cross-cluster workload scheduling model, multi-node state reconciliation, or cluster-level self-healing like Kubernetes or Docker Swarm. Therefore, Compose can be viewed as a tool for defining and operating multi-container applications, whereas Kubernetes and Docker Swarm are examples of cluster orchestration platforms.

## 6. Both layers collaborate in a deployment workflow

Orchestration does not replace images or runtimes. It uses those components to enforce the desired state. A typical deployment workflow may proceed as follows:

1. A developer modifies source code and tests the application.
2. The CI system builds an image, attaches a tag or digest, runs checks, and pushes the image to a registry.
3. The operator or pipeline updates deployment configuration to reference the new image.
4. The orchestration platform's control plane receives the desired state and determines which node should host the workload.
5. The node management component instructs the container runtime to pull the required image and create the container with the corresponding configuration.
6. The platform collects status, checks health, and continues adjusting workloads per policy.

```mermaid
flowchart TD
    A[Application source code] --> B[CI: build and verify image]
    B --> C[Container registry]
    C --> D[Orchestration control plane]
    D --> E[Scheduler and controllers]
    E --> F[Node agent]
    F --> G[Container runtime]
    G --> H[Containers and app processes]
    H --> I[Status and health]
    I --> D
```

The diagram shows the division of responsibilities: the pipeline builds and distributes the image; orchestration decides where workloads must be maintained and with what configuration; the runtime executes containers on each node. Status from nodes and workloads feeds back to the orchestration system so it can continue reconciling.

In Kubernetes, for example, the control plane manages cluster state, the scheduler selects nodes for unscheduled Pods, and kubelet on each node coordinates with the container runtime through the CRI interface to run workloads. Learners do not need to master the entire Kubernetes API for this lesson; the key takeaway is that the runtime still performs the work of running containers, while orchestration manages the workload lifecycle across the cluster.

## 7. Example: from development to a multi-node environment

Suppose a team develops an ordering service consisting of an API and a database.

**In development**, a single machine can run the API and PostgreSQL using Compose. The developer builds the API image, attaches a volume for database data, declares an internal network, and publishes the API port for testing. When testing changes, they can rebuild the service without installing every dependency directly onto their personal machine.

**In small production**, if the entire system still runs on one host, Compose or an appropriate runtime tool can meet requirements. Operators must proactively plan backups, monitoring, image updates, resource limits, and host recovery. Having multiple containers on a machine does not automatically yield high availability: if the host fails, all workloads on that host can be affected together.

**In a multi-node environment**, the team may need three API replicas distributed across nodes, a stable service endpoint, rolling updates, and workload replacement when a node fails. At this point, orchestration solves tasks that running containers manually on individual hosts makes difficult to control. The database must have storage and backups designed separately; placing it in a cluster does not automatically make data safe or recoverable.

The tipping point is not "having a database" or "how many containers." The tipping point arrives when requirements for scheduling, availability, scaling, updates, and multi-node management exceed what can be reliably operated manually.

## 8. When should orchestration be used?

Not every application needs Kubernetes or a cluster orchestrator. An orchestration platform brings automation, yet also adds components to install, configure, monitor, secure, and upgrade. The choice should be driven by operational needs.

| Scenario | Suitable approach to consider |
|---|---|
| A simple application running on a personal machine | Run container directly with runtime |
| Multiple services coordinating in a development environment | Docker Compose or equivalent tool |
| Small application deployed on a single host with clear operational procedures | Runtime and Compose may suffice; evaluate backups, monitoring, and host recovery |
| Need to maintain multiple replicas across multiple nodes | Orchestration platform with scheduler and controllers |
| Need centralized rollouts, rollbacks, service discovery, and resource policies | Orchestration is usually more suitable than manual management |
| Organization already has a shared container platform and cluster operations team | Integrate the workload into the existing platform per organizational standards |

Before choosing orchestration, answer these questions: does the system need to span multiple nodes; what is the desired recovery time; who is responsible for operating the cluster; can the workload run multiple replicas; where is stateful data stored; and do automation benefits outweigh platform operational costs?

## 9. Common confusions

### Image, container, and orchestration are the same thing

An image is a packaging template; a container is an instance running from an image; a runtime creates and manages that instance on a host; orchestration manages workloads and deployment state at a broader scale. Understanding each layer accurately helps pinpoint where to investigate when failures occur.

### Having a restart policy means having cluster-level self-healing

A runtime restart policy can restart a container on the same host according to configured conditions. It does not automatically find another node if the host is completely lost, reschedule workloads across a cluster, or maintain replica counts across multiple machines.

### Running multiple containers equals orchestration

A single host can run multiple containers using runtime commands or Compose. Cluster orchestration adds state management and workload distribution across nodes. Container count is not the sole criterion distinguishing the two approaches.

### Health checks guarantee an application is always working properly

Health checks only provide status signals based on configured criteria. If the criteria are flawed, they may report healthy for an application unable to serve actual requests or report failing for a working application. Platforms can use this signal to restart, replace, or stop sending traffic, but cannot fix the root cause on their own.

### Volumes guarantee data can never be lost

Volumes decouple data from the container's lifecycle within the scope of the storage configuration. They do not inherently guarantee backups, cross-node replication, disaster recovery, or data consistency. Those requirements must be designed and verified separately.

### Orchestration builds and tests images automatically

Typically, building, testing, and releasing images belong to the development/delivery pipeline. An orchestrator receives image references and deploys workloads according to configuration. The two workflows must integrate, but they serve different purposes.

## 10. Competencies to achieve before moving to orchestration

Learners have mastered container fundamentals when they can independently perform and explain the following:

- Write a Dockerfile or equivalent build configuration to create reproducible images; understand layers, tags, and digests.
- Push images to a registry and pull images into another environment.
- Start, inspect, view logs, stop, and replace containers using the runtime.
- Configure ports, networking, environment variables, volumes, and bind mounts according to application needs.
- Set CPU and memory limits and recognize the impact when a container exceeds limits.
- Run processes as an appropriate user, drop unnecessary privileges, and protect sensitive information.
- Distinguish temporary data inside a container from data that must persist across container recreations.
- Diagnose common failures such as image pull failures, port misconfiguration, missing environment variables, improper volume permissions, or exited processes.

When moving to orchestration, these competencies are reused at the workload and cluster level. Learners expand their mindset from "creating one properly configured container" to "declaring the desired state for an application and letting the platform maintain that state." Concepts such as images, ports, volumes, resource limits, health checks, and secrets retain their full meaning; orchestration provides a way to manage them across many workloads and nodes.

## Self-check

1. A container stops and is restarted by the runtime on the same host. How does this differ from a node going down and orchestration placing the workload on another node?
2. Why might an application with four containers running on one server not necessarily need Kubernetes?
3. In a CI/CD workflow, which component builds the image, which component decides which node runs the workload, and which component directly creates the container?
4. How does Compose help when developing a multi-service application, and what requirements prompt a team to consider a cluster orchestrator?
5. If an API has three replicas but all three depend on a single database, does increasing API replicas automatically eliminate the database's single point of failure? Why or why not?

When able to answer these questions by connecting them to images, runtimes, hosts, nodes, and desired state, learners have established the boundary between basic container knowledge and the responsibilities of an orchestration system.

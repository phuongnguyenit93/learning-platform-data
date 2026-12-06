# Prerequisite Knowledge in Linux, Networking, Containers, and Distributed Systems

The **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module helps learners understand how container orchestration works on a cluster: the system records desired state, selects nodes to run workloads, provides discovery and storage, tracks workload lifecycles, rolls out versions, self-heals, and scales. These concepts are grounded in common mechanisms used in Kubernetes.

To understand cluster behavior, learners need an adequate foundation in the Linux operating system, computer networking, containers, and distributed systems. The four areas connect together: Linux manages processes and resources on each node; networking connects processes and nodes; containers package applications with their runtime environment; and distributed systems explain how multiple nodes coordinate amid latency, failures, or changing state. This article organizes the prerequisite knowledge to prepare and shows how it surfaces in orchestration.

## 1. The Big Picture

Imagine a web application deployed across three servers. Each server runs Linux. The application is packaged as a container image and launched as containers. Containers need to communicate over the network, may need to read data from volumes, and must be monitored to know when they are ready to serve.

When a server fails, the cluster must recognize affected workloads and create replacements on suitable nodes. When a new application version is deployed, the system must replace old instances in a controlled progression. When traffic increases, the system can increase application replicas if sufficient resources and suitable autoscaling policies exist.

Those scenarios rest on foundational questions:

- Which processes is Linux running, how much CPU and memory are they using, and which user has permission to control them?
- Which port can a process listen on, how are IP addresses routed, and how are service names resolved?
- How does an image differ from a running container, where is data stored, and how does a container react when receiving a stop signal?
- What happens when a node, a process, or a network connection fails? How does the system detect and restore state?

## 2. Linux Foundations

Linux is typically the operating system of cluster nodes. Learners do not need deep administration skills in one specific distribution, yet must understand how Linux organizes resources and provides an execution environment for processes.

### 2.1. Filesystems and Mounts

Linux organizes resources as a directory tree starting at `/`. Common paths include:

| Path | Typical role |
| --- | --- |
| `/etc` | System and service configurations |
| `/var/log` | System and application logs |
| `/var/lib` | State data of certain services |
| `/tmp` | Temporary files |
| `/proc` | Virtual information about processes and the kernel |
| `/sys` | Device information and kernel interfaces |
| `/dev` | Devices represented as files |

A filesystem can be mounted onto a directory in this tree. Thus, a path seen by a process may belong to a separate filesystem or storage device different from the root filesystem. The mount concept is particularly important when containers need to read configuration, write logs, or persist data across restarts.

In container environments, a directory from the node can be mounted into a container. If the container is recreated, the container's ephemeral writable filesystem layer is generally not the right place to keep data needing long-term persistence. Such data needs a volume or separately managed persistent storage mechanism.

### 2.2. Processes, Signals, and Lifecycle

A process is an executing program. Each process has a PID, user info, state, consumed resources, and execution threads. Processes can spawn child processes; the operating system schedules processes and allocates CPU time.

Learners should understand basic process states, how to view running processes, and how a process terminates. When stopping a service, the system commonly sends a `SIGTERM` signal so the process gets an opportunity to close connections, finish work, and release resources. `SIGKILL` forces the process to terminate without letting it run shutdown logic. Therefore, applications should handle stop signals appropriately.

Inside a container, the main process usually runs as PID 1 inside the container's PID namespace. This process must receive and handle stop signals properly; if the application spawns child processes, it must also reap terminated child processes. How `ENTRYPOINT` and `CMD` are written in an image can affect whether signals are forwarded to the application.

An existing process does not guarantee the application is ready to serve. The process might still be initializing database connections, loading data, or waiting on a dependent service. The distinction between running state and ready state underpins health checks and readiness probes.

### 2.3. Users, Groups, and Permissions

Linux associates every process and file with a user (UID) and group (GID). Read, write, and execute permissions are evaluated for owner, group, and others. The `root` account holds broad administrative privileges; applications should run with least-privilege permissions to limit the impact of bugs or exploitation.

These concepts surface directly when configuring containers. An application may fail to read a mounted file if the UID/GID inside the container does not match the file's permissions on the node. Running containers as `root` also affects security boundaries. Learners should know how to inspect ownership, permissions, and the current user.

### 2.4. CPU, Memory, Disk, and Logs

Every process consumes resources. CPU represents processing time; memory holds actively used data; disk stores persistent and temporary data; logs record events to assist operations and diagnosis.

Two concepts to distinguish when reading metrics are usage and limit. A process may attempt to consume more resources than the environment permits. Linux cgroups support tracking and limiting resources for process groups; container runtimes and orchestration platforms rely on these mechanisms to enforce CPU and memory limits.

The following commands are useful when inspecting a Linux node:

| Command | Purpose |
| --- | --- |
| `ps -ef` | List processes |
| `top` or `htop` | Observe CPU and memory over time |
| `free -h` | Check memory status |
| `df -h` | Check filesystem capacity |
| `du -sh <path>` | Estimate disk usage of a directory |
| `systemctl status <service>` | View service status on systemd-based systems |
| `journalctl -u <service>` | Read service logs on journald-based systems |
| `ss -lntup` | Inspect listening TCP/UDP sockets |

Command names and tools can vary across Linux distributions. What matters is knowing how to locate processes, resources, sockets, logs, and service status when an application does not behave as expected.

## 3. Computer Networking Foundations

Workloads in a cluster commonly communicate over the network. Understanding addressing, routing, ports, DNS, and application protocols helps learners pinpoint whether an error lies in the application, process, network configuration, or a dependent service.

### 3.1. IP Addresses, Subnets, and Routing

An IP address identifies a network interface within a network scope. A subnet or CIDR represents the network portion of addresses, such as `192.168.10.0/24`. A default gateway forwards traffic destined for other networks. The routing table decides which interface or next hop sends a packet onward.

A node can have multiple interfaces and multiple IP addresses. Containers can also have their own network namespaces and network addresses. Consequently, `localhost` inside a container points only to that container's own network namespace; it does not automatically point to the host or another container.

NAT (Network Address Translation) alters addresses or ports as traffic crosses a network boundary. Container port mapping typically uses forwarding mechanisms to route connections from a node port to a container port. Opening a port on a node does not automatically guarantee the service is reachable everywhere: firewalls, routes, and network policies can still block connections.

### 3.2. Ports, Sockets, and TCP/UDP

An IP address identifies a network interface; a port identifies a service endpoint on that machine. A socket is a communication endpoint used by a process. For example, a web server may listen on TCP port `80` or `443`.

TCP provides a connection-oriented byte stream guaranteeing ordering and retransmission when needed. UDP sends datagrams without establishing a TCP-style connection; applications handle reliability requirements themselves if needed. Learners should know that HTTP typically runs over TCP, DNS typically uses UDP and can also use TCP, and a service listens on a specific protocol/port.

When diagnosing connectivity, check in order: does the name resolve to the right address; is the address routable; is a process listening on the port; do firewalls or network policies permit traffic; and finally does the application respond with the right protocol?

### 3.3. DNS and Discovery

DNS maps domain names or hostnames to address records. Through DNS, applications can connect to a stable name instead of knowing individual process IP addresses.

In a cluster, a workload's address can change when it is recreated or moved to another node. Service discovery provides a stable name or access point so other components can locate the service. Kubernetes typically integrates internal DNS so workloads can reach Services by name.

DNS involves caching and TTLs, so record updates do not necessarily appear everywhere immediately. When encountering discovery errors, check records, resolver configuration, network scope, and cache duration.

### 3.4. HTTP, HTTPS, and TLS

HTTP defines how clients and servers exchange requests and responses. A request usually includes a method, path, headers, and optionally a body; a response has a status code, headers, and payload. Status codes such as `200`, `404`, and `503` distinguish successful responses, missing resources, and temporarily unavailable services.

HTTPS is HTTP protected by TLS. TLS provides encryption in transit, server authentication via certificates, and data integrity protection. When HTTPS connections fail, inspect the hostname, certificate, certificate expiration, and TLS configuration.

Useful commands for network troubleshooting:

| Command | Purpose |
| --- | --- |
| `ip addr` | View addresses on network interfaces |
| `ip route` | View the routing table |
| `ss -lntup` | View listening sockets |
| `getent hosts <name>` or `dig <name>` | Check name resolution |
| `curl -v http://<host>:<port>` | Observe HTTP connection flow |
| `curl -I https://<host>` | Inspect HTTPS response headers |

## 4. Container Foundations

Containers isolate one or more processes along with their permitted filesystem, networking, and resources. Containers share the host operating system's kernel. An image is a versioned immutable package used as input to create containers; a container is a running or stopped instance created from an image.

### 4.1. Images, Registries, and Runtimes

A container image typically consists of multiple filesystem layers and metadata describing how to start the application. Images are stored and distributed via registries. A tag like `app:1.2` helps humans choose a version, while a digest identifies exact image content. In deployment environments requiring reproducibility, digests pinpoint the exact image used.

The container runtime is responsible for creating and managing the container execution environment. OCI standards define common image formats and runtime interfaces, allowing tools to interoperate. The orchestration platform communicates with the runtime through an appropriate interface layer to request creating, starting, and stopping containers.

### 4.2. Isolation and Resource Limits

Linux namespaces provide isolated views of resources such as PIDs, networking, mounts, and hostnames. Cgroups organize processes into groups to track and limit resources such as CPU and memory. Together, these two mechanisms form the foundation of containers on Linux.

Isolation does not mean a container has its own kernel. The kernel remains shared with the host, so permissions, kernel capabilities, and resource limits on the node can all affect containers. Learners should understand that containers share the host kernel and must be configured with appropriate privileges.

### 4.3. Configuration, Ports, and Data

Applications inside containers typically receive configuration via environment variables or mounted files. Configuration should be decoupled from images so the same image can run across multiple environments with different values.

A container has an ephemeral writable filesystem tied to its lifecycle. If data must persist across container replacements, the application must write to a volume or persistent storage service. When mounting a directory into a container, verify the path, UID/GID permissions, and read/write modes.

A container can listen on a port inside its network namespace. For external clients to reach it, appropriate networking configuration or port mapping is required. A process listening on `127.0.0.1` inside a container may not accept connections arriving from other network interfaces; understand the application's bind address.

### 4.4. Container Lifecycle and Logs

A container typically goes through created, started, running, stopped, or exited states. If the main process exits, the container also exits. Restart policies can instruct the runtime or orchestration platform to restart the container depending on conditions.

Applications should write logs to standard output and standard error so the runtime can collect them. Logs should contain enough context to determine timestamp, component, and failure cause. When stopping, applications should handle signals, close connections, and complete active operations within the allowed grace period.

With Docker or Podman, the following illustrative commands help observe the container lifecycle:

```bash
docker image ls
docker run --name web-lab -d -p 8080:80 nginx
docker ps
docker logs web-lab
docker inspect web-lab
docker stop web-lab
docker rm web-lab
```

The example runs a test web server and maps host port `8080` to container port `80`. You can replace `docker` with the corresponding Podman command if the environment uses Podman. A runtime and appropriate permissions are required to run these commands.

## 5. Distributed Systems Foundations

A distributed system consists of multiple independent computers or processes coordinating over a network to provide a service. A container orchestration cluster is a distributed system: nodes can reboot, connections can slow down or drop, and components can observe state at different moments.

### 5.1. Nodes, Clusters, and Control Plane

A node is a machine participating in a cluster and providing resources to run workloads. A cluster groups nodes together with management components. In Kubernetes architecture, the control plane stores and orchestrates cluster state; worker nodes provide the execution environment for workloads. Components on nodes coordinate with the control plane to bring workloads into requested state.

Learners should distinguish declared resources (such as a workload requesting three replicas) from actual running processes on nodes. Declared resources describe the goal; actual state can change while the system works toward that goal.

### 5.2. Desired State and Reconciliation

A declarative system lets operators describe the target state, such as replica count, image, ports, and configuration. Controllers observe current state, compare it with desired state, and perform actions to reduce discrepancies. This cycle of observation and adjustment is called reconciliation.

For example, if a workload requests three replicas yet only two remain active, the controller can create a replacement replica. If configuration specifies a new image, the system can roll out new replicas according to a rollout strategy. This process can take time; meanwhile, current state does not fully match desired state.

Because reconciliation can repeat, control operations should be idempotent: repeating the same request causes no unintended side effects. Learners need to understand the difference between issuing a one-off resource creation command and continuously maintaining a declared state.

### 5.3. Partial Failures, Timeouts, and Retries

In a distributed system, one component may fail while others keep working. A client may not know whether the server processed a request if the connection drops before receiving a response. This is partial failure.

Timeouts cap how long an operation waits. Retries repeat failed operations, yet retrying continuously and too quickly can worsen load on an already overloaded service. Backoff increases the delay between attempts; jitter adds randomness so many clients do not retry simultaneously. For operations that create data or charge payments, consider idempotency keys or duplicate-prevention mechanisms.

### 5.4. Replication, Availability, and Consistency

Replication maintains multiple copies of data or workloads to improve availability and fault tolerance. Availability refers to the system's ability to keep serving requests; consistency refers to the degree to which replicas observe the same data state.

A service with multiple application replicas can continue accepting requests when one replica fails, provided healthy replicas remain and traffic distribution works. However, increasing replicas does not automatically solve everything: shared data, sessions, synchronization locks, and dependent service limits still need suitable design.

With replicated data, updates may take time to propagate. Eventual consistency describes cases where replicas may temporarily differ yet converge if no new updates arrive and synchronization finishes. Learners should recognize that reads immediately following writes can depend on the system's consistency model.

### 5.5. Health Checks and System Observability

Systems need signals to know whether a process is running, ready to receive traffic, or failing. A health check that only tests whether a process exists can miss cases where the application cannot serve requests. In Kubernetes, three common probes serve distinct roles:

- **Startup probe** grants slow-starting applications startup time; the system waits for this probe to succeed before applying other probes.
- **Readiness probe** indicates whether the workload is ready to accept traffic.
- **Liveness probe** indicates whether the process needs to be restarted because it is no longer operating properly.

System observability commonly combines logs, metrics, and traces. Logs record events; metrics show numeric measurements over time such as CPU, memory, request counts, and error rates; traces follow a single request across multiple components. These three data sources help answer different questions during troubleshooting.

## 6. YAML and Declarative Configuration

Kubernetes commonly uses YAML to describe resources. Learners should be able to read key-value structures, lists, strings, numbers, booleans, and indentation. YAML depends on whitespace; nested levels must be indented consistently.

A condensed example of a declarative configuration:

```yaml
replicas: 3
template:
  image: example/web:1.0
  ports:
    - containerPort: 8080
```

This example only illustrates YAML structure and the meaning of certain fields. Real Kubernetes resources also include `apiVersion`, `kind`, `metadata`, and `spec`, with specific schemas for each resource type. When editing YAML, check both syntax and the meaning of fields for the given resource type.

Beyond YAML, learners should be comfortable with the terminal, environment variables, command exit codes, pipes, and input/output redirection. Git is also helpful for tracking configuration changes and reverting to previous versions.

## 7. Connecting Prerequisite Knowledge to Kubernetes

The following table links the concepts covered with components and behaviors commonly seen in a Kubernetes cluster:

| Prerequisite area | Manifestation in cluster | Operational questions it answers |
| --- | --- | --- |
| Linux processes and signals | Container processes, kubelet, and runtime | Is the process running? Does it receive stop signals? |
| Linux users, groups, and permissions | `securityContext`, file and volume permissions | Why cannot the application read or write a file? |
| CPU, memory, and cgroups | Resource requests/limits and container caps | Why is the workload starved of resources or throttled/killed? |
| Filesystems and mounts | Volumes, PersistentVolumes, and container mounts | Does data survive after replacing a container? |
| IP, routing, ports, and TCP/UDP | Pod networking, Services, and NetworkPolicies | Why can two workloads not connect? |
| DNS and discovery | DNS for Services and in-cluster service names | Why does a Service name fail to resolve or point to the wrong target? |
| Images and container runtimes | Container images, image pulls, and container lifecycle | Why does an image fail to pull or a container fail to start? |
| Reconciliation and desired state | Deployments, StatefulSets, and controllers | Why does actual replica count differ from declared replica count? |
| Replication and partial failures | Replicas, rollouts, and self-healing | How does the system react when a Pod or node fails? |
| Health checks and observability | Probes, logs, metrics, and traces | Is the workload running, ready, or needing a restart? |
| Permissions and identity | RBAC, ServiceAccounts, and security contexts | Who is allowed to view or modify which resources? |

The scheduler selects nodes based on requested resources and scheduling constraints. Kubelet on each node coordinates with the container runtime to run workloads. CNI provides Pod networking; Services and DNS support discovery; CSI integrates storage systems. Controllers watch resources and adjust state. Grasping Linux, networking, container, and distributed-systems foundations helps learners understand each component's role during hands-on practice.

## 8. Preparatory Exercises

The following short exercises can be performed on a Linux machine or equivalent lab environment. The goal is to observe behavior and explain results without needing to deploy a full cluster.

### Exercise 1: Observe a Linux Node

1. Use `ps -ef` to locate a familiar process.
2. Use `top` or `htop` to view CPU and memory usage.
3. Use `df -h` to inspect filesystems and `free -h` to inspect memory.
4. Use `ss -lntup` to find a listening port.
5. Pick an existing service and read its status or logs using the distribution's appropriate tool.

After observing, explain which process owns the socket, where the service writes logs, and what happens if the process exits.

### Exercise 2: Trace a Request Path

1. Use `ip addr` and `ip route` to view the machine's addresses and default route.
2. Use `getent hosts <name>` or `dig <name>` to verify DNS.
3. Use `curl -v https://<host>` against a suitable test server to observe the HTTP connection and response.
4. If an error occurs, identify whether it appeared at name resolution, TCP connection, TLS handshake, or HTTP response.

Do not include credentials or private data in test URLs or commands.

### Exercise 3: Track a Container Lifecycle

If Docker or Podman is available on the machine, run the test web server from Section 4's example. Then inspect the container list, logs, configuration details, and reachability through the host port. Stop and remove the container when finished.

Answer: which image was used; what is the main process; which ports were mapped; where do logs come from; what data will be lost when the container is removed; what must change if you want data to persist across future runs?

### Exercise 4: Reason About a Cluster

Suppose a Deployment requests three replicas, yet one node loses connectivity. Describe what needs to be checked:

- Node status and Pods scheduled onto that node.
- Ready replica count versus desired replica count.
- Whether the scheduler can place replacement workloads onto other nodes with enough resources.
- Networking, discovery, and volume availability for replacement workloads.
- Logs, events, and metrics to examine for root cause.

This activity connects foundational concepts to how controllers, the scheduler, and node components coordinate to restore service.

## 9. Readiness Before Starting the Module

Learners have a suitable foundation when they can:

- Use the terminal to navigate directories, read files, find processes, and check basic resources.
- Explain PIDs, signals, UID/GID, file permissions, and the meaning of mounts.
- Distinguish IP, subnet, gateway, port, socket, DNS, and routing.
- Describe the difference between TCP and UDP, as well as how an HTTP/HTTPS request travels over the network.
- Distinguish images from containers and understand the roles of registries and runtimes.
- Explain why containers need externalized configuration, volumes, resource limits, and stop-signal handling.
- Understand that a cluster can experience partial failures, latency, and temporarily inconsistent state.
- Read basic YAML and understand the idea of desired state.

If a few topics are missing, learners can fill them in alongside hands-on practice. Prioritize Linux processes, IP/DNS/ports, container lifecycles, and desired state; these appear constantly when deploying, observing, and troubleshooting workloads.

## 10. Connecting to What Comes Next

Once you understand how Linux manages processes and resources, you can explain why workloads need proper requests, limits, and access permissions. When you grasp IPs, ports, DNS, and routing, you can trace traffic paths between Pods and Services. Understanding images, runtimes, filesystems, and stop signals lets you read workload configurations and diagnose startup failures. Finally, knowledge of desired state, reconciliation, replication, and partial failures lays the groundwork for learning scheduling, rollouts, self-healing, autoscaling, access control, and cluster troubleshooting.

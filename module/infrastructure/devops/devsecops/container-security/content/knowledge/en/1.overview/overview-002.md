# Distinguishing Image, Container, Registry, Runtime, and Orchestrator

When deploying an application with containers, we often hear phrases like "build Docker," "push a container to the registry," "Kubernetes runs the image," or "containerd orchestrates Pods." These shortcuts can easily cause beginners to confuse **the software package**, **the running process**, **the package distribution store**, **the execution component**, and **the orchestration system**. In DevSecOps, confusion over responsibility boundaries can lead to missed security controls.

This lesson builds a mental model for **DEVSECOPS_CONTAINER_SECURITY**: protecting workloads from image creation, distribution through a registry, and launch by a container runtime to operation by an orchestrator. This serves as the foundation for further study on vulnerability scanning, SBOMs, image signing, Linux privileges, Pod/Kubernetes policies, secrets, runtime observability, and incident response.

## 1. Learning objectives

After this lesson, you will be able to:

1. Accurately explain **image, container, registry, runtime, orchestrator** and the relationships between them.
2. Distinguish between a **content-immutable image** and a **container's writable state**, as well as **tag** versus **digest**.
3. Describe the path from source code → image → registry → node → process inside a container.
4. Identify where Docker Engine, containerd, CRI-O, runc, kubelet, Pod, and Kubernetes participate in operations.
5. Map each layer to appropriate security controls and select diagnostic steps when deployment errors occur.

## 2. The big picture: five concepts, five roles

Imagine a web service that needs to run three replicas:

- **Image** is the pre-packaged bundle containing the application along with its files, libraries, and startup configuration.
- **Registry** is the repository for storing and distributing images to developer machines, CI/CD systems, and nodes.
- **Runtime** is the software on the machine running the workload that fetches/prepares the image and creates the process execution environment according to the requested configuration.
- **Container** is a specific running instance of an image: it has processes, resources, isolated namespaces, and its own state.
- **Orchestrator** is the system maintaining desired state across multiple workloads/nodes: selecting nodes, requesting container creation, detecting failures, and replacing replicas.

| Concept | Nature | Typical example | Question it answers | Key security control points |
|---|---|---|---|---|
| **Image** | Bundle of content and metadata used as a launch template | OCI image built from a Dockerfile | "What will the application run from?" | Base image, libraries, default configuration, CVE scanning, SBOM, provenance |
| **Container** | One or more isolated processes allocated resources on a host | Web container listening on port 8080 | "Which execution instance exists?" | User, capabilities, filesystem, networking, secrets, process behavior |
| **Registry** | Service storing/distributing images and related artifacts | GHCR, Harbor, Amazon ECR | "Where is the image pulled from, and who can push/pull?" | Authentication, authorization, TLS, tag protection, signatures, access logs |
| **Runtime** | Software on a node managing container lifecycle and execution | containerd, CRI-O; runc/crun at the lower layer | "How does the OS create/run the container?" | Linux isolation, security configuration, runtime/host patches, process observability |
| **Orchestrator** | System declaring and maintaining desired state | Kubernetes | "How many replicas run, on which nodes, how do they recover?" | RBAC, admission, Pod Security, NetworkPolicy, quotas, service accounts |

**One image can spawn many containers.** Containers share the initial image content while having their own identity, processes, resources, and generated writes. A registry is not a running container; an orchestrator does not directly replace the kernel to provide isolation mechanisms.

## 3. Image: the content bundle used to create containers

### 3.1. What is inside an image?

An OCI container image typically consists of:

- **Layers:** filesystem content layers, such as the base system, libraries, and application files. Multiple images can share layers.
- **Image configuration:** default settings such as startup command, environment variables, working directory, user, exposed port metadata, and other metadata.
- **Manifest:** describes the blobs/layers and config making up the image; multi-architecture images can use an image index pointing to platform-specific manifests.

Content is identified by a **digest** (e.g., SHA-256). When content changes, the corresponding digest changes. Thus, saying an "image is immutable" refers to **content referenced by digest**, not that a tag name always remains fixed.

Example of an image reference:

~~~text
ghcr.io/example-org/catalog-api:1.0.0
|----- registry -----| | repo | |tag|

ghcr.io/example-org/catalog-api@sha256:<digest-64-ky-tu-hex>
|----- registry -----| | repo | |---- digest ----|
~~~

A **tag** like **1.0.0** or **latest** is a human-readable label that can be repointed to a different image if the registry allows it; a **digest** identifies specific manifest content. Pinning by digest prevents subsequent deployments from accidentally pulling new content under an old tag. However, a digest **does not prove on its own** who built the image or whether the image is safe: signature verification, build provenance, and content checks are still needed.

### 3.2. An image is not a container

An image can be built, scanned, signed, stored, and copied while no process is running. An image may hold default configuration, yet **it does not consume CPU/RAM to run the application**. When the runtime creates a container from an image, it prepares the filesystem, environment, and starts the process. A container-specific writable layer can be stacked on top of the read-only filesystem from the image; modifications in that writable layer do not automatically alter the original image.

Security implications:

- Vulnerabilities in image packages exist **before** any container runs; scan images in CI and while stored in the registry.
- Secrets written into a Dockerfile, layer, build environment variable, or build history risk persisting in the artifact. **Do not embed tokens, passwords, or private keys into images**; use secure build/runtime secret mechanisms.
- The default user and startup command in an image influence the container's security posture, though runtime policies can enforce additional restrictions.
- An image verified today may fail policy next month; track new CVEs and maintain a rebuild/redeploy process.

## 4. Registry: an image distribution store, not where apps run

A registry implements an artifact distribution protocol, allowing clients to **push** and **pull** manifests/layers. A registry can host many repositories; each repository holds multiple tags/digests. For example, **ghcr.io/example-org/catalog-api** is the repository, and **:1.0.0** is the tag.

Common flow:

1. CI builds the image, runs checks, and determines the artifact meets requirements.
2. The client authenticates with the registry and pushes the required blobs/manifest.
3. A node or developer workstation authenticates (if needed), requests the manifest by tag/digest, and downloads missing blobs.
4. The runtime uses the downloaded content to prepare the filesystem and launch the container.

A registry may integrate vulnerability scanning, store SBOM artifacts, signatures, or retention policies, but **exact capabilities depend on the product and configuration**. Do not assume an image in a registry has already been scanned, signed, or approved.

Key protection layers for a registry:

| Risk | Appropriate control |
|---|---|
| Push token leaked, attacker overwrites tag | Least-scoped tokens, short lifetimes, separated read/write permissions, MFA for user accounts, tag protection/immutability |
| Pulling forged or wrong-version image | Registry allowlist, digest pinning, signature/provenance verification, admission checks |
| Insecure transport | HTTPS/TLS, certificate validation and trust configuration |
| Image contains outdated or malicious packages | Periodic scanning, release-blocking rules, SBOMs, exception management and image updates |
| Lack of incident investigation visibility | Push/pull audit logs, permission-change logs, retaining digest and release pipeline identity trails |

**Remember:** A registry distributes *artifacts*. It does not run application processes, decide replica counts, or replace failed containers.

## 5. Container: a specific execution instance of an image

On Linux, a container is typically a set of processes running on the **host kernel**, leveraging several mechanisms:

- **Namespaces:** restrict visibility of processes, mounts, networking, hostname, IPC, users, etc., depending on configuration.
- **cgroups:** track or limit resources such as CPU, memory, and process count.
- **Capabilities:** divide Linux root privileges into smaller units; unnecessary privileges can be dropped.
- **seccomp, AppArmor, SELinux:** narrow the system calls and behaviors a process is allowed to perform, depending on platform support.
- **Filesystem/mounts and networking:** provide filesystem layers, volumes, and network interfaces/ports for the running instance.

This is **operating-system-level isolation**, not equivalent to a virtual machine with an independent kernel. Running containers as root, in privileged mode, with host namespaces, or with sensitive mounts can significantly increase impact if exploited. Isolation mechanisms are only as effective as the actual configuration and host patching.

A container typically has:

- A **Container ID** and lifecycle state: created, running, stopped/exited...
- A **referenced image** and runtime settings: user, args, env, mounts, limits, network.
- A **main process** and child processes; when the main process exits, the container typically exits.
- A **writable filesystem portion** for the running instance; persistent data should use appropriate storage (e.g., volumes), not rely on the writable layer of a replaceable container.

In Kubernetes, a **Pod** is the smallest deployable/schedulable unit: a Pod can hold **one or more containers** sharing certain resources such as a network namespace and volumes as configured. Therefore, "Pod" and "container" are not synonymous.

## 6. Runtime: the component that turns configuration into container processes

"Container runtime" is sometimes used to refer to multiple software layers. It helps to distinguish:

| Layer | Examples | Role |
|---|---|---|
| High-level container runtime/manager | **containerd**, **CRI-O** | Manages images, snapshots, container lifecycles, and node interaction; exposes the interface kubelet uses to request operations |
| Low-level OCI runtime | **runc**, **crun** | Reads the OCI runtime spec, sets up isolation mechanisms, and executes container processes on Linux |
| Interface used by Kubernetes | **CRI (Container Runtime Interface)** | API enabling **kubelet** to communicate with compatible runtimes |
| Development/management tooling | **Docker CLI/Engine** | Builds and manages images/containers on a host; Docker Engine commonly uses containerd and an OCI runtime underneath |

Key distinctions:

1. **Docker CLI is not the low-level runtime.** Docker commands send requests to Docker Engine; the engine and underlying components carry out the work.
2. **containerd is not Kubernetes.** It manages containers on a node; Kubernetes decides which workloads must be maintained declaratively.
3. **runc is not a registry.** It does not act as an image distribution store.
4. **CRI is not OCI.** CRI is the kubelet–runtime interface; OCI standards define image/runtime formats and how containers are executed.
5. **A container runtime differs from runtime threat detection tools.** For instance, a syscall/behavior monitoring system can detect anomalies; this observability complements the runtime rather than replacing it.

In a Kubernetes cluster, a simplified flow is **kubelet → CRI → containerd/CRI-O → runc/crun → container process**. The real flow also involves networking, volumes, Pod sandboxes, and other setup steps.

## 7. Orchestrator: maintaining desired state

An orchestrator like **Kubernetes** solves the problem of running **many** containers across **many** machines. Operators declare, for example: "the web service has two replicas, each running image X, with CPU/RAM limits and security policy Y." Kubernetes continuously compares actual state to desired state and works to converge the system toward it.

Kubernetes components to recognize:

- **API server:** receives and validates requests to create/update resources.
- **Scheduler:** selects a suitable node for unscheduled Pods.
- **Controllers:** maintain desired state, such as a Deployment requesting a specific replica count.
- **Kubelet on the node:** watches assigned Pods, invokes the runtime over CRI, and reports status.
- **Container runtime on the node:** creates/runs/stops containers and manages images/sandboxes as instructed.

An orchestrator provides features like rolling updates, automatic replacement of Pods that no longer match desired state, network configuration, volume declarations, and multi-workload management. It **does not mean** every launched container is secure. Enforcing policies requires properly configuring RBAC, admission, Pod Security, NetworkPolicy, service accounts, secret management, and node permissions.

## 8. An end-to-end journey: from build to running

~~~mermaid
flowchart LR
    A["Source code + Dockerfile"] --> B["CI / Image build"]
    B --> C["OCI image<br/>layers + config + manifest"]
    C --> D["Registry<br/>repository + tag/digest"]
    E["Deployment / Pod spec"] --> F["Kubernetes control plane"]
    F --> G["Node: kubelet"]
    G -->|"CRI: pull / create / start"| H["containerd or CRI-O"]
    D -->|"Distribute image"| H
    H --> I["runc or crun"]
    I --> J["Running container<br/>process + isolation + resources"]
~~~

Correct sequence for reading the diagram:

1. **Build:** the build tool creates an OCI image from source, Dockerfile, and dependencies, producing a storable artifact.
2. **Verify/release:** the pipeline checks vulnerabilities, secrets, SBOM, and provenance/signatures per policy, then pushes the image to the registry.
3. **Declare:** operators create a Deployment/Pod spec referencing the image, replica count, resources, and security context.
4. **Orchestrate:** Kubernetes receives the spec, admission evaluates it against configured policies, the scheduler picks a node, and kubelet watches the assigned Pod.
5. **Pull and execute:** kubelet invokes the runtime over CRI; the runtime pulls/prepares the image from the registry, creates the sandbox, and starts the container via underlying components.
6. **Operate:** kubelet and controllers monitor status; runtime observability systems can detect anomalous behavior while the workload is active.

**Control placement is not interchangeable:** Vulnerability scanning in CI/registry cannot replace Linux runtime restrictions; running as non-root does not prove an image came from a trusted pipeline; Kubernetes RBAC does not replace protecting registry push tokens.

## 9. Lab A: one image creating one container with Docker

The following example uses Python's simple web server to observe the image/container lifecycle. **Use this illustrative app only in a lab**, never use Python's **http.server** as a production web server. The lab machine requires Docker Engine/Docker Desktop running in Linux containers mode.

### Step 1 — Create content and Dockerfile

Create a **public** directory with **public/index.html**:

~~~html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Container Security Lab</title>
  <h1>Xin chào từ container!</h1>
</html>
~~~

Create **Dockerfile** in the parent directory of **public**:

~~~dockerfile
FROM python:3.13-slim
WORKDIR /srv
COPY --chown=10001:10001 public/ /srv/public/
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/srv/public"]
~~~

Explanation: **FROM** selects the base image; **COPY** adds application files; **USER** sets a non-root UID/GID; **CMD** defines the main process. **EXPOSE** is port metadata and **does not publish the port to the host**. In production, inspect and pin the base image digest, apply a rebuild process, and choose an appropriate application/server.

### Step 2 — Build and inspect the image

Run in the directory containing the Dockerfile:

~~~bash
docker build -t devsecops/web-lab:0.1 .
docker image ls devsecops/web-lab
docker image inspect devsecops/web-lab:0.1
~~~

**What to observe:** an image with repository/tag and an image ID. At this point, no application container has been created. The local Image ID and the registry manifest digest are content-related but **are not always the same identifier**.

### Step 3 — Create a container and apply restrictions

~~~bash
docker run -d --name web-lab -p 127.0.0.1:8080:8080 --read-only --cap-drop=ALL --security-opt no-new-privileges --pids-limit 100 --memory 128m --cpus 0.5 devsecops/web-lab:0.1
docker ps
docker logs web-lab
docker exec web-lab id
docker inspect web-lab
~~~

Open **http://127.0.0.1:8080** to view the demo page. You just created **one container** from the image **devsecops/web-lab:0.1**. **docker exec ... id** shows the process UID/GID; **docker inspect** shows the referenced image, runtime settings, resources, and networking.

Explanation of the requested restrictions:

| Option | Meaning |
|---|---|
| **-p 127.0.0.1:8080:8080** | Publishes the port only on the host loopback interface in the lab example |
| **--read-only** | Mounts the container's root filesystem in read-only mode |
| **--cap-drop=ALL** | Drops default Linux capabilities; re-grant only genuinely required privileges if any |
| **--security-opt no-new-privileges** | Prevents processes from gaining additional privileges via mechanisms like setuid |
| **--pids-limit**, **--memory**, **--cpus** | Caps the process count, memory, and CPU of the running instance |

These options supplement kernel/host configuration; they **do not guarantee absolute isolation**. Real applications may need a writable mount for a temp directory or additional evaluated privileges.

### Step 4 — Distinguish container changes from the image

~~~bash
docker image ls devsecops/web-lab
docker ps -a --filter name=web-lab
docker stop web-lab
docker rm web-lab
docker image ls devsecops/web-lab
~~~

After stopping/removing **web-lab**, the image **devsecops/web-lab:0.1** still exists. Running the same image again causes Docker to create a **new container ID**. Changes inside the old container's writable layer do not automatically enter a new image.

### Step 5 — Distribute the image via a registry (optional)

Replace **example-org** with a registry namespace where you have push permissions:

~~~bash
docker tag devsecops/web-lab:0.1 ghcr.io/example-org/web-lab:0.1
docker login ghcr.io
docker push ghcr.io/example-org/web-lab:0.1
docker pull ghcr.io/example-org/web-lab:0.1
docker image inspect ghcr.io/example-org/web-lab:0.1 --format '{{json .RepoDigests}}'
~~~

The registry requires appropriate access permissions; a private image also requires pull credentials on the cluster side. **RepoDigests** usually appears after the image is linked to a registry via pull/push. Record the real digest to deploy using a reference like **ghcr.io/example-org/web-lab@sha256:...**. Never use the example string **example-org** or a fake digest in real workloads.

## 10. Lab B: Kubernetes orchestrates containers

Assume the image from the previous step has been pushed to a registry accessible by the cluster. Create **deployment.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-lab
  template:
    metadata:
      labels:
        app: web-lab
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: ghcr.io/example-org/web-lab:0.1
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
~~~

**Note:** replace the image name with your real path. For environments requiring reproducibility and provenance control, replace the tag reference in the **image** field with the verified **actual digest**. Private images require configuring **imagePullSecrets** or node/workload identity per platform mechanisms. The non-root configuration here matches the lab Dockerfile; applying it blindly to an image that defaults to root may prevent the Pod from starting.

~~~bash
kubectl apply -f deployment.yaml
kubectl get deployments,pods -l app=web-lab
kubectl rollout status deployment/web-lab
kubectl describe deployment web-lab
kubectl logs deployment/web-lab
kubectl port-forward deployment/web-lab 8080:8080
~~~

With the port forwarded, open **http://127.0.0.1:8080**. Press **Ctrl+C** to stop port-forwarding, then clean up the lab with:

~~~bash
kubectl delete -f deployment.yaml
~~~

Observe the division of duties:

| What you requested | Primary responsible component |
|---|---|
| "Need two replicas" | Deployment controller maintains the desired replica count |
| "Place each Pod on a suitable node" | Kubernetes scheduler |
| "Bring the scheduled Pod into operation" | Node's kubelet |
| "Pull the image and launch the container" | Runtime via CRI, along with OCI runtimes and supporting components |
| "Web process actually handles connections" | Containers created by the runtime on the node |
| "Block Pods failing security policy" | **Configured** admission/Pod Security and additional policies |

In this example, the **two Pods** orchestrated by the Deployment normally contain **one container per Pod**. If a process crashes, kubelet/runtime handles restarts according to the Pod restart policy; if a Pod disappears or needs replacement, the controller continues maintaining the desired replica count. Recovery capability depends on actual state and configuration—not every failure is fixed by a restart.

## 11. Who is responsible at each security layer?

In a DevSecOps workflow, placing controls at the right stage helps avoid assuming "the image was scanned so the workload is definitely safe":

| Stage / asset | Typical threats | Required controls and evidence |
|---|---|---|
| **Source and build → image** | Base image contains CVEs, poisoned dependencies, secret leaks in layers | Dependency/secret checks, multi-stage builds where useful, package minimization, non-root defaults, SBOM, scanning, provenance |
| **Image → registry** | Tag hijacked, CI token leaked, forged artifact | Least-privilege push rights, tag protection, registry audit, image signing and signature/digest verification |
| **Registry → cluster** | Pulling wrong image, running unapproved version | Allowed-registry list, digest pinning, admission verifying signatures/provenance, scan policy |
| **Runtime → container** | Root/capability abuse, container escape, kernel exploit | Seccomp, AppArmor/SELinux, non-root, no-new-privileges, read-only filesystem, minimized mounts, node/runtime patching |
| **Orchestrator and Pod** | Privileged Pod, overly broad API permissions, lateral movement | RBAC, Pod Security Admission, admission policies, least-privilege service accounts, NetworkPolicy, resource limits |
| **Running workload** | Anomalous secret access, unexpected shell, unusual outbound connections | Auditing, logs/metrics, runtime behavioral monitoring, alerting, and isolation/investigation procedures |

An **SBOM** is a software inventory aiding impact analysis when new vulnerabilities are disclosed; it does not eliminate vulnerabilities by itself. **Image signatures** help verify artifacts against configured identities and trust policies; signatures do not replace scanning and runtime configuration checks. **Runtime monitoring** detects behavior once processes are executing; it does not replace pre-deployment image provenance checks.

## 12. Quick diagnosis: which layer owns the incident?

Outward failures may all look like "the app isn't running," yet the investigation starting point differs:

| Symptom | Priority layer to inspect | Common causes | Verification steps |
|---|---|---|---|
| **ImagePullBackOff / ErrImagePull** | Image reference, registry, network to registry | Wrong repository/tag/digest; missing pull permissions; DNS/TLS errors; image lacks matching platform | Check Pod events, verify image name/credentials, test pull with appropriate identity |
| **CrashLoopBackOff** | Container / application process | Broken startup command, missing config, process exit, probes triggering restart | Check current and previous logs, exit code, env/mount/probe config |
| **CreateContainerConfigError / CreateContainerError** | Pod configuration, node runtime | Missing Secret/ConfigMap, invalid security context, container creation failure | Inspect Pod events and kubelet/runtime status |
| **Pending due to unschedulable state** | Orchestrator / node resources | Insufficient CPU/RAM, taints, affinity, quotas, policies | Inspect Events and scheduling constraints |
| **Image runs locally but blocked from deploying** | Admission / policy | Disallowed registry, missing signature, security context violates policy | Inspect API/admission error messages and policy definitions |
| **Running with suspicious behavior** | Workload/runtime security | Unexpected shell, sensitive file access, unusual network connections | Inspect runtime alerts, audit logs, network logs; follow incident procedure |

Reference commands for Kubernetes:

~~~bash
kubectl get pods -o wide
kubectl describe pod <ten-pod>
kubectl logs <ten-pod> -c <ten-container>
kubectl logs <ten-pod> -c <ten-container> --previous
kubectl get events --sort-by=.lastTimestamp
~~~

Do not conclude "runtime failure" simply because a Pod is NotReady. Separate **image pull**, **container creation**, **process startup**, **readiness**, **scheduling**, and **policy** using events, status, and logs.

## 13. Common pitfalls to avoid

| Pitfall | Accurate understanding |
|---|---|
| "Build a container and push the container to a registry." | Normally you **build and push an image**; a container is a running instance created from an image. |
| "Changing nothing about a tag guarantees unchanged content." | Tags can be reassigned. To identify exact content, use digests and verify trust. |
| "The image scanned clean so the container cannot be attacked." | Scanners do not catch every bug; runtime still requires isolation, least privilege, secrets, networking, and monitoring. |
| "A container is a small VM with its own kernel." | Linux containers typically share the host kernel; isolation boundaries differ from VMs. |
| "containerd is a tool that replaces Kubernetes to scale Pods." | containerd handles containers on a node; Kubernetes maintains desired state and decides placement. |
| "One Pod always equals one container." | A Pod can contain multiple containers sharing networking/volumes per configuration. |
| "Kubernetes automatically makes images secure." | Security policies must be **designed, enabled, and enforced**, and also depend on the image, runtime, and node. |
| "Secrets in a Dockerfile ENV variable are not in the image." | Secret values during build can leak through metadata/layers/history/cache; use proper secret mechanisms. |

## 14. Self-check scenarios

**Scenario 1.** The same image **catalog-api@sha256:...** runs as three containers across three nodes. Why can they have different logs and IPs?

**Suggested answer:** The digest identifies the image; each container/Pod is an independent running instance with its own identity, network environment, processes, writable filesystem, and logs. Kubernetes assigns nodes and configures networking per cluster setup.

**Scenario 2.** CI scans an image successfully, yet the Pod is rejected for missing **allowPrivilegeEscalation: false**. Where does the issue lie?

**Suggested answer:** Admission/Pod security context at the orchestrator layer. Image scanning does not automatically validate or enforce all runtime Pod configuration requirements.

**Scenario 3.** A development team overwrites tag **1.0** with new content. One node uses a cached copy while another pulls the new version. How do you reduce this risk?

**Suggested answer:** Enforce immutable tags, deploy via verified digests, and maintain clear release/rollout procedures. **imagePullPolicy** does not replace digest pinning.

**Scenario 4.** A Pod is stuck in **ImagePullBackOff**, yet a developer can run the image on a laptop. What do you check first?

**Suggested answer:** Image reference in the Pod, registry, node/Pod pull permissions, DNS/TLS/connectivity to the registry, platform/architecture, and Pod Events. Registry login credentials on a laptop do not automatically transfer to the cluster.

**Scenario 5.** A container runs as root, mounts the host's Docker socket, and is granted privileged mode. Why are image-level restrictions insufficient?

**Suggested answer:** Runtime privileges and host control capabilities can far exceed what the image describes. Unnecessary mounts and privileged mode must be removed, runtime privileges reduced, admission enforced, and nodes protected.

## 15. Takeaways for upcoming DevSecOps lessons

Always ask **"Am I protecting the artifact, the distribution channel, the process, the execution engine, or the orchestration system?"**

- **Image:** *what will run* → software components, provenance, SBOM, and scanning.
- **Registry:** *where artifacts come from, who can distribute them* → auth, permissions, digests, signatures, and auditing.
- **Runtime:** *how the host runs it* → Linux isolation, privilege limits, runtime patching and configuration.
- **Container:** *what the running instance is doing* → processes, privileges, secrets, filesystem, network, and anomaly indicators.
- **Orchestrator:** *who decides where, how many, and under what policies* → scheduler, controllers, RBAC, admission, and workload policies.

These five layers form a continuous security chain. A resilient container system needs controls **before build, at release, before admission, and throughout runtime**, along with sufficient telemetry to verify, detect, and respond when incidents occur.

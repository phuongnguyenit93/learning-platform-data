# What Is a Container and What Problems Does Container Security Solve

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across image design, build, distribution, deployment, and workload operations.  
> **Chapter:** Overview.  
> **Lesson objective:** Understand the nature of containers, identify assets and trust boundaries, explain why containers require a dedicated security strategy, and know how to apply initial defensive measures.

## 1. The problem to solve

Imagine a development team packaging an order-processing API into an image, pushing the image to a registry, and deploying it as multiple Pods on Kubernetes. The service runs reliably, hosts encounter fewer library conflicts, and scaling is fast. Yet several questions remain unanswered:

- What source code and libraries was the image built from? Are there dependencies injected with malware or carrying known vulnerabilities?
- Who has permission to push and overwrite images in the registry? Is the running workload using the exact image that was verified?
- Can a compromised process inside a container read secrets, access the node's filesystem, call the Kubernetes API, or connect to other services?
- When anomalous runtime behavior occurs, who detects, isolates, investigates, and recovers the workload?

**Container security** is the set of principles, configurations, controls, and operational activities aimed at reducing the likelihood of these risks occurring and limiting the impact when one layer of defense fails. It spans **the packaged software, the systems that build and store images, the infrastructure running containers, orchestration mechanisms, access permissions, and runtime monitoring**.

The key takeaway: **packaging an application into a container does not automatically make the application secure**. Containers enable consistent deployment and create certain isolation boundaries; the quality of those boundaries depends on the kernel, runtime, configuration, permissions, and operational practices.

After this lesson, you will be able to:

1. Distinguish between **image**, **container**, **registry**, **runtime**, **host**, and **Pod**.
2. Explain the roles of Linux namespaces, cgroups, and the limitations of container isolation.
3. Map an image's path from source code to a running workload, attaching risks and controls at each stage.
4. Identify dangerous situations such as running with high privileges, embedding secrets into images, using unverified images, mounting the Docker socket, or permitting overly broad networking.
5. Read basic privilege-restricting configurations for containers/Pods and interpret the purpose of each option.
6. Outline the initial response process when a container is suspected of being compromised.

## 2. What is a container actually?

### 2.1. A container is not a lightweight virtual machine

A **container** is one or more processes launched with specific isolation settings and resource limits. On Linux, they still use the **host operating system's kernel**. A container sees an isolated view of processes, networking, filesystem, and certain resources, but it does not own its own kernel.

For example, a single Linux node can run three containers: an API, a worker, and a reverse proxy. Each container has its own process space and filesystem, while system call execution ultimately passes through that node's shared kernel.

Components to distinguish:

| Component | Function | Security considerations |
|---|---|---|
| **Dockerfile/build definition** | Describes how to create an image | Base image, user permissions, build commands, secrets, and copied contents |
| **Image** | Collection of filesystem layers and metadata to launch an application | Dependencies, vulnerabilities, sensitive data, integrity, and provenance |
| **Container** | Running instance of an image with processes and runtime configuration | Linux privileges, syscalls, mounts, networking, resources, secrets |
| **Registry** | Repository for storing and distributing images | Authentication, push/pull authorization, signature verification, tag mutability |
| **Container runtime** | Component that creates and manages containers | Runtime vulnerabilities, isolation configuration, host patching |
| **Host/node** | Operating system and resources that actually run containers | Shared kernel, root privileges, filesystem, machine resources |
| **Pod (Kubernetes)** | Deployment unit containing one or more containers sharing certain resources such as a network namespace | Service account, Pod security, volumes, inter-container communication within the Pod |

An **image** is a content-immutable template when identified by digest; a **container** is a running instance created from that template, adding configuration, a writable layer, and state. One image can spawn multiple containers. A **tag** such as `api:stable` is a reference name that can be reassigned to different content; a **digest** such as `sha256:...` uniquely identifies specific image content.

> **Remember:** Securing source code while ignoring the build pipeline, registry, or runtime configuration still leaves attack paths to the running application.

### 2.2. Linux mechanisms behind isolation

| Mechanism | What does it help do? | What does it **not** guarantee by itself? |
|---|---|---|
| **Namespaces** | Provide an isolated view for processes (PID, mount, network, IPC, UTS; user namespace if enabled) | Does not block all kernel interactions; sharing host namespaces reduces isolation |
| **cgroups** | Track and limit CPU, memory, process count, and supported resources | Does not prove an application is non-malicious; only mitigates certain types of resource exhaustion |
| **Linux capabilities** | Split root's special privileges for finer-grained granting/dropping | Still dangerous if powerful privileges like `CAP_SYS_ADMIN` are granted or `--privileged` is allowed |
| **seccomp** | Filter which system calls a process is allowed to make | Does not replace vulnerability patching or network/filesystem controls |
| **AppArmor/SELinux** | Enforce mandatory access control policies when supported and configured on the host | Ineffective if profiles/policies are not enabled or are overly permissive |
| **User namespaces/rootless** | Map identities inside the container to less privileged identities on the host, or run the daemon without root | Still requires controlling mounts, sockets, kernel, network, and other permissions |

For instance, a process with UID 0 **inside** a container does not automatically have full privileges on the host. However, it still warrants concern: without an appropriate user namespace, if critical host paths are mounted, powerful capabilities are granted, or a kernel/runtime vulnerability exists, the likelihood of escaping the container boundary increases significantly.

A particularly dangerous example is **mounting the Docker socket** (`/var/run/docker.sock`) into a container. If a process can access a Docker daemon running with high privileges, it can instruct the daemon to create new containers and access host resources. Simply changing the application's UID usually does not mitigate the privilege-escalation risk through this socket.

### 2.3. How do containers differ from virtual machines?

| Criterion | Standard Linux Container | Virtual Machine (VM) |
|---|---|---|
| Kernel | Shares the host kernel | Has its own guest kernel |
| Primary isolation unit | Processes and resources managed by the kernel | Guest operating system running on a hypervisor |
| Startup, density | Typically fast, lightweight, many workloads per host | Typically consumes more resources |
| Security boundary | Closely depends on the kernel, runtime, and configuration | Includes an additional hypervisor/guest boundary; still subject to vulnerabilities and misconfigurations |
| Operations | Requires managing images, runtime, orchestrator, policies | Requires managing VM images, guest OS, hypervisor, networking |

One should not assume "VMs are always secure" or "containers are always insecure." The choice depends on the threat model, trust level between workloads, multi-tenancy requirements, and operational capabilities. For low-trust workloads, stronger isolation via dedicated nodes, VMs, or specialized sandboxing solutions may be needed.

## 3. How does a container move from source code to production?

```mermaid
flowchart LR
    A["Source code and dependencies"] --> B["CI / Image build"]
    B --> C["Image scan + SBOM generation"]
    C --> D["Signing / provenance attestation"]
    D --> E["Registry"]
    E --> F["Verification + pre-deploy policy"]
    F --> G["Node / Pod / Container runtime"]
    G --> H["Monitoring + incident response"]
    H -. "Feedback and remediation" .-> A
```

Breakdown of a basic lifecycle:

1. **Design and coding:** choose libraries, base image, application configuration, and secret-retrieval methods.
2. **Build:** the pipeline uses a Dockerfile or equivalent tool to create an image. Here, the build environment, dependencies, sensitive variables, and inputs must be protected.
3. **Verification and evidence generation:** scan for vulnerabilities, detect secrets, generate an **SBOM** (Software Bill of Materials), check configuration, record provenance information, and optionally sign the image.
4. **Distribution:** push the image to a registry with appropriate permissions; manage tags, digests, delete/modify permissions, and retention policies.
5. **Deployment:** Kubernetes or another orchestrator references the image; policies for provenance verification, runtime privileges, networking, volumes, and service accounts are enforced.
6. **Runtime:** the kernel, runtime, and orchestrator run the container; observability systems detect anomalous behavior, provide evidence, and support response.
7. **Maintenance:** when a CVE, misconfiguration, or compromise is discovered, build a new remediated image, redeploy, and investigate the root cause.

This entire flow is the **software supply chain** of a container workload. If one link is compromised, an attacker can deliver an apparently valid image to downstream stages.

## 4. What problems does container security solve?

### 4.1. Risks from the image itself and the software inside

An image may contain:

- Libraries or OS packages with publicly disclosed **CVE vulnerabilities**.
- Malicious dependencies or unintentionally altered base images.
- Unnecessary tools such as shells, compilers, and package managers, expanding the attack surface.
- Private keys, tokens, passwords, `.env` files, or configuration data accidentally copied into a layer.
- Applications with logic flaws, authentication bugs, or vulnerabilities without a CVE yet.

An easily overlooked point: **deleting a secret in a later Dockerfile layer does not ensure the secret disappears from earlier layers**. If a sensitive file was ever `COPY`ed or written into a layer, anyone with the image can recover that data. Keep secrets out of the build context; use dedicated build-time secret mechanisms and runtime secrets when needed.

An **SBOM** helps answer "what components and versions are inside the image?"; a **scanner** helps find known issues within its data and analysis capabilities. An SBOM is not proof of harmlessness; scanners can miss vulnerabilities, produce false positives, or not yet know about a new CVE. Patch tracking and evaluating real-world exploitability context are required.

### 4.2. Risks of image tampering along the distribution path

If the pipeline or registry is compromised, an attacker can push a trojanized image and reassign the `production` tag to that image. New workloads may pull the unintended image without any visible change in the deployment manifest.

Risk-reduction measures include:

- Restricting **who can push, pull, delete, and modify tags**; using least-scoped service accounts.
- Using **digests** to deploy the exact verified content; enforcing tag immutability where appropriate.
- Verifying **image signatures/attestations and trust chains** according to organizational policy.
- Protecting CI/CD runners, tokens, release permissions, and artifact provenance data.
- Establishing allowlist policies for trusted registries/images and retaining change audit logs.

A **digest** solves content identification, while **signatures and provenance** help answer "who/where created this content?" Signing an image does not prove the code is bug-free; it helps prevent trusting artifacts from the wrong source.

### 4.3. Risks from excessive runtime privileges

A compromised application can cause far greater damage if it runs as root, uses `--privileged`, enables `allowPrivilegeEscalation`, mounts sensitive host paths, or has a service account granted overly broad Kubernetes permissions.

Common restriction layers:

- Run with a **non-root UID/GID** and consider user namespaces/rootless mode.
- **Do not enable privileged mode** unless there is a clear justification and a separate review.
- **Drop unused capabilities**, adding back only the specific privileges genuinely required.
- Block **privilege escalation**, apply `seccomp: RuntimeDefault`, and enable MAC mechanisms if supported by the infrastructure.
- Set the root filesystem to **read-only**; grant only minimal temporary writable locations.
- Restrict mount paths, service accounts, RBAC, and networking.
- Configure CPU, memory, and PID limits to reduce the impact of resource exhaustion.

No single configuration flag protects everything. For example, `readOnlyRootFilesystem` prevents writing to the container's root layer, but the application can still write to a mounted writable volume; that access must be controlled separately.

### 4.4. Risks of secret exposure and lateral movement

Applications typically need to retrieve database passwords, API tokens, or authentication keys. When a container is compromised, an attacker can search for secrets in the filesystem, environment variables, volumes, logs, or access secret management systems using the workload's identity.

Measures to combine:

1. **Never embed secrets into images, source code, CI logs, or build commands.**
2. Deliver the right secret to the right workload; prefer secure delivery mechanisms, rotation, and appropriate lifetimes.
3. Avoid automatically mounting the Kubernetes API token into Pods that **do not need** API access (`automountServiceAccountToken: false`).
4. Restrict network egress/ingress so a compromised container cannot easily connect to arbitrary destinations or other internal services.
5. Scope service account permissions to the resources and operations genuinely required.

Secrets placed in environment variables are not automatically safe: they can be exposed through process-reading permissions, crash dumps, logs, or debugging tools. Choose secret injection and revocation mechanisms based on the system's threat model.

### 4.5. Risks that only appear at runtime

An image can pass a scanner and the application can still be exploited via endpoints, runtime libraries, user behavior, or network configurations. Therefore, you also need to:

- Monitor for **unexpected processes**, anomalous spawned shells, suspicious system calls, or attempts to write to sensitive paths.
- Detect connections to unexpected domains/IPs, internal network scanning, or Kubernetes API access inconsistent with the application's function.
- Monitor file modifications, secret access, CPU/memory/PID usage, and abnormal errors.
- Generate contextual alerts (which workload, what image digest, which node, which identity) paired with a response workflow.

**Pre-deploy scanning** and **runtime monitoring** address different classes of risk; both are necessary.

## 5. Thinking in terms of assets, adversaries, and trust boundaries

Before choosing tools, ask three questions:

- **What needs protection?** Customer data, tokens, signing keys, release artifacts, CI/CD accounts, registries, the Kubernetes API, nodes, and internal services.
- **Who or what can cause harm?** Poisoned dependencies, leaked registry credentials, users exploiting APIs, compromised internal workloads, or staff making accidental misconfigurations.
- **Where do trust levels transition?** Internet → API; external source → build; build → registry; registry → cluster; container → host; workload → API server; Pod → database.

Example with the order API:

```mermaid
flowchart TD
    U["Internet user"] -->|HTTPS| API["Order API Pod"]
    API -->|Application identity + network| DB[("Order database")]
    CI["CI/CD"] --> REG["Internal registry"]
    REG -->|Pull by digest| API
    API -. "Runs on" .-> NODE["Linux node / shared kernel"]
    API -. "Token if granted" .-> K8S["Kubernetes API"]
```

Suppose there is a remote code execution (RCE) vulnerability in the API. To analyze the **impact**, do not stop at "the container was hacked." Trace the next steps:

| Transition point | Analysis question | Critical control |
|---|---|---|
| Internet → application | What functions can the attacker invoke? | Authentication, input validation, application patching, rate limiting |
| Application → process/container | What UID and capabilities does the process run with? | Non-root, seccomp, drop capabilities, block privilege escalation |
| Container → filesystem/mounts | Are sensitive files or volumes readable/writable? | Read-only rootfs, minimal volumes, scoped secrets |
| Container → network | Can it reach the DB, metadata service, or other networks? | NetworkPolicy, firewall/egress policy, per-service authentication |
| Pod → Kubernetes API | Is the token auto-mounted? What does RBAC allow? | Disable auto-mount when unused, least-privilege RBAC |
| Container → host | Are there `hostPath` mounts, host namespaces, sockets, or high privileges? | Restrict mounts/privileged mode, patch kernel/runtime, isolate nodes |

The takeaway from this model: **assume the application layer will occasionally be breached**, and design so an incident is hard to spread to data, other Pods, and the host.

## 6. Defense layers across the DevSecOps lifecycle

### 6.1. Before and during build: reducing input risks

- Choose base images with clear provenance, active maintenance, and minimal unnecessary components.
- Use **multi-stage builds** to keep compilers, debugging tools, and build dependencies out of the final image.
- Review dependencies, lockfiles, Dockerfiles, and the build context (e.g., `.dockerignore`).
- Run secret scanning, SCA/dependency scanning, image vulnerability scanning, and SBOM generation in CI.
- Favor reproducible builds where feasible, record build provenance, and pin critical inputs.
- Manage build tokens/secrets via the pipeline/build engine's secret mechanism; avoid passing them via `ARG`/`ENV` when leakage is a risk.
- Deliver fixes in a **new image** and re-verify; do not treat manual edits inside a running container as a release method.

Illustration of a Dockerfile for a small Go application with entrypoint `./cmd/api`:

```dockerfile
# Illustrative; in real projects select a supported version and
# pin the base image using a digest verified in CI.
FROM golang:1.25-alpine AS builder
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api

# Runtime image does not contain the Go toolchain.
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /out/api /api
USER 65532:65532
ENTRYPOINT ["/api"]
```

This design limits the attack surface: the toolchain stays in the build stage, the process runs as non-root, and the final image contains few extra tools. **You cannot conclude an image is secure** from the Dockerfile alone: components must still be scanned, and application code, provenance, and runtime configuration must be checked. Replace the `golang:1.25-alpine` tag and runtime image with digests verified at release time; this example intentionally avoids fabricating a SHA-256 value.

### 6.2. During storage and distribution: keeping the right artifact

Minimum requirements for a production registry typically include:

- Strong authentication and separated authorization for build/push, deploy/pull, and admin accounts.
- Encrypted connections, audit logs, and credential rotation and revocation mechanisms.
- Image retention policies, deletion controls, and artifact/tag immutability mechanisms where appropriate.
- Scanning on push and re-scanning when new vulnerability data arrives.
- Pushing **SBOMs**, signatures, and provenance linked to the exact digest; verifying before execution per policy.

For example, the reference `registry.example.com/team/api@sha256:<digest>` identifies an image by content. The string `<digest>` is only a placeholder and **not a valid value to run**; replace it with the real digest provided by your build tool or registry.

### 6.3. At deployment: enforcing policy before the Pod runs

In Kubernetes, consider combining:

- **Pod Security Standards** (`Baseline` or `Restricted` depending on workload), enforced via Pod Security Admission and/or a compatible policy engine.
- `securityContext`: non-root UID, seccomp, drop capabilities, disallow privilege escalation, read-only root filesystem.
- **RBAC** and least-privilege service accounts; disable automatic token mounting when not calling the Kubernetes API.
- **NetworkPolicy** for ingress/egress and workload segmentation; confirm the CNI actually enforces policies.
- Image verification rules covering allowed registries, digests, signatures/provenance, and workload security requirements.
- Appropriate quotas, resource requests/limits, and node configurations.

Note: **Pod Security Admission does not replace RBAC, NetworkPolicy, signature verification, or node controls.** Setting `restricted` only closes a specific set of risks.

### 6.4. At runtime: controlling behavior and response capability

Operations teams need sufficient data to correlate an event with **namespace, Pod, container, image digest, node, service account, timestamp, and recent deployment changes**. Signals worth watching include unexpected shell launches in an API-only workload, writes to system paths, dangerous privilege requests, new outbound connections, or unusual secret access.

Alerts should be paired with investigation and response procedures. Avoid enabling excessive rules only to leave alerts unaddressed; tune alerts to valid workload behavior and assign clear ownership.

### 6.5. Summary table: where, what to do, how to verify?

| Stage | Representative risks | Controls | Evidence to retain |
|---|---|---|---|
| Design | Bloated image, app needlessly requiring root | Minimal image, least privilege, threat model | Dockerfile, design decisions |
| Build | Vulnerable libraries, secret in layer, compromised CI | SCA, image scan, secret scan, hardened build | Scan results, CI logs, SBOM |
| Distribution | Tag swap, unauthorized push | Registry RBAC, digest, signing and verification | Digest, signature, audit |
| Deploy | Privileged Pod, unnecessary token/volumes | Pod security, policy, RBAC, NetworkPolicy | Manifest, policy decision, admission log |
| Runtime | RCE, kernel exploit, lateral movement | Seccomp, privilege limits, host updates, monitoring | Events, metrics, logs, node state |
| Incident | Evidence loss, continued credential abuse | Isolation, evidence preservation, secret rotation, rebuild | Timeline, IOCs, remediation and postmortem |

## 7. Example: restricting privileges for a Kubernetes Pod

The example below illustrates multiple basic control layers for an API that only listens on port 8080 and may need a temporary `/tmp` directory.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-api
  namespace: demo-secure
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Replace <digest> with the actual sha256 of a verified image.
      image: registry.example.com/team/api@sha256:<digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: temporary
          mountPath: /tmp
  volumes:
    - name: temporary
      emptyDir:
        sizeLimit: 64Mi
```

**Meaning of each field group:**

- `runAsNonRoot`, `runAsUser`, `runAsGroup`: the application process uses a specific non-root UID/GID; the image and file permissions must be compatible.
- `seccompProfile: RuntimeDefault`: uses the runtime's default system call filter; the application must be tested to identify whether any legitimate syscall is blocked.
- `allowPrivilegeEscalation: false`: restricts the process from gaining higher privileges via common mechanisms.
- `capabilities.drop: ["ALL"]`: removes default additional capabilities, adding back a specific privilege only if truly necessary.
- `readOnlyRootFilesystem: true`: reduces writable areas on the image's filesystem; the application only has the illustrated temporary writable area at `/tmp`.
- `automountServiceAccountToken: false`: prevents automatically mounting the Kubernetes API token when the API does not need to interact with the control plane.
- `requests`/`limits`: manage and bound resources, helping reduce impact on the node; not a complete security boundary.
- Image by **digest**: pins the deployed artifact; add provenance/signature verification if required by the trust model.

This is an **illustrative template** and cannot be copied verbatim for every application. You must create the namespace, substitute a valid image/digest, verify port binding, file writes, DNS, logging, and run functional tests. Some apps need other volumes; if granting more, grant only the exact paths and permissions needed.

To illustrate that networking is a separate layer of defense, a default-deny NetworkPolicy in a namespace can be written as:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: demo-secure
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy selects all Pods in the namespace and declares ingress/egress isolation. Afterward, you must **add rules for legitimate traffic**, including DNS if the workload needs domain name resolution. A NetworkPolicy only takes actual effect when the cluster's network solution/CNI supports and enforces it. Network policies do not replace application-level authentication.

## 8. Thought exercises and security checks

### 8.1. Scenario A: "The container passed CVE scanning with a green result"

The development team insists it is ready to deploy because the scanner found no high-severity vulnerabilities. However, the image still runs as root, can access the database secret, and the Pod uses a service account with permission to read Secrets across all namespaces.

**How to analyze:**

1. Scan results are useful for **known** vulnerabilities within the scanner's scope; they do not verify that runtime configuration or business logic are safe.
2. Subsequent risks come from **Pod privileges** and Kubernetes identity, even when the image has no scanner-reported CVEs.
3. Require non-root execution, review capabilities, disable the token if unnecessary or narrow RBAC, and restrict network and secret read permissions.
4. After adjustments, verify application behavior and confirm disallowed access is blocked as designed.

**Lesson takeaway:** "No reported CVEs" is different from "no significant attack paths remain."

### 8.2. Scenario B: "We deleted the password from the Dockerfile"

A Dockerfile initially copies `.env` into the image. In a later `RUN` instruction, the author deletes the file before pushing. The password may still exist in the earlier layer or have been printed in build logs.

**Proper handling:** revoke and rotate the exposed password; remove the secret from source/build context and build history; fix `.dockerignore`, use build/runtime secrets properly; release a new image and re-verify. Simply deleting the file in a subsequent layer is not enough.

### 8.3. Scenario C: "The image tag matches the approved version"

A deployment uses `registry.example.com/team/api:prod`. After approval, a compromised CI account pushes new content to the same tag. The manifest does not change, yet newly launched Pods can pull a different image.

**Mitigation:** deploy using the **digest of the approved image**; set least-privilege registry permissions and protect CI accounts; sign/verify artifact provenance if a process exists; record the digest at deployment and compare it against the scanned artifact.

### 8.4. Scenario D: "The Pod suffered RCE, but the service is still running"

An API suffers remote code execution. Runtime tooling detects an unusual shell process, outbound connections, and attempts to read a token.

Priority response steps:

1. **Determine scope:** namespace, Pod, node, image digest, timestamp, identity, and related services.
2. **Prevent spread:** isolate network flows/workloads per procedure, restrict credentials, pause rollouts if needed; avoid destroying evidence before proper collection.
3. **Preserve evidence:** capture logs, events, deployment metadata, network telemetry, and indicators of compromise; store sensitive data in an access-restricted area.
4. **Remediate impact:** identify potentially exposed secrets/tokens and rotate them; inspect affected Pods, nodes, and resources.
5. **Fix the root cause:** patch the RCE flaw, build a new trusted image, re-check policies, and redeploy a replacement from a clean source.
6. **Postmortem:** build a timeline, update detections, tests, and guardrails to prevent recurrence.

**Do not treat deleting the Pod as the entire incident response process:** traces, stolen credentials, and root causes in source/pipelines may still persist.

## 9. Starter checklist for a workload

Use the table below during an initial review. Actual priority depends on data sensitivity, network exposure, exploitability, and impact if compromised.

| Review question | Sign of meeting a baseline |
|---|---|
| Where does the image come from? | Clear source, owner, version/digest, and update process |
| Do we know what components are inside? | SBOM, periodic scanning, and an alert triage mechanism |
| Are secrets exposed during build/in the image? | No secrets in Dockerfile, layers, repo, or logs; secure secret delivery mechanism in place |
| How is the registry protected? | Push/pull authorization, audit logs; deployed artifacts are verified |
| What privileges does the process use? | Non-root where feasible, capabilities dropped, no unnecessary privileged mode |
| Where can it write? | Read-only rootfs where feasible, clearly scoped writable volumes |
| What Kubernetes tokens/permissions does the Pod have? | Auto-mount disabled if unused; least-privilege RBAC |
| What network flows are allowed? | Only required ingress/egress; policies enforced by the CNI |
| Are the host and runtime maintained? | Security updates, baselines, and workload separation by trust level |
| Do we know when behavior changes? | Logs/telemetry, tuned alerts, and an on-call responder |
| Is there an incident plan? | Ability to isolate, preserve evidence, rotate secrets, and rebuild from a clean source |

An easy-to-remember prioritization is: **eliminate obvious attack paths first**, then **reduce privileges to limit blast radius**, next **protect artifact integrity**, and **establish detection and response capabilities**. This is an iterative process across the development lifecycle, not a single check before release.

## 10. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Being inside a container means total isolation from the host." | Linux containers share the host kernel and can be affected by privileges/mounts/runtime. |
| "A small image is definitely secure." | Small images usually reduce the attack surface but can still contain application vulnerabilities or secrets. |
| "Running non-root is enough." | Capabilities, sockets, mounts, networking, tokens, kernel, and application code must still be controlled. |
| "Having an SBOM means CVEs are handled." | An SBOM is an inventory of components; scanners, assessment, patching, and monitoring are still needed. |
| "Signing an image means it has no malware." | A signature verifies the signing entity/trust chain; it does not replace content evaluation. |
| "A tag named `prod` always refers to the same image." | Tags can be repointed; digests identify specific content. |
| "Using `restricted` protects the entire cluster." | RBAC, networking, nodes, registry, runtime monitoring, and incident response are still required. |
| "Deleting a compromised Pod ends the incident." | Exposed credentials, affected nodes, code vulnerabilities, and evidence requiring preservation may remain. |

## 11. Self-check questions

**Question 1.** Why can two different containers on the same Linux node still affect each other?  
**Suggested answer:** They share the kernel and may share networking, volumes, resource limits, or privileges depending on configuration. Isolation relies on multiple kernel/runtime mechanisms rather than being absolute.

**Question 2.** What question can an SBOM answer? What questions does it not answer on its own?  
**Suggested answer:** An SBOM helps list components and versions/dependencies. It does not prove the application has no vulnerabilities, that the image was built from a trusted source, or that the running container is secure.

**Question 3.** Why should images be referenced by digest at deployment time?  
**Suggested answer:** A digest binds the reference to specific content, reducing the risk that a tag is shifted to another artifact between verification and deployment. Provenance and registry permissions still need verification.

**Question 4.** If an application does not call the Kubernetes API, what should be done with the service account token?  
**Suggested answer:** Avoid auto-mounting the token, for instance via `automountServiceAccountToken: false`, and review RBAC to reduce the risk of credential abuse.

**Question 5.** Why is runtime monitoring still needed after scanning images in CI?  
**Suggested answer:** Scanning primarily inspects components/vulnerabilities and policies at check time; runtime behavior, application exploits, privileges, network connections, and actual anomalies must be monitored separately.

## 12. Key terminology

- **OCI (Open Container Initiative):** Open specifications for image formats, runtimes, and artifact distribution in the container ecosystem.
- **Image digest:** Content hash used to reference an exact artifact, typically formatted as `sha256:...`.
- **SBOM:** Software Bill of Materials; supports dependency traceability and impact scoping when vulnerabilities arise.
- **CVE:** Identifier for a disclosed vulnerability; having a CVE does not mean every environment is exploitable, and having no reported CVEs does not mean total safety.
- **Least privilege:** Granting only the permissions, resources, and connections genuinely needed for a task.
- **Supply-chain security:** Protecting inputs, tools, processes, people, and artifacts from source to deployment.
- **Admission policy:** Policy that evaluates and can reject workloads that fail requirements before acceptance into a cluster.
- **Runtime security:** Controlling and observing containers while running, detecting and responding to harmful behavior.
- **Defense in depth:** Multiple relatively independent defensive layers so that if one layer is bypassed, the impact remains bounded.

## 13. Connecting to upcoming lessons

A secure container workload must continuously answer four questions:

1. **What are we running?** Which image, which source, which SBOM, what vulnerabilities?
2. **Where did it come from and has it been altered?** Who built, signed, pushed, and approved it; are the digest and provenance verified?
3. **What is it allowed to do?** How are UID, capabilities, syscalls, secrets, service accounts, networking, volumes, and resources restricted?
4. **How do we know and what do we do if it is compromised?** How do monitoring data, alerts, impact scoping, isolation, evidence preservation, credential rotation, and clean-source recovery work?

Deeper lessons will examine image design techniques, vulnerability scanning and SBOMs, registry protection, Linux privilege restriction, secret management, Pod/Kubernetes policies, runtime monitoring, and incident response. The most important starting point is understanding that **a container is a conditionally isolated process on shared infrastructure**, so security must span **the entire lifecycle** rather than appearing only at the image scan step.

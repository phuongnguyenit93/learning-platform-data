# Container Security: Protecting and Verifying Security Throughout the Container Lifecycle

**Container security** is the set of measures that protect source code, images, registries, container execution platforms, deployment configurations, resources, identities, networks, and data throughout the lifecycle of a containerized workload. Containers support environment consistency and rapid deployment, while simultaneously introducing attack paths through images, dependencies, process privileges, container runtimes, orchestration systems, and the software supply chain.

In the **SECURITY_SECURITY_ASSURANCE** module, this content belongs to the **Platform assurance** chapter. The goal does not stop at listing best practices. Learners must know how to **evaluate with evidence** that security objectives are met: identifying risks, translating them into requirements and controls, testing actual behavior, preserving evidence for audits, handling findings, and continuously re-evaluating as workloads change.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain containers, images, registries, container runtimes, and orchestrators; distinguish container boundaries from virtual machine boundaries.
2. Identify risks across the build, distribution, deployment, and operation stages of containers.
3. Design security baselines for images, identities, privileges, filesystems, networking, secrets, and Kubernetes workloads.
4. Determine appropriate audit evidence for each control, including both configuration checks and effectiveness tests.
5. Distinguish detected vulnerabilities from exploitable risk in deployment context; execute remediation and re-verification workflows.
6. Build continuous assurance mechanisms from CI/CD to production, including exception governance and coverage measurement.

## 2. The Container Model and Security Boundaries

A **container image** is a content bundle in a format understood by a runtime, typically consisting of filesystem layers, startup configuration, and metadata. When running an image, the container runtime initializes processes within isolation mechanisms supported by the operating system.

On Linux, key mechanisms include:

- **Namespaces:** isolate a process's view of PIDs, networking, mounts, IPC, hostnames, and user IDs depending on configuration.
- **cgroups:** control and meter resource usage such as CPU, memory, and process counts.
- **Capabilities:** partition portions of superuser privileges into smaller units.
- **Seccomp and Linux Security Modules (LSM):** restrict syscalls or sensitive operations; examples include AppArmor and SELinux.
- **Container runtime:** the component that creates and manages container processes, such as `containerd` paired with an OCI runtime.
- **Orchestrator:** an orchestration platform, such as Kubernetes, managing workload scheduling, policies, identities, networking, and desired state.

Fundamentally, containers typically **share the host kernel**. Container isolation differs from virtual machines, which run their own kernels. Container boundaries can be affected by kernel/runtime bugs, overly privileged configurations, or host resource mounts. Therefore, containers should not be treated as an absolute security boundary.

~~~mermaid
flowchart TB
    DEV["Source code and dependencies"] --> CI["CI/CD: build, test, scan"]
    CI --> IMG["Image + SBOM + provenance/signature"]
    IMG --> REG["Trusted registry"]
    REG --> ADM["Admission policy at deployment"]
    ADM --> POD["Pod / container workload"]
    POD --> CRI["Container runtime"]
    CRI --> NODE["Kernel + host OS + node"]
    POD --> NET["Service, NetworkPolicy, egress"]
    POD --> ID["Service account / workload identity"]
    POD --> OBS["Logs, audit, runtime detection"]
    OBS --> EV["Evidence and findings"]
~~~

**Assurance scope** must cover the links between these blocks. An image that scans clean at build time can still become insecure if the Pod runs privileged, mounts the Docker socket, uses an overly permissive token, or lacks network flow controls.

### 2.1. Distinguishing Commonly Confused Concepts

| Concept | Meaning | Assurance Question |
|---|---|---|
| **Image** | Immutable artifact by digest, with layers and startup config | Can we pinpoint the exact deployed image contents and build origin? |
| **Container** | A running instance from an image with specific runtime settings | Under which UID does the process run, and what privileges, mounts, and limits apply? |
| **Registry** | System storing and distributing images | Who can push/pull, and are authenticity checks and retention enforced? |
| **Node/host** | Machine running the container runtime and kernel | How is the host hardened, patched, monitored, and privilege-isolated? |
| **Pod** | Kubernetes deployment unit, potentially containing multiple containers sharing some resources | How do containers inside the Pod affect one another? |
| **Kubernetes Namespace** | Logical scope for resources, RBAC, and policies | Are appropriate permissions, quotas, and NetworkPolicies in place? |
| **Cluster** | Set of control plane, nodes, and administrative components | How are privileged admin, admission, auditing, and isolation protected? |

**Note:** Kubernetes namespaces aid organization and policy scoping; a namespace itself does not create an isolation boundary equivalent to a virtual machine or separate cluster. For tenants with differing trust levels, additionally evaluate node, identity, and network boundaries, and consider dedicated clusters/VMs.

## 3. Threat Model for Containers

Threat modeling must identify assets, actors, entry points, trust boundaries, and consequences. High-value assets include production images, registry accounts, build pipelines, signing keys, nodes, workload identities, secrets, sensitive data, and security observability systems.

### 3.1. Typical Attack Paths

| Entry Point / Risk Source | Scenario | Potential Impact |
|---|---|---|
| Dependencies, base images | Malicious package or image introduced during build | Arbitrary code execution, secret theft, distributing malicious images |
| Registry / pipeline | Compromised push token or repointed tag | Introducing unapproved artifacts into production |
| Vulnerable workload | Exploited API inside an over-privileged container | Reading data, stealing workload identity, reaching host or other services |
| Privileged, `hostPath`, socket | Container accesses devices, host filesystem, or privileged runtime API | Expanding compromise to the host and other containers |
| Over-privileged service account | Pod token allows listing secrets or modifying other workloads | Lateral movement and control over cluster resources |
| Overly open network | Compromised Pod reaches arbitrary internal services or Internet | Data access and exfiltration |
| Secrets and logs | Credentials embedded in images, env vars, build output, or logs | Secret exposure and privilege reuse |
| Unmonitored runtime/host | Anomalous processes, shells, or connections go undetected | Persistent access, difficult investigation |

Prioritization must account for **real-world exploitability and impact**, including: whether the service is publicly exposed; privilege level; data sensitivity; availability of mitigations; public exploits; component reachability; and blast radius. Remediation decisions should not rest solely on a CVSS score.

### 3.2. Critical Trust Boundaries

1. **Developer → build system:** code, dependencies, and build secrets enter the pipeline.
2. **Build system → registry:** artifacts are published with metadata, digests, and provenance attestations.
3. **Registry → cluster:** images are allowed or blocked according to deployment policy.
4. **Workload → node:** processes interact with syscalls, filesystems, sockets, devices, and host resources.
5. **Workload → workload/API:** identities and network policies constrain communication.
6. **Platform → evidence store:** logs and evidence are shipped to storage with appropriate access controls, retention, and integrity.

One control usually does not protect every boundary. For example, an image signature helps verify an artifact against a trust policy, but does not prove the image is free of vulnerabilities or that the container runs with least privilege.

## 4. Protecting the Image Supply Chain

### 4.1. Choosing a Base Image

Use base images from approved sources that fit the purpose and have a patch maintenance mechanism. Removing unnecessary tools from runtime images reduces attack surface, yet **a small image is not automatically secure**: vulnerabilities can still reside in libraries, runtimes, or the application.

Points to check:

- Image source, publisher, release channel, and update policy are clear.
- OS/runtime version remains supported.
- Direct and transitive dependencies are managed, including build-time dependencies.
- An image rebuild schedule exists when base images or libraries receive patches.
- Ability to prove which exact artifact production is running.

### 4.2. Digests, Tags, and Immutability

A **tag** such as an application version or `latest` is a reference name that can be reassigned depending on registry configuration. A **digest** identifies the contents of a specific artifact manifest. Deploying by digest specifies the exact requested image, yet you must still verify **who built that image, from what origin, and whether it is approved for deployment**.

For production environments, you can require:

1. CI builds the image and records its digest.
2. Scanners check vulnerabilities, secrets, and build configuration.
3. The pipeline generates an SBOM and provenance/attestation; if signing is used, signs the artifact with a verified identity.
4. Policy at admission or an equivalent gate accepts only artifacts meeting organizational requirements.
5. Systems record the lineage digest → commit → build run → deploy → environment.

**Important limitations:** a digest alone does not prove a trustworthy creator; a signature alone does not prove secure code; and a single clean scan does not reflect vulnerabilities disclosed later.

### 4.3. SBOM, Vulnerabilities, and Triage

A **Software Bill of Materials (SBOM)** describes the software components inside an artifact as observed by tooling. It aids impact investigation when a dependency develops a vulnerability. However, SBOMs can miss components, particularly statically packaged binaries or software downloaded at runtime. Evaluate data quality and the scope of SBOM generation sources.

An appropriate vulnerability management process:

- Scan at build time, upon pushing to the registry, and periodically for running images.
- Distinguish an **image finding** from **workload exploitability**; evaluate reachability and mitigating configurations.
- Define risk-based remediation deadlines, owners, and fix paths: update dependencies, base images, or adjust architecture.
- Rebuild, sign, and redeploy a new artifact; avoid relying on patching running containers in place.
- Confirm production has rolled over to the new digest and no replicas remain on the old digest within remediation scope.

### 4.4. Secrets During the Build Process

Never embed passwords, private keys, tokens, or secret-bearing config files in Dockerfiles, build commands, image layers, or intermediate artifacts. Deleting a secret in a later layer after `COPY` in an earlier layer typically **does not remove** the secret from image history.

If a build requires access to private systems, use the build system's ephemeral secret injection mechanism, revoke after use, and restrict logging. Alongside image scanning, scan repositories and pipeline outputs for credential leaks.

### 4.5. Example Dockerfile for a Java Service

~~~dockerfile
# Illustrative example: base image configuration must be pinned/verified
# by digest in production pipelines.
FROM eclipse-temurin:21-jdk AS builder
WORKDIR /source

COPY gradlew settings.gradle build.gradle ./
COPY gradle ./gradle
RUN chmod +x ./gradlew
COPY src ./src
RUN ./gradlew --no-daemon clean bootJar

FROM eclipse-temurin:21-jre
WORKDIR /app

# Assumes the build produces a single appropriate JAR file.
COPY --from=builder --chown=10001:10001 \
    /source/build/libs/*.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This example demonstrates a **multi-stage build** to exclude build tools from the runtime image and **USER 10001** so the process runs under a non-root UID. This is an illustrative template; verify the Gradle project, tag/digest, writable directory permissions, Java runtime, and actual application behavior before production use.

Additional deployment configuration is needed to set a read-only root filesystem, restrict Linux capabilities, seccomp, resources, and networking. A Dockerfile alone cannot enforce all runtime controls.

## 5. Protecting Registries and Distribution Channels

The registry is a critical supply-chain component. If an attacker can push or swap artifacts, post-build checks can be bypassed unless admission re-verifies them.

Common governance requirements:

- Separate push and pull permissions; CI uses dedicated narrow-scoped identities and short-lived tokens where possible.
- Protect registry admin accounts with strong authentication, audit logs, and approval workflows.
- Enforce artifact/tag immutability on controlled repositories; manage retention and garbage collection safely.
- Separate production registries/repositories from testing areas by risk level.
- Never store secrets as images or build artifacts; scan images and metadata before publishing.
- Verify image provenance and allowed signer/issuer/identity policies at deployment time.
- Maintain records of which images were pulled/deployed where, retaining evidence per audit period.

For containers running on nodes, examine how **image pull credentials** are provisioned. Do not distribute a single registry token with write permissions across all nodes or workloads. Networking and TLS must protect transport; trust stores must be managed.

## 6. Hardening Containers at Runtime

The **principle of least privilege** means each process receives only the permissions and resources needed to perform its approved function. For containers, this principle applies across multiple layers.

### 6.1. Process Identity

- Run applications under a non-root UID/GID whenever possible.
- Do not run privileged unless the workload has a specifically approved requirement.
- Restrict process privilege-escalation mechanisms, such as setting Kubernetes `allowPrivilegeEscalation: false` when compatible.
- Consider user namespaces/rootless containers on supported platforms; evaluate host permissions and operational constraints.
- Do not equate **non-zero USER inside a container** with **rootless runtime/daemon on the host**; these are two distinct protection layers.

### 6.2. Capabilities, Syscalls, and MAC

- Drop unnecessary Linux capabilities; for many web services, start by dropping all capabilities and adding back only verified needs.
- Use an appropriate seccomp profile to reduce syscall surface; `RuntimeDefault` in Kubernetes is typically a good starting point if compatible.
- Where supported by the platform, add AppArmor or SELinux policies and verify they are genuinely enabled/enforced on nodes.
- Avoid `hostPID`, `hostIPC`, `hostNetwork`, `hostPath`, device access, or runtime sockets without controlled justification.

**No single security flag suffices as a complete boundary.** A workload running as a non-zero UID can still read secrets illicitly if its ServiceAccount is over-privileged; seccomp does not replace RBAC or network isolation.

### 6.3. Filesystem and Mounts

Use a **read-only root filesystem** whenever the application permits; mount writable volumes only where writing is genuinely required. Separate business data from images and govern persistent volume lifecycles per data-security requirements.

Restrict dangerous mounts:

| Mount / Resource Type | Risk | Control Direction |
|---|---|---|
| Host filesystem / `hostPath` | Container reads or modifies host data, accesses sockets, or configs | Deny by default; permit only explicit paths/capabilities via policy and review |
| Docker/container runtime socket | Can control runtime to spawn broad-privilege containers on the host | Never mount into normal workloads; use isolated, low-privilege build services |
| Shared writable volume | Other containers may read/write data beyond scope | Enforce permissions, isolate volumes, and verify identity/permissions |
| Secret volume | Credential exposure if mounted too broadly or logged | Mount only to intended workloads, limit read perms, rotate, and monitor usage |
| Writable root filesystem | Easy to write unwanted files or persist malware in writable layer | Switch to read-only and provision dedicated volumes for writable directories |

### 6.4. Resource Limits

CPU/memory requests and limits, PID limits, ephemeral storage, namespace quotas, and Pod priorities mitigate the impact of workloads consuming excessive resources.

These limits **reduce resource-exhaustion risk** but do not guarantee protection against all forms of denial of service. Test with realistic traffic/loads and low-memory scenarios; configure appropriate retry, restart, and eviction behavior.

## 7. Kubernetes Workload Security

Kubernetes distributes permissions and policies across multiple layers: API server, admission, RBAC, ServiceAccounts, namespaces, Pods, nodes, networking, and controllers. Assurance must distinguish **declared configuration** from **effective configuration** on workloads.

### 7.1. Pod Security Standards and Admission

Kubernetes defines **Privileged**, **Baseline**, and **Restricted** levels in Pod Security Standards (PSS). Pod Security Admission evaluates namespaces under `enforce`, `audit`, and `warn` modes. **Restricted** serves as a strong baseline for standard application workloads, provided compatibility is tested and exceptions are governed.

Limitations:

- PSS/Pod Security Admission focuses on Pod security fields and does not replace image scanning, signature verification, NetworkPolicy, RBAC, or secret governance.
- Namespace labels express policy intent, yet assurance must verify admission is active, check workload exemptions, and confirm actual enforcement.
- Some system components need elevated privileges; approve scope, isolation, and monitoring rather than disabling all controls.

### 7.2. Example Hardened Workload Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Illustrative placeholder: replace with real SHA-256 image digest.
          image: registry.example.com/payments/api@sha256:REPLACE_WITH_REAL_DIGEST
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
              memory: "512Mi"
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
            sizeLimit: "64Mi"
~~~

This manifest is a **control-illustration example**, not a complete deployment configuration. Replace the digest with a real digest, and confirm namespace, image, write paths, ports, probes, network needs, secrets, and ServiceAccount for the application. If a workload genuinely needs to call the Kubernetes API, simply disabling the token is not the answer: design a dedicated ServiceAccount with appropriate permissions and document the justification.

**Key field breakdown:**

| Field | Purpose | What Must Be Verified |
|---|---|---|
| `runAsNonRoot`, `runAsUser` | Avoid running main process as root UID | Container actually runs under expected UID/GID; init and sidecar containers also comply |
| `allowPrivilegeEscalation: false` | Reduce privilege escalation via certain runtime mechanisms | Value effective across all in-scope containers; no privileged paths |
| `capabilities.drop: ALL` | Strip default Linux capabilities | App still runs, adding back only approved capabilities if needed |
| `seccompProfile: RuntimeDefault` | Use runtime's default seccomp profile | Node/runtime supports it and workload has no unauthorized exceptions |
| `readOnlyRootFilesystem` | Restrict writes to container root filesystem | App uses authorized writable volumes; no risky host mounts |
| `automountServiceAccountToken: false` | Prevent auto-mounting tokens when workload does not need Kubernetes API | No extra API tokens/credentials granted or injected via another path |
| `resources` | Bound CPU and memory usage | Limits match real load; cgroup enforcement and OOM behavior understood |
| Image by digest | Deploy exact reviewed artifact | Running digest matches build output and signature/provenance conditions |

### 7.3. RBAC, ServiceAccounts, and Workload Identity

Do not grant `cluster-admin` to standard applications. Design principles:

1. Each workload or group with identical permission needs uses a dedicated ServiceAccount.
2. Grant only required Kubernetes API verbs and resources; avoid wildcards whenever possible.
3. Prefer namespace-scoped `Role` and `RoleBinding` when sufficient; carefully review `ClusterRoleBinding` due to its cluster-wide scope.
4. Use platform-supported workload identity/federation for cloud services; avoid embedding static keys in images or configs.
5. Monitor token creation, permission bindings, and identity changes; test both allowed and denied permission scenarios.

A compromised Pod can exercise any API permissions tied to its identity regardless of container UID. Hence, **runtime protection must accompany identity protection**.

### 7.4. Networking and Egress

Kubernetes `NetworkPolicy` expresses policy at the Pod/network layer, subject to CNI plugin implementation. **NetworkPolicy only takes effect if the network layer enforces it.** It also does not replace external cluster firewalls, gateways, service access policies, or application security.

Example narrowly scoped egress policy illustrating an app Pod connecting only to backend Pods in the same namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-api-egress
  namespace: payments-prod
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: payments-db-proxy
      ports:
        - protocol: TCP
          port: 5432
~~~

The policy above covers only **egress** and is illustrative; add ingress, DNS, health checks, or auxiliary flows if required in practice. Assessment must examine all policies selecting a Pod and their additive allow semantics, as well as how the CNI enforces them. A single rule is insufficient to conclude all traffic is constrained.

For workloads with Internet egress, specify exact allowed domains/IPs/ports, communication protection, and logging. Constraining exfiltration requires combining identity, egress policies, DNS/proxies, and appropriate data controls.

### 7.5. Nodes, Cluster, and Control Plane

Workload-level assurance is incomplete if the underlying host platform is misconfigured. Verify:

- Node OS and container runtime remain supported and patched per risk.
- Kubelet/API access, certificates, and credentials are managed; node privileges are restricted.
- Kubernetes audit logs are configured and shipped to protected storage with defined retention.
- Admission policies apply to new and updated workloads across the intended scope.
- Node pools/taints/tolerations and topology isolate high-risk workloads or sensitive tenants when architecture demands.
- Add-ons such as CNI, CSI, ingress controllers, and service mesh have controlled images, permissions, and changes.
- Recovery and upgrade/rollback procedures handle security incidents while preserving evidence.

**Specifically:** container hardening does not replace control-plane and host governance; kubelet permissions, secret-read permissions, and cluster-admin rights can bypass many Pod boundaries.

## 8. Protecting Container Secrets and Data

### 8.1. Secrets

Secrets include database credentials, API tokens, private keys, or signing keys. Common risks:

- Secrets appearing in source code, image layers, caches, build output, or logs.
- Overly broad, non-expiring, or shared tokens across multiple workloads.
- ServiceAccounts authorized to read another workload's Kubernetes Secrets.
- Secrets in environment variables inadvertently leaked via debug output, dumps, or observability tools.
- Backups and snapshots containing secrets without matching access policies.

Common safeguards:

- Provision secrets to the intended workload via platform-supported mechanisms; never bake secrets into images.
- Establish issuer, owner, expiration, rotation, and revocation mechanisms.
- Encrypt sensitive data at rest and in transit as required; restrict access to secret stores and manage keys.
- Suppress secrets in logs, error messages, debug snapshots, and scan reports.
- Verify that a workload cannot access secrets outside its approved scope.

**Kubernetes note:** the `Secret` resource does not automatically guarantee confidentiality against every principal with read rights; verify RBAC, encryption-at-rest settings, access scope, and audit logs.

### 8.2. Data and Storage

Persistent volumes, object storage, and databases are separate scopes in the threat model. A container with a read-only root filesystem can still modify data in mounted volumes. Assess data permissions, encryption, networking, backups, retention, deletion procedures, and audit events per storage type.

For sensitive data, the assurance conclusion must answer **which workloads may read/write**, under which identity, under what conditions, and with what verifiable evidence.

## 9. Logging, Runtime Detection, and Incident Response

Runtime detection focuses on events visible only while containers run: anomalous processes, shell execution, unusual file changes, sensitive file access, unauthorized outbound connections, suspicious API calls, and indicators of host attacks.

Distinguish three sources:

| Source | Examples | Limitations |
|---|---|---|
| **Application logs** | Endpoint access, business errors, authentication events | May lack syscall, privilege, or kernel behavior detail |
| **Kubernetes audit/events** | Pod creation, role changes, deployment updates, admission denials | Does not capture all in-container process behavior; Kubernetes Events have limited retention |
| **Host/runtime telemetry** | Process execution, syscalls/events, file changes, network connections | Depends on agents, kernels, visibility, overhead, and rule quality |

A strong assurance program tests both **detection capability** and **response capability**. For example:

1. Trigger an authorized test event in a controlled environment (such as an unusual process in a test namespace).
2. Verify telemetry records the right source, timestamp, Pod UID, container ID, and node.
3. Verify the rule triggers an alert and routes to the right response team.
4. Inspect investigation steps: log collection, tracing image digest, analyzing identity, determining blast radius.
5. Verify workload isolation, credential revocation, and patching preserve forensic trails.

**Do not rely solely on local container logs as evidence.** Containers can be recreated, nodes lost, or objects deleted. Critical forensic evidence must be forwarded to storage with appropriate permissions, integrity, and retention.

### 9.1. Response Workflow for a Suspected Container Compromise

When compromise indicators appear, balance containment with evidence preservation:

- Validate the signal and triage urgency.
- Record workload/Pod/container ID, node, image digest, namespace, ServiceAccount, timestamps, and observed connections.
- Restrict permissions or network access per approved playbook; weigh service impact.
- Revoke potentially exposed credentials, assess linked privileges, and trace lateral movement.
- Remediate root cause: image, configuration, policy, dependency, or infrastructure.
- Redeploy a clean artifact and retest; do not treat restarting a container as fixing the root cause.
- Update detection rules and baselines if control gaps are found.

## 10. Security Control Baselines and Assurance Evidence

Baselines should be written as **testable conditions**, rather than vague statements like “image is secure” or “Pod is protected.”

| ID | Control | Expected Condition | Evidence / Check |
|---|---|---|---|
| CS-01 | Inventory and owner | Every in-scope workload has an identifiable owner, environment, namespace, service, and digest | Cluster/registry API inventory reconciled against service catalog |
| CS-02 | Image provenance | Production images originate from approved pipelines and sources; metadata matches digest | Build run, commit, digest, attestation/signature, admission decision |
| CS-03 | Vulnerability management | Images are scanned and findings handled per risk policy; rescanning active | Timestamped scan results, SBOM, risk decisions, fix and redeploy records |
| CS-04 | Registry access | Push/pull permissions scoped by role; auditing and artifact retention appropriate | Access policy, identity mapping, push logs, retention settings |
| CS-05 | Non-root and privileges | Workloads comply with UID, privilege escalation, and capability baselines | Actual PodSpec, admission results, runtime UID/capabilities as needed |
| CS-06 | Filesystem and mounts | No host/runtime socket mounts outside exceptions; root FS read-only as required | Exported PodSpec, policies, controlled denied-write test |
| CS-07 | Seccomp/LSM | Profiles applied to in-scope workloads and supported by nodes | PodSpec, node/runtime config, audit denials or compatibility test results |
| CS-08 | Workload identity | Minimal ServiceAccount/RBAC; token auto-mounted only when needed | Bindings, Roles/ClusterRoles, token mount, allowed/denied permission checks |
| CS-09 | Network segmentation | Ingress/egress flows defined and enforced | NetworkPolicy, CNI config, allow/deny connectivity tests |
| CS-10 | Secret governance | Secrets scoped properly, not baked in images, rotated | Secret scan, IAM/RBAC, secret-store policy, access and rotation logs |
| CS-11 | Resource control | Workloads have limits matching risk and load needs | Requests/limits, quotas, telemetry, and appropriate load tests |
| CS-12 | Platform hardening | Nodes/runtime/control plane and add-ons managed for patches, config, auditing | Version inventory, config results, change records, audit logs |
| CS-13 | Detection and response | Telemetry, alerts, and incident handling operational | Test events, alerts/tickets, playbooks, drill results |
| CS-14 | Change/drift | Changes to images, permissions, policies, configs detectable and attributable | GitOps diffs, audit trails, drift results, approvals, remediation records |

One control may require multiple evidence types. For example, CS-09 requires compliant policy on paper **and** an actual network test proving forbidden traffic cannot pass. If the CNI plugin does not enforce policies, valid YAML alone does not prove compliance.

### 10.1. Turning a Control into a Verifiable Assertion

Example for CS-05:

> In all in-scope production namespaces, application containers must run non-root, disallow privilege escalation, avoid privileged mode, and retain no Linux capabilities outside the approved list.

Break the assertion into criteria:

1. Identify all production namespaces and workloads.
2. List **running Pods**, including application, init, and sidecar containers.
3. Evaluate effective `securityContext` per container and valid exceptions.
4. Reconcile admission policies against actual settings; check for out-of-pipeline workload creation paths.
5. Sample runtime UID/capabilities if the control requires behavioral evidence.
6. Record findings on failure with exact resource, missing condition, cause, owner, and deadline.
7. Retest after remediation; store timestamped results.

A clearly scoped assertion avoids vague conclusions like “Kubernetes hardening: PASS” based on a single manifest.

## 11. Practicing Read-Only Inspection on Kubernetes

The following commands illustrate several evidence sources. Run them only in clusters where you hold appropriate read permissions. Protect saved outputs since they may contain resource names, metadata, or sensitive settings.

### Step 1 — Identify Cluster and Inspector Permissions

~~~bash
kubectl config current-context
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list networkpolicies --all-namespaces
~~~

Record the exact cluster context and inspection timestamp to avoid mixing evidence across environments. `can-i` reflects the current identity's permissions for the specific query; do not infer other workloads' RBAC from it.

### Step 2 — Collect Pod Inventory and Actual Configuration

~~~bash
kubectl get namespaces -o json > namespaces.json
kubectl get pods --all-namespaces -o json > pods.json
kubectl get deployments --all-namespaces -o json > deployments.json
~~~

From this output you can extract namespaces, workload names, images, declared digests, ServiceAccounts, `securityContext`, volumes, and resource limits. Running Pods may differ from Deployment templates during rollouts, so compare both. To determine the **actual digest pulled by the container runtime**, inspect status fields such as `imageID`/`containerID` according to runtime semantics; never infer from tag names.

### Step 3 — Inspect Network Policies and RBAC

~~~bash
kubectl get networkpolicies --all-namespaces -o json > networkpolicies.json
kubectl get roles,rolebindings --all-namespaces -o json > rbac-namespaced.json
kubectl get clusterroles,clusterrolebindings -o json > rbac-cluster.json
kubectl get serviceaccounts --all-namespaces -o json > serviceaccounts.json
~~~

Reading configuration shows **configuration intent**; you must also verify CNI network enforcement, related bindings, and linked cloud identities. To check a specific ServiceAccount's permissions via impersonation, the assessor needs valid impersonation rights and must save results with context.

### Step 4 — Test Policies, Telemetry, and Admission

A safe test cycle can run in an approved test namespace:

1. Attempt to create a workload violating the baseline and observe whether admission rejects it.
2. Deploy a compliant workload and verify runtime identity, secret access, and permitted connectivity.
3. Attempt a network connection forbidden by policy and confirm it is blocked in an environment with CNI enforcement.
4. Generate an approved audit/monitoring event and trace it to centralized storage.
5. Record policy version, timestamp, acting identity, target object, outcome, log trail, and environment details.

Do not run “denied” tests by attempting real privilege escalation or disrupting production. Anomalous scenarios can be tested in authorized environments with controlled simulations.

### 11.1. Limitations of Inspection Commands

Some Kubernetes API values do not fully reflect final runtime configuration; some controls are enforced by admission, runtime, node, or CNI. Additionally, data can change during collection. Therefore, record **snapshot timestamp**, cluster version, policies, and coverage. When checks lack sufficient visibility, report **INCONCLUSIVE / further verification needed** instead of defaulting to PASS.

## 12. Evidence Records and Decision Logic

The record below illustrates a CS-05 check for a specific workload. All IDs, paths, and timestamps are **hypothetical examples**.

~~~yaml
assessment_id: "PA-CS-2026-11-028"
control_id: "CS-05"
assessed_at: "2026-11-28T08:30:00Z"
environment: "production"
target:
  cluster: "cluster-prod-a"
  namespace: "payments-prod"
  workload: "deployment/payments-api"
  container: "api"
  image_digest: "sha256:REPLACE_WITH_REAL_DIGEST"
baseline_version: "container-security-v3"
criteria:
  run_as_non_root: true
  privileged: false
  allow_privilege_escalation: false
  drop_all_capabilities: true
evidence:
  - kind: "kubernetes-api-export"
    location: "evidence/CS-05/pod-snapshot.json"
  - kind: "admission-decision"
    location: "evidence/CS-05/admission-audit.json"
  - kind: "runtime-check"
    location: "evidence/CS-05/runtime-identity.json"
result: "PASS_WITH_SCOPE"
limitations:
  - "Scope: workload and container listed above"
  - "No conclusion drawn about other cluster workloads"
assessor: "platform-assurance-team"
~~~

The status **PASS_WITH_SCOPE** is simply an illustrative convention highlighting conclusion bounds. Real systems should clearly define statuses such as PASS, FAIL, NOT_APPLICABLE, and INCONCLUSIVE, transition criteria, and approval responsibilities.

### 12.1. Requirements for High-Quality Evidence

- **Traceable provenance:** clear API, CI/CD system, registry, audit, or runtime telemetry source.
- **Target and scope:** cluster, namespace, workload UID, container ID, image digest, policy, and timestamp.
- **Linked trail:** requirement → control → check → result → finding → remediation → retest.
- **Repeatability:** state tool/version, inputs, scope, and measurement conditions.
- **Integrity:** control who can modify/delete; store evidence per retention and verify integrity where needed.
- **Information security:** exclude credentials or customer data from audit artifacts; redact sensitive details while preserving verification data.

A dashboard showing “all pods compliant” can be a helpful signal, but you must know which namespaces it scans, which policy version it evaluates, whether it skips init/sidecar containers, and whether results apply to newly created Pods.

## 13. Integrated Scenario: Valid Image Deployed Yet Container Still Over-Privileged

A **payments-api** service is built in a standard pipeline. Its image is scanned, has an SBOM, and carries a valid signature. After a configuration change, an engineer adds a mount to the runtime socket for “quick debugging”; the Deployment also uses a ServiceAccount allowed to read secrets across multiple namespaces. The application has a public endpoint.

The assurance team observes:

1. CS-02 on image provenance may still **PASS**, because the artifact came from an authorized pipeline.
2. CS-06 on risky mounts **FAILS**, because the runtime socket creates a dangerous path to the host/runtime.
3. CS-08 on workload identity **FAILS**, because secret-read permissions are overly broad.
4. CS-13 must be checked: did an alert fire when the new config deployed or when the Pod exercised unusual permissions?
5. The overall workload conclusion cannot be “secure” merely because image scan and signature are valid.

### Remediation Workflow

**Step 1 — Confirm evidence:** capture deployment/PodSpec, admission event, owner, image digest, ServiceAccount bindings, accessible secret scope, and change timestamp. Strip real credentials from reports.

**Step 2 — Assess risk:** consider exploitability from the public endpoint, sensitive data access, runtime socket privileges, and lateral movement scope. Prioritize by real risk rather than CVE count alone.

**Step 3 — Remediate:** remove the runtime socket mount, narrow Role/RoleBinding and swap ServiceAccount if needed, recheck Pod Security Admission, revoke potentially exposed credentials, and redeploy the approved manifest.

**Step 4 — Verify:** confirm the mount is gone on new Pods, out-of-scope API calls are denied, expected policy events are logged, and alerts fire under test scenarios.

**Step 5 — Prevent recurrence:** enforce guardrails in admission, policy-as-code, and change reviews; log the finding with owner, deadline, root cause, and retest results.

This scenario shows **assurance is a multi-layer chain of evidence**. Passing one layer does not erase failures in another.

## 14. Continuous Assurance and Exception Governance

Containers churn rapidly; manual quarterly reviews can miss short-lived configurations. Checks should be automated across the lifecycle:

~~~mermaid
flowchart LR
    A["Commit / dependency update"] --> B["Build + scan + SBOM"]
    B --> C["Sign / attest artifact"]
    C --> D["Registry + admission policy"]
    D --> E["Deploy and check baseline"]
    E --> F["Telemetry + drift + re-scan"]
    F --> G{"Drift detected?"}
    G -- "No" --> F
    G -- "Yes" --> H["Finding + owner + SLA"]
    H --> I["Fix, redeploy, retest"]
    I --> E
~~~

### 14.1. Categorizing Controls by Lifecycle Stage

| Stage | Typical Mechanism | What Must Be Retained as Evidence? |
|---|---|---|
| Source/PR | Review, dependency checks, secret scan, policy-as-code | Commit, check results, approvals, and exceptions |
| Build | SBOM, vulnerability scan, attestations, image digest | Build run, tool/policy version, scan results, digest |
| Publish | Registry permissions check, signature, metadata, and retention | Registry audit, artifact metadata, publish decision |
| Deploy | Admission, RBAC, image verification, baseline policy | Admission decision, manifest, deploy actor, and timestamp |
| Runtime | Drift detection, process/network telemetry, runtime scan | Alerts, snapshots, logs, imageID, owner, and tickets |
| Retire | Credential revocation, workload removal, preserve retained logs | Change record, revocation/deletion proof, retention record |

**Drift** is divergence between actual state and desired/approved state. Drift occurs when someone edits manifests directly, changes RBAC, disables policies, or updates images out of band. GitOps clarifies declared state and change history, yet you must still verify runtime compliance and detect out-of-Git actions.

### 14.2. Controlled Exceptions

Some system components like CNIs, storage drivers, tracing agents, or node admin tools may require extra capabilities, mounts, or privileges. Exceptions must state:

- Which control is deviated from; which workloads/namespaces/node pools are affected.
- Technical purpose, risk, data scope, and potential impact.
- Compensating measures: node isolation, reducing other privileges, image/digest allowlists, enhanced monitoring.
- Requester, approver, owner, expiration date, and review schedule.
- Evidence proving the exception applies only to the intended target and can be revoked.

Exceptions lacking expiration and compensating-control evidence quickly become lingering governance gaps.

### 14.3. Assessment Metrics

Metrics should reflect **control quality and coverage**, not merely tool counts or scan runs.

| Metric | Suggested Measurement | Limitations to Understand |
|---|---|---|
| Inventory coverage | Production workloads with valid owner and image digest / discovered production workloads | Verify discovery covers all clusters/namespaces |
| Admission coverage | In-scope workloads subject to enforced policy / total in-scope workloads | Do not count `audit`/`warn` namespaces as `enforce` |
| Runtime hardening coverage | Actual containers passing CS-05, CS-06, CS-07 assertions / inspected in-scope containers | Include init/sidecar containers and valid exceptions |
| Provenance coverage | Running digests with verified metadata/signature / all in-scope digests | Do not infer source-code security from a signature |
| Vulnerability backlog | Open findings by risk level and age | Avoid double-counting the same artifact or missing running images |
| Time to remediate | From detection to retest proving rollout succeeded | Ticket marked “Done” does not prove all replicas updated |
| Detection coverage | Percentage of test scenarios generating proper alerts and executed responses | Valid only across published, authorized test scenarios |
| Overdue exceptions | Expired unresolved exceptions / total expired exceptions | Exceptions need owners, purpose, and deadlines |

A system with 100% scanned images yet 30% privileged Pods or overly broad Kubernetes permissions cannot receive a high assurance rating based solely on scanning KPIs.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “Containers are like VMs, so they are fully isolated from the host.” | Containers usually share the kernel; host hardening, runtime security, and additional isolation are required. |
| “An image with zero Critical CVEs is secure.” | Application bugs, secrets, undisclosed flaws, misconfigurations, and runtime attack paths may still exist. |
| “Digest pinning makes provenance/signatures unnecessary.” | A digest identifies an artifact, not who built it, from what code, or via which trusted workflow. |
| “Non-root `USER` prevents privilege takeover.” | Risks remain via ServiceAccounts, networking, volumes, capabilities, kernel, and data permissions. |
| “A Kubernetes namespace is a complete tenant boundary.” | RBAC, networking, nodes, admission, identity, and separate clusters/VMs when risk requires are needed. |
| “Having a NetworkPolicy means the network is isolated.” | Must verify CNI enforcement, combined effective policies, and actual traffic tests. |
| “Pod is healthy so security controls pass.” | Health checks and security assertions measure different things. |
| “Closing a finding after editing a YAML file.” | Must verify actual state of running Pods/replicas and retest results. |
| “A build-time vulnerability scan lasts for the life of the image.” | Re-scan, track running images, rebuild, and redeploy as risk evolves. |
| “A runtime alert means detection is effective.” | Confirm logs have context, alerts route to the right people, and response actions work. |

## 16. Self-Check Exercises

**Question 1.** A container runs as UID 10001 with a read-only root filesystem. Its Pod is bound to a ClusterRole allowing reading all Secrets. Can we conclude the workload has least privilege?

**Hint:** No. Process/filesystem config is only one part; Kubernetes API rights via the ServiceAccount remain overly broad. Inspect RBAC and narrow resources, verbs, and namespaces.

**Question 2.** A production image is specified by digest and signed. Why are vulnerability scanning and admission policy still needed?

**Hint:** A digest identifies the artifact and a signature verifies it under a configured trust model; neither proves absence of vulnerabilities or a compliant runtime config. Admission must enforce deployment criteria.

**Question 3.** A NetworkPolicy allows connections only from the payment API to the database proxy. Why is connectivity testing still required?

**Hint:** The CNI may not enforce the policy, other policies may open additional paths, or actual network traffic may traverse components outside initial assumptions. Allow/deny testing confirms effective scope.

**Question 4.** A scanner finds a High CVE in a running image. What data helps the assurance team prioritize remediation?

**Hint:** Digest and workloads using the image, affected library, exploitability, exposure, associated data, runtime privileges, mitigations, patch availability, and policy deadlines.

**Question 5.** A finding is marked “fixed” after the pipeline publishes a new image. What minimum evidence closes the finding?

**Hint:** Rollout verification showing in-scope replicas run the fixed digest, scan/retest showing the original assertion passes, no legacy workloads remaining outside exceptions, and approval/re-verification trail.

## 17. Checklist for Implementing a Container Assurance Program

Use the checklist below as a discussion framework when building a baseline, then translate each item into concrete assertions and measurable checks:

- [ ] Complete inventory of clusters, namespaces, workloads, image digests, and owners.
- [ ] Images built from authorized pipelines, retaining provenance, SBOMs, scan results, and release decisions.
- [ ] Registries enforce appropriate push/pull permissions, audit logging, and artifact protection.
- [ ] Production workloads governed by admission policies; exceptions have scope, owners, and expirations.
- [ ] Privileged mode, `hostPath`, runtime sockets, host namespaces, and capabilities controlled by risk.
- [ ] Runtime identity, seccomp/LSM, filesystem, and resource limits checked against clear criteria.
- [ ] ServiceAccounts, RBAC, workload identity, and secrets scoped and revocable.
- [ ] Ingress/egress flows designed and tested on actual network infrastructure.
- [ ] Nodes/runtime/control plane, add-ons, and audit logging included in maintenance and assessment cycles.
- [ ] Runtime telemetry, alerts, incident playbooks, and effectiveness drills in place.
- [ ] Findings tracked through remediation and **retest**; evidence carries provenance, scope, and timestamps.
- [ ] Assurance dashboards aggregate only defined assertions, explicitly disclosing limits and coverage.

## Conclusion

Container security spans the entire lifecycle from **source and image** through **registry, admission, runtime, host, identity, networking, and data**. Within **Platform assurance**, an organization must prove with credible evidence that these security measures operate effectively on the right workloads, in the right environments, and at the right times. A continuous security assurance program tying every risk to requirements, controls, checks, findings, remediation, and retesting makes security conclusions explainable, verifiable, and improvable over time.

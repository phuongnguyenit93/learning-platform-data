# Verifying Desired Configuration Against Running Containers

## Learning Objectives and Scope

In the **Runtime Configuration** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, writing a "compliant" Dockerfile, Compose file, or Deployment only expresses **intent**. A secure deployment requires evidence that the **exact image version** is running, the **exact Pod/container** was checked, the configuration passed defaulting/admission, and the required controls are **actually enforced** at runtime. When code, image, registry, PodSpec, kubelet, container runtime, and the Linux kernel all participate in a deployment flow, **configuration drift** can occur: the desired configuration and the executing state no longer match.

This is an in-depth lesson on **practical reconciliation and verification**, not just YAML syntax checks. Its content connects across domains of `DEVSECOPS_CONTAINER_SECURITY`: image digests/signatures, SBOMs/vulnerability scanning, Linux UID/capabilities/seccomp/LSM, secrets, host mounts/networks, Kubernetes policies, runtime monitoring, and incident response.

After this lesson, learners will be able to:

1. Distinguish **source of intent**, rendered/defaulted/mutated configuration, Pod/Container runtime specification, **observed state**, and kernel-enforced state; avoid relying on a single source to declare compliance.
2. Establish **identity mapping** by image digest/platform, Deployment revision, Pod UID, container ID, node, timestamp, and policy revision to compare the exact same object.
3. Selectively read Docker `inspect`, Docker Compose effective configuration, Kubernetes Deployment/ReplicaSet/Pod/PodStatus, CRI status, and Linux host evidence **without leaking environments, tokens, or secrets**.
4. Verify key properties: **non-root, capabilities, no-new-privileges, seccomp/AppArmor/SELinux, privileged/host namespaces, read-only root filesystem, mounts, resource limits, image digest, network, and ServiceAccount identity**.
5. Classify **security-impacting drift**, approved drift, incomplete rollouts, dynamic/resized state, unobservable state, and **false positives from defaults/canonicalization**.
6. Design CI/admission/GitOps/runtime drift monitors, report evidence with confidence levels, and remediate discrepancies via **reconcile/rollout/containment** without breaking production.
7. Practice Docker/Kubernetes labs using **harmless fixtures and read-only commands**; assign `PASS`, `DENY`, `INCONCLUSIVE`, or `NOT_RUN` strictly according to actual evidence.

> **Key message:** A `correct manifest in Git` **does not mean** `the running Pod is compliant`, and a `compliant-looking PodSpec` **is not by itself proof** that all kernel/LSM/network controls are enforced. You must know **which object, at which point in time, and at which layer** was verified.

## 1. Desired Configuration, Effective Configuration, and Observed State

### 1.1. "Desired" Has Multiple Layers, Not Just One YAML File

A single service may have a Dockerfile, Compose base + overrides, Helm chart + values, Kubernetes Deployment template, and GitOps customizations. Alongside these sit admission/defaulting (Pod Security Admission, mutating webhooks, LimitRange, service mesh injection), scheduler/kubelet, CRI runtime, and the kernel. These layers can add, modify, remove, or apply different values depending on context. For example, **`runAsNonRoot` in Git is not enough** if the controller currently deployed is an older revision; an **image tag in a Deployment is not enough** if Pods resolved a different digest; **resource limits in a PodSpec** may require checking *in-place resize* status before judging kernel enforcement.

```mermaid
flowchart TD
    GIT[Git: approved declarative intent] --> RENDER[Compose/Helm/Kustomize rendering]
    RENDER --> API[API server: validation, defaults, mutations]
    API --> CTRL[Controller: Deployment to ReplicaSet to Pod]
    CTRL --> PODSPEC[Persisted PodSpec, UID and resourceVersion]
    PODSPEC --> KUBELET[Kubelet on selected node]
    KUBELET --> CRI[Container runtime: container config and status]
    CRI --> OS[Kernel: uid, caps, LSM, namespaces, mounts, cgroups]
    OS --> OBS[Observed behavior, telemetry, audit]
    REG[OCI registry, signed manifest digests] --> KUBELET
    POLICY[Organization security baseline and exceptions] --> RENDER
    POLICY --> API
    POLICY --> OBS
```

Not every pipeline passes through all components. Standalone Docker may follow `Compose → Docker Engine → container runtime/kernel`; Kubernetes does not require Docker Engine (many clusters use containerd/CRI-O). The diagram illustrates **evidence sources**, not an assumption that a single record at one layer is infallible.

### 1.2. Five Concepts Frequently Conflated

| Concept | Represented By | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| **Approved intended configuration** | Approved PR, policy-as-code, Git commit, release manifest | What the team intends to deploy | Whether it was actually applied properly |
| **Rendered desired configuration** | `docker compose config`, `helm template`, Kustomize output | Merged templates/overrides at render time | Whether admission/runtime received this exact result |
| **Persisted effective API configuration** | Kubernetes PodSpec/Deployment after defaulting/mutating; Docker Engine container metadata | What configuration the API/daemon stored for the object | Whether the kernel applied all fields with no other runtime side effects |
| **Observed runtime status** | PodStatus/containerStatuses, Docker State, CRI info, events, node/Pod IDs | How container instance/state/imageID/restarts/resources are reported | Whether every security control is actually enforced properly |
| **Enforcement/behavior evidence** | Trusted node audit, kernel `/proc`, cgroups, seccomp/LSM logs, network policy probes | That certain limits/deny behaviors are genuinely active | That no exploits/bypasses exist or every app path is safe |

A good verifier neither treats "Git is the sole truth" nor "it runs so it is safe". It enforces **safety invariants** at each boundary and links evidence to the **exact same specific artifact/container**.

### 1.3. Distinguishing Drift from Valid Transitional States

- **Unauthorized configuration drift:** A running container has higher privileges or uses an image/secret/network/mount violating the approved baseline without an exception.
- **Rollout lag/transient mismatch:** The Deployment template was updated, while older Pods still serve traffic during a rolling update. Do not assume compromise by default; still enforce policy/SLO/timeout thresholds.
- **Admitted mutation:** A sidecar/service-mesh init container or `securityContext` altered by a mutating webhook may be **permitted by policy**. Compare against the **post-mutation** baseline rather than assuming every difference is malicious.
- **Defaulting/normalization:** Omitted YAML fields receive defaults; `cpu: 500m` and equivalent numbers/units must be canonicalized before comparison. Never make security decisions using raw text diffs.
- **Dynamic runtime state:** A container may restart, create a new PID, attach an ephemeral debug container, or resize CPU/memory resources in-place via supported mechanisms. These changes require **version/authorization/context**.
- **Unknown/partial observation:** Missing RBAC, failed runtime agent, container not yet started, offline node, or unparseable scanner output; the true status is **`INCONCLUSIVE`**, not `PASS`.

### 1.4. "Applied" Is Not "Runtime Truth"

A successful `kubectl apply` proves the API server accepted a request (under those conditions); the Deployment controller still has to create ReplicaSets/Pods, the scheduler must pick a node, kubelet must run the containers, and health probes must succeed. `kubectl rollout status` confirms rollout state per controller conditions, but **does not automatically verify image signers, Linux capabilities, or host mount policy**. For Docker, a successful Compose render does not prove a service container was **recreated** after a config change. Therefore, verify **both the control plane and the runtime instance**.

### 1.5. Drift Detection Does Not Replace Supply-Chain Verification

An image signed by the right publisher with the desired OCI digest still fails runtime security if the Pod runs with `privileged: true` or mounts `/var/run/docker.sock`. Conversely, proper non-root and seccomp settings do not make an unsigned, unverified image trustworthy. A sound compliance report ties **image digest + SBOM/scan/signature + Pod/container runtime security context** into the same release decision.

## 2. Picking the Right Comparison Target: Identity, Time, and Data Freshness

### 2.1. Never Use Container Names or Tags as Immutable Identifiers

The name `invoice-api` can be reused across releases; Pods get new names or Container IDs after restarts/rollouts; Docker `:stable` can be retagged; a Kubernetes Deployment can own multiple ReplicaSets during a rollout. To verify accurately, collect an identity table:

| Layer | Fields to Collect | Notes |
| --- | --- | --- |
| Release source | Git commit, render inputs, CI run, policy revision | Pinpoints the approved version; do not treat a moving branch HEAD as an old release |
| OCI artifact | Registry/repo, OCI index/manifest digest, platform | Tags are mutable; multi-platform index and leaf manifests differ |
| Kubernetes controller | Namespace, Deployment/ReplicaSet UID, generation, revision/ownerRefs | A Deployment has multiple generations; old RSs may still hold Pods |
| Kubernetes Pod | Pod **UID**, name, namespace, nodeName, creationTimestamp, resourceVersion | Names can be reused after delete/recreate; UIDs distinguish objects |
| Container | `containerID`, `image`, `imageID`, `restartCount`, startedAt | Container instances change on restart; status may not be ready yet |
| Docker standalone | Engine context/daemon host, container ID, Created, State, image ID | Docker context may target a remote daemon; bind sources live on the daemon host |
| Runtime host | Node ID, OS/kernel/CRI version, cgroup/LSM mode, observation time | Checking node A does not prove node B is identical |

**Record timezone/timestamps** on every snapshot and CI build, since a report generated before a rollout may be accurate at T0 yet wrong if applied at T2. Also record **tool versions and RBAC scope**: `kubectl get -n security-lab` is not a cluster-wide check.

### 2.2. PodSpec Reflects the **Admitted Pod**, Not Necessarily the Current Deployment Template

At T0, Deployment template `rev-7` creates Pod `P1`; at T1 the team updates the Deployment to `rev-8`; during the rolling update, P1 still exists with `rev-7`'s template. Comparing **P1's PodSpec** directly to **rev-8's Deployment template** shows a mismatch, which may be an **in-progress rollout**, not an attacker manually editing the Pod. Compare:

1. Approved Git target → live **Deployment/ReplicaSet templates** by generation/revision.
2. ReplicaSet/ownerReferences → each Pod UID/`pod-template-hash` (labels are hints, not self-verifying proof).
3. **Persisted PodSpec** → containerStatuses/CRI for each Pod/current container ID.
4. Rollout duration/`terminationGracePeriod`/readiness → whether old Pods still serve traffic and whether SLAs are exceeded.

### 2.3. A "Snapshot" Can Suffer from Race Conditions

If you run multiple sequential `kubectl get` calls, a Pod may restart or be replaced between commands, changing `containerID`/`imageID`. Therefore, a verifier should record **Pod UID, resourceVersion, observed generation, containerID, and timestamp**, detect changes between fetches, and perform **bounded retries**. Never blindly join P1's spec with P2's status by matching the prefix `invoice-api-...`, or mix a pre-restart container's `imageID` with post-restart config.

### 2.4. Evidence at Each Layer Has Trust Limits

A Pod with `status.phase: Running` does not prove the app is **Ready** or running under the right UID; `Ready` does not prove there is no secret leak; `docker inspect` is **what Docker Engine reports**, not a direct measurement of kernel syscall filters; node audits can drop events or an agent can be compromised. Evaluation systems must record **evidence confidence**, data source identity, access permissions, and integrity. If a node is compromised, telemetry collected directly on that node may be untrustworthy, so cross-check independent Kubernetes/cloud/registry audit logs.

### 2.5. Normalize Before Comparing

Useful normalization principles:

- For Kubernetes: parse YAML/JSON into typed fields; **ignore key ordering, whitespace, and benign annotations**.
- Separate **unset**, **defaulted**, **explicit `false`**, and **unavailable**, as they do not always carry the same meaning.
- Convert CPU millicores (`500m`) / core counts and memory suffixes (`Mi`, `Gi`, base-10 `M`) into a single unit system **before evaluation**; keep CPU requests and limits distinct.
- For capabilities: evaluate the **effective privilege set required**, not merely the string `drop: ALL` in YAML; runtime host/LSM verification is still needed for high-risk tiers.
- For identity: compare exact approved OCI digest subjects and **platforms**; `docker image inspect .Id` is typically the **image config ID**, not the registry manifest digest.
- For mounts: normalize volume names and map `source → target → mode → propagation → consumer`, but **never mask differing paths/symlinks** when security policy requires exact host paths.
- For network: `hostNetwork: false` is not the same as restricted network egress; inspect policies/CNI/actual flows.

### 2.6. Security Comparison Rules Should Be "Invariants", Not Text-Diffs

For example, rather than requiring literal `securityContext.capabilities.drop: ["ALL"]` on every container, policy can require **no capabilities beyond an allowlist**, verified per platform. If `runAsNonRoot: true` is policy while `runAsUser` is unset, the image `USER` determines the actual UID, requiring UID/mapping checks or admission proof that UID is not 0 per policy. An **approved default** is not drift; a mutating webhook injecting a privileged sidecar against policy **is a security violation**, even if the Git file did not change.

## 3. Standalone Docker / Compose: Comparing Effective Configuration Against Container Instances

### 3.1. Compose Source Differs from Compose Effective and Engine Runtime

Docker Compose can combine **multiple `-f` files, profiles, environment interpolation, extensions, and CLI flags**. `compose.yaml` in Git is only one input. `docker compose config` shows **one effective render for exact inputs**; `docker compose up` can create/recreate containers, yet **it does not automatically make an existing container pick up every change immediately upon a Git commit**. `docker container inspect` reads metadata of the **current container instance on the selected daemon context**.

```mermaid
flowchart LR
    A[Compose base YAML] --> C[Compose render: files/profiles/env]
    B[Overrides/CLI/env] --> C
    C --> D[Docker Engine create/run request]
    D --> E[Container ID, Config, HostConfig, Mounts, State]
    E --> F[Kernel uid/caps/mounts/cgroups]
    R[Approved runtime policy] --> C
    R --> E
    R --> F
```

For example, a CI override might add `privileged: true` or mount `/var/run/docker.sock` even when the base YAML is clean. Thus, record **Compose version, `-f` list, profiles, environment mapping by name (without secret values), Docker context, project name, and timestamp**, and inspect the **Engine instance** after deployment.

### 3.2. Sample Application Compose Manifest

```yaml
# Illustrative desired policy; replace image digest and config file before running.
services:
  invoice-api:
    image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_VALID_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 128
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=64m
    volumes:
      - type: volume
        source: invoice-data
        target: /app/data
      - type: bind
        source: ./lab-config/app.conf
        target: /etc/invoice/app.conf
        read_only: true
    networks: [app-net]
volumes:
  invoice-data:
networks:
  app-net:
```

Business assumptions: the app does not need Kubernetes/Docker APIs, does not need host root/SSH keys mounted, and can run as UID 10001; named volumes must be **provisioned with proper permissions**. `registry.example.invalid` is a **placeholder**, not an image to pull. Network `app-net` **is not** an L7 firewall or egress allowlist. With rootless/userns and different OSes, authority shifts; runtime evidence is required rather than assigning PASS from the template alone.

### 3.3. Reading Rendered Compose Configuration While Limiting Secret Exposure

```bash
# ONLY in authorized repos/CI; renders without deploying.
docker compose version
docker context show

# Parse JSON, extracting only policy-relevant fields instead of logging full config.
# Command can include actual release -f/-p/--profile flags.
docker compose config --format json \
  | jq '{services: (.services | with_entries(.value |= {
      image, user, privileged, read_only, cap_add, cap_drop,
      security_opt, network_mode, pid, ipc, pids_limit,
      volumes, tmpfs, networks, deploy
    }))}'
```

Different Compose versions may represent/normalize certain fields differently, or omit `deploy` for local Docker; **parsers must treat missing/unsupported fields as `INCONCLUSIVE` if they affect a control**. Avoid dumping `docker compose config` verbatim into public CI logs: after interpolation it can expose plaintext `environment`, passwords, or build args/secret paths. Pipe directly into a **schema-aware policy evaluator** and retain only the evaluation result/required metadata under access control.

### 3.4. Selective Docker `inspect` Focused on Measurable Fields

On an **authorized Docker Engine**, select the container ID already verified for the **exact context/instance**. Full `docker inspect` can expose ENV/labels/secret references, so constrain it with `--format`:

```bash
# Run only by trusted operator / inventory job; NEVER mount Docker socket into the app.
docker container inspect "$CONTAINER_ID" \
  --format 'ID={{.Id}} Name={{.Name}} ImageConfigID={{.Image}} Created={{.Created}} Running={{.State.Running}}'

docker container inspect "$CONTAINER_ID" \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker container inspect "$CONTAINER_ID" \
  --format 'CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'

docker container inspect "$CONTAINER_ID" \
  --format 'PidMode={{.HostConfig.PidMode}} IpcMode={{.HostConfig.IpcMode}} NetworkMode={{.HostConfig.NetworkMode}} UsernsMode={{.HostConfig.UsernsMode}}'

docker container inspect "$CONTAINER_ID" \
  --format '{{json .Mounts}}' \
  | jq '[.[] | {Type, Source, Destination, RW, Propagation}]'
```

**Critical caveats:** `.Image` in container metadata is the **local image ID/config digest**, not necessarily the OCI registry manifest digest, and `.Config.User` reflects image/container config, **not guaranteeing process UID if the entrypoint switches users**. Docker Engine may normalize defaults (such as nil/empty capability lists), and `ReadonlyRootfs` does not apply `:ro` to volumes. Check `HostConfig` for Docker-managed settings, then inspect `/proc`, cgroups, or LSM on the **trusted host** as required by your assurance level.

### 3.5. Mapping Compose Fields to Docker Engine and Drift Risks

| Intent in Compose/CLI | Related Docker Engine Metadata | What Must Be Checked |
| --- | --- | --- |
| `image: repo@sha256:D` | `Config.Image`, `.Image`, `RepoDigests` on image object | Was the exact D and platform pulled/resolved? Local config ID differs from registry manifest D |
| `user: "10001:10001"` | `Config.User` and process credentials | Is UID/GID truly non-root, or does an entrypoint switch users? |
| `privileged: false` | `HostConfig.Privileged` | Must not be true even if Compose template is clean |
| `cap_drop: [ALL]` | `HostConfig.CapDrop`, kernel capability sets | All dropped? Are `cap_add`/effective capabilities anomalous? |
| `security_opt: no-new-privileges:true` | `HostConfig.SecurityOpt`, kernel `NoNewPrivs` | Actually applied to the live process? |
| `read_only: true` | `HostConfig.ReadonlyRootfs`, `.Mounts` | Root filesystem RO; writable volumes/tmpfs remain properly scoped |
| `volumes`/`tmpfs` | `.Mounts`, `HostConfig.Binds`, `Tmpfs` | Source/target/mode/propagation; no host sockets/sensitive paths granted |
| `pid`/`ipc`/`network_mode` | `HostConfig.PidMode/IpcMode/NetworkMode` | Any unintended host namespace sharing? |
| `pids_limit`, CPU/memory | `HostConfig.PidsLimit`, resource fields, cgroups | Effective quotas on the actual daemon/cgroup/kernel |
| `devices`, `device_cgroup_rules` | `HostConfig.Devices`, device rules | Any host devices exposed outside policy? |
| `restart`/healthcheck | `HostConfig.RestartPolicy`, `Config.Healthcheck`, State | Service restarts/health per contract; does not replace privilege evidence |

**Inspecting metadata alone does not prove a process hasn't opened extra file/network handles via daemon APIs or obtained credentials.** If the Docker socket is mounted, the process holds daemon control authority per socket permissions, regardless of `:ro` on the mount; for normal application workloads, that is a design-level violation.

### 3.6. Container Metadata and Kernel Processes Can Diverge

`Config.User` can be empty (Docker typically defaults to root when no `USER` is set); or an entrypoint can run `su-exec`/`gosu` and drop/switch UID after start. `HostConfig.CapDrop` records daemon intent; kernel capabilities of the **running PID** require separate inspection when high assurance is needed. On Linux, sources like `/proc/<pid>/status` expose `Uid`, `Gid`, `CapEff`, `CapBnd`, `NoNewPrivs`, and `Seccomp` for trusted host agents. Never mount host `/proc` into the application Pod itself for audit convenience; doing so introduces **a new risk**.

### 3.7. `docker compose ps` Does Not Show All Security Flags

`docker compose ps` lists service containers/states/ports and limited metadata depending on CLI version. It cannot verify `CapAdd`, seccomp, mounts, userns, or resources. Use Compose `config` for desired state, `ps` to **locate the exact container IDs**, and selective `docker container inspect`; match by service/project/container ID/created time. **Never match container names from another Compose project**, which could belong to a completely different image or daemon.

### 3.8. Not Every Docker Field Can Be Changed In-Place

Some resource limits can be adjusted via Docker update APIs (such as supported CPU/memory options), whereas `User`, capabilities, mount layouts, and security options generally require **recreating** the container to apply new config. Thus, deploying a new Compose config and seeing an old process still running with old mounts/privileges may reflect an incomplete rollout. **Never edit Docker files on the host to patch metadata post-creation** or assume `docker update` modifies every security property: know supported update semantics and validate the new container instance.

### 3.9. Docker Context / Rootless Mode Changes the Meaning of the Same YAML

A Compose file run against a remote Docker context creates bind mounts on the **daemon host**, not your laptop. Rootless Docker and `userns-remap` have different effects on host UID/mount privileges, while rootful `docker.sock` grants very high host-level administrative control to anyone who can connect. Reports must therefore record **Docker context, daemon mode/rootless status, host identity, and effective source paths**. Never hand the Docker socket to an app just to run `inspect` in production; use a trusted inventory job with least privilege and audit logging.

## 4. Kubernetes: From Deployment Template to Running Pod

### 4.1. A Deployment Is Not a Pod; a Pod Is Not Yet Kernel Evidence

In Kubernetes, Deployments manage ReplicaSets, ReplicaSets manage Pods, the scheduler selects a node, and kubelet creates containers via a CRI runtime. `Deployment.spec.template.spec` is the controller's **desired Pod template**; `Pod.spec` is the spec accepted by the API server for an **individual Pod**, which may differ due to version/defaulting/mutating admission. `Pod.status` reports how kubelet/cluster observes the container. Node-level CRI/OS provides evidence of the container instance. Usually **at least two reconciliations** are required:

1. **Approved Git/Helm → live controller template**: check image refs, volumes, security context, resources, ServiceAccount, annotations, and generation.
2. **Owner-linked Pods → PodSpec → status/CRI**: check Pod UID, `imageID`, `containerID`, node, phase/readiness, observed resources, and runtime controls.

```mermaid
flowchart TD
    APP[GitOps approved commit C] --> D[Deployment template generation G]
    D --> R1[ReplicaSet revision R1]
    D --> R2[ReplicaSet revision R2]
    R1 --> P1[Old Pod UID P1]
    R2 --> P2[New Pod UID P2]
    R2 --> P3[New Pod UID P3]
    P1 --> S1[PodSpec / PodStatus]
    P2 --> S2[PodSpec / PodStatus]
    P3 --> S3[PodSpec / PodStatus]
    S1 --> N1[CRI container instance on node N1]
    S2 --> N2[CRI container instance on node N2]
    S3 --> N3[CRI container instance on node N3]
    POLICY[Policy and exception register] --> D
    POLICY --> S1
    POLICY --> S2
    POLICY --> S3
```

An old-revision Pod may continue running while a rollout is underway; do not compare **that Pod alone** against the new-revision template and immediately declare unauthorized mutation. Still, an old Pod carrying a **dangerous `hostPath`/privileged/secret scope** past an emergency deadline can represent a **security incident or remediation failure**, even if orchestration explains its rollout state.

### 4.2. Sample Manifest: Desired Runtime Configuration

```yaml
# Architectural sample: DO NOT APPLY before replacing digest and provisioning PVC/ConfigMap.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: security-lab
  labels:
    app.kubernetes.io/name: invoice-api
spec:
  replicas: 2
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_64_HEX_DIGEST
          imagePullPolicy: IfNotPresent
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests: {cpu: 100m, memory: 128Mi}
            limits: {cpu: 500m, memory: 256Mi}
          volumeMounts:
            - {name: temp, mountPath: /tmp}
            - {name: settings, mountPath: /etc/invoice, readOnly: true}
            - {name: data, mountPath: /app/data}
      volumes:
        - name: temp
          emptyDir: {sizeLimit: 64Mi}
        - name: settings
          configMap: {name: invoice-config}
        - name: data
          persistentVolumeClaim: {claimName: invoice-data}
```

This is **intent**, not a running result: the placeholder image digest is invalid, `invoice-config` and `invoice-data` must exist, process UID 10001 needs write permission on the volume, and secrets/DB/Service/probes must be designed separately. `imagePullPolicy: IfNotPresent` does not replace **digest pinning** or signature verification; if the OCI digest is pinned and verified, a cached image may remain valid under trust policy, though node runtime/registry provenance needs auditing. Pod Security Restricted does not mandate `readOnlyRootFilesystem: true` across all Kubernetes versions; that is **additional organizational hardening**.

### 4.3. Checking Deployment Generation and Rollout State

On an authorized cluster/namespace:

```bash
# These commands only read metadata; they do not print raw Secrets/ENV.
kubectl config current-context
kubectl -n security-lab get deployment invoice-api -o json \
  | jq '{name: .metadata.name,
         uid: .metadata.uid,
         generation: .metadata.generation,
         observedGeneration: .status.observedGeneration,
         desiredReplicas: .spec.replicas,
         replicas: .status.replicas,
         updatedReplicas: .status.updatedReplicas,
         readyReplicas: .status.readyReplicas,
         availableReplicas: .status.availableReplicas,
         conditions: [.status.conditions[]? | {type,status,reason}]}'

kubectl -n security-lab rollout status deployment/invoice-api
```

`status.observedGeneration` shows which generation the controller has observed; matching `metadata.generation` **does not by itself prove** all Pods have been replaced, are Ready, or that security settings are enforced on nodes. `updatedReplicas`/`readyReplicas` and rollout conditions aid operational decisions; you still need to link individual Pods/ReplicaSets and verify runtime. `kubectl rollout status` can **wait** if the controller has not converged, but it does not check image CVEs, host namespaces, or LSM enforcement.

### 4.4. Reading Only Security-Relevant Fields of the Controller Template

```bash
# Output only evaluation fields; avoid .env/.envFrom secret values.
kubectl -n security-lab get deployment invoice-api -o json \
  | jq '{name: .metadata.name,
         generation: .metadata.generation,
         template: {serviceAccountName: .spec.template.spec.serviceAccountName,
                    automountServiceAccountToken: .spec.template.spec.automountServiceAccountToken,
                    hostPID: .spec.template.spec.hostPID,
                    hostIPC: .spec.template.spec.hostIPC,
                    hostNetwork: .spec.template.spec.hostNetwork,
                    securityContext: .spec.template.spec.securityContext,
                    volumes: [.spec.template.spec.volumes[]? |
                              {name, kind: (keys | map(select(. != "name"))) }],
                    containers: [.spec.template.spec.containers[] |
                                 {name,image,imagePullPolicy,securityContext,resources,
                                  volumeMounts}]}}'
```

The `volume kind` from JSON keys is a hint and does not replace reviewing source paths/types/CSI drivers; reviewing `hostPath` requires reading `.hostPath.path`, while checking **whether output could be sensitive** before storing in CI artifacts. This `jq` template fits most traditional PodSpecs, yet does not cover every Linux/security context field in newer Kubernetes versions; policy engines need real schema/version support. An empty `serviceAccountName` can default to `default`—it does not mean no identity.

### 4.5. Reading ReplicaSets/Pods with `ownerRefs` to Avoid Comparing the Wrong Revision

```bash
kubectl -n security-lab get rs -l app=invoice-api -o json \
  | jq '[.items[] | {name: .metadata.name,
                    uid: .metadata.uid,
                    createdAt: .metadata.creationTimestamp,
                    revision: .metadata.annotations["deployment.kubernetes.io/revision"],
                    owners: [.metadata.ownerReferences[]? | {kind,name,uid}],
                    desired: .spec.replicas,
                    ready: .status.readyReplicas,
                    imageRefs: [.spec.template.spec.containers[] | {name,image}]}]'

kubectl -n security-lab get pods -l app=invoice-api -o json \
  | jq '[.items[] | {name: .metadata.name,
                     uid: .metadata.uid,
                     creationTimestamp: .metadata.creationTimestamp,
                     owners: [.metadata.ownerReferences[]? | {kind,name,uid}],
                     node: .spec.nodeName,
                     phase: .status.phase,
                     images: [.spec.containers[] | {name,image}],
                     statuses: [.status.containerStatuses[]? |
                               {name,containerID,image,imageID,ready,restartCount,state}]}]'
```

**Note:** `app=invoice-api` selects **by labels set by the workload author**, which does not guarantee all Pods belonging to the Deployment are included. When calculating coverage, match `ownerReferences` UIDs and Deployment selectors/ReplicaSet owners, and check for unlabeled Pods/sidecars/init containers. A Pod deleted mid-query causes incomplete results, so collect timestamps and perform bounded retries. On unstarted Pods, `containerStatuses` may be absent and `imageID` unresolved; mark runtime enforcement as `NOT_STARTED/INCONCLUSIVE`.

### 4.6. PodSpec After Defaulting/Mutating Admission Differs from Desired Template

Common valid mutations: admission sets default seccomp, LimitRange supplies resource defaults, sidecar/service mesh injection, image reference rewriting to digest, operator-injected volumes/annotations, service-account token projection. However, a mutating webhook can be misconfigured or compromised: a `privileged` sidecar, a new `hostPath`, or an over-privileged SA token **remains a violation** even when added by admission. Enforce policy **on the post-mutation PodSpec** and inspect active webhook configurations/ownership.

| Source of Difference | Example | Classification |
| --- | --- | --- |
| Kubernetes default | `imagePullPolicy` defaulted by rules at Pod creation | `APPROVED_DEFAULT` if within baseline |
| Mutating webhook | Adds metrics sidecar or config file mount | `APPROVED_MUTATION` if identity/privileges/volumes pass policy |
| LimitRange | Sets default CPU/memory resources | `APPROVED_DEFAULT`, but cross-check final resource limits |
| Service mesh injection | Adds sidecar/init container, ports/iptables per implementation | Review permissions/capabilities/egress and injected image signer |
| Controller rollout | Old revision still running while new revision deploys | `TRANSIENT_ROLLOUT` within SLA; `OVERDUE` if past deadline |
| Manual `kubectl patch` | Modifies image/SA/mount outside Git | `UNAUTHORIZED_DRIFT` without approval |
| Ephemeral debug container | `pods/ephemeralcontainers` subresource used | Incident/time-boxed exception; audit the new container |

Never **strip/alter valid mutations** just to force runtime objects to match source YAML textually. Doing so can break service meshes, telemetry, or identity. Instead of strict text equality, verify **approved equivalence rules and security invariants**.

### 4.7. PodStatus Provides State, Not a Full Copy of PodSpec

In Kubernetes, `status.phase=Running` only indicates that **the Pod is bound to a node and at least one container is running/starting/restarting** per API semantics—it does not prove the app is ready or all security constraints are enforced. `containerStatuses[].state`, `ready`, `restartCount`, `started`, `containerID`, and `imageID` are useful signals. A container with `restartCount>0` may have been recreated; audits must capture the **new `containerID`**. `kubectl describe pod` often exposes events/configs and sensitive names/paths; do not dump it verbatim into public logs.

### 4.8. Init Containers, Sidecars, and Ephemeral Containers Are Also in Runtime Scope

Policies must inspect:

- `.spec.initContainers[]` and `.status.initContainerStatuses[]` (including sidecar-style init containers with `restartPolicy: Always` on supported versions).
- `.spec.containers[]` and `.status.containerStatuses[]` for normal app/sidecar containers.
- `.spec.ephemeralContainers[]` and `.status.ephemeralContainerStatuses[]` when admins use `kubectl debug` under `pods/ephemeralcontainers` permissions.

**Do not inspect only the container named `api`.** A privileged init container or a debug container with out-of-policy host namespaces/mounts can expose node/secret access paths. Ephemeral containers are a dedicated debug mechanism with separate RBAC and admission semantics; their absence from the Deployment template **is not automatically an attack**, but they require audit, approval, and expiry during security attestation.

## 5. Verifying Real `securityContext`: UID, Capabilities, Seccomp, and LSM

### 5.1. Mapping Intent to Runtime Enforcement

| Security Invariant | Kubernetes Intent/PodSpec | Additional Runtime Evidence | Cannot Conclude from YAML Alone |
| --- | --- | --- | --- |
| **Non-root** | `runAsNonRoot: true`, `runAsUser`, `runAsGroup` | Process UID/GID, Linux user namespace mappings, image `USER` | That `USER` in Dockerfile/PodSpec proves all processes are non-root |
| **Not privileged** | `containers[].securityContext.privileged: false` | CRI/container runtime config, effective capabilities/mount/device access | That `privileged: false` prevents calling host control APIs over a socket |
| **No privilege escalation via exec** | `allowPrivilegeEscalation: false` | Linux `NoNewPrivs` on the exact process where available | That `NoNewPrivs=1` strips existing privileges or secrets |
| **Capability restrictions** | `capabilities.drop: [ALL]`, `add` per allowlist | `/proc/<pid>/status` capability sets, CRI OCI spec | Matching `drop ALL` string while ignoring added/ambient/host privileges |
| **Seccomp** | `seccompProfile.type: RuntimeDefault/Localhost` | Runtime OCI spec + `/proc/<pid>/status Seccomp`, seccomp audit/denials | That `Seccomp: 2` proves the right profile or blocks exploit primitives |
| **AppArmor/SELinux** | `appArmorProfile`/`seLinuxOptions` per version | Node LSM enabled/enforcing, process label/profile, audit events | That a YAML field on an LSM-unsupported node means enforcement PASS |
| **RO root filesystem** | `readOnlyRootFilesystem: true` | OCI spec/mountinfo, controlled write-deny test | That every `emptyDir`/PVC/temp mount is also read-only |
| **No host mounts** | `volumes`, `volumeMounts` without `hostPath` | Runtime mount list/source, node scope, policy/CRI info | That a clean volume name means the CSI backend has no risk |
| **No host namespaces** | `hostPID`, `hostIPC`, `hostNetwork`, `shareProcessNamespace`, container namespace settings | Runtime namespace IDs / OCI spec when needed | That `hostNetwork: false` blocks egress |
| **No Docker/CRI control sockets** | No `hostPath` socket mounts, no remote API credentials | Mount inventory + identity/network/API permission review | That `docker.sock` missing from string search is sufficient |

Assurance depth depends on the threat model. A multi-tenant application namespace may require **admission-time deny** plus **selective runtime evidence from a trusted node agent** to confirm enforcement. Never grant an app `privileged` or mount host `/proc` just to run audit tools; doing so expands the attack surface.

### 5.2. `runAsNonRoot` and `runAsUser` Do Not Guarantee All Processes Share One UID

`runAsNonRoot: true` instructs kubelet/runtime not to run the container as root; `runAsUser: 10001` specifies the startup UID where supported. Still, a process can spawn subprocesses, access volumes with different permissions, or switch identities where permitted. With UID user namespaces, container UID 0 may map to a subordinate UID on the host; **non-root on the host** differs from **non-root inside the namespace**. Do not rely on **one** `Uid` value to assume every process/resource in the container is safe. Check image `USER`, PodSpec, CRI/process evidence, and effective DAC/ACLs; restrict root/capabilities/host mounts per security policy.

### 5.3. Never Substitute `docker inspect Config.User` for the Running Process UID

`Dockerfile USER` can specify a name, UID, or be omitted, and startup scripts can switch UIDs. Running `id -u` and `id -g` inside a **harmless sandbox lab** reports the UID of that test command, not necessarily PID 1 or all processes. To verify PID 1 reliably, inspect actual process credentials from **trusted node telemetry** tied to the container ID/PID namespace; never run `kubectl exec -- cat /proc/1/environ` on workloads holding secrets. `exec` also depends on shells/tools installed in the image, so a distroless image lacking a shell does not mean security verification failed.

### 5.4. Linux Capability Sets: Effective, Permitted, Bounding, Ambient

Linux tracks capabilities across multiple sets. For instance, `/proc/<pid>/status` exposes `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, and `CapAmb`; a small current `CapEff` may be **insufficient** if the process can still regain privileges from the permitted set or via exec paths under its configuration. Check policy against the **runtime OCI spec and capability sets** when needed, accounting for kernel/version/UID mappings. A process with `CapEff: 0000000000000000` can still read credentials/files and call HTTP APIs allowed to its UID, so **it does not make an app harmless under RCE**.

If a host/tool provides `capsh`, you can decode an **authorized capability bitmap** to read privilege names; never ship `capsh` in production app Pods to alter privileges. `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, `CAP_NET_ADMIN`, and device/host namespace permissions require dedicated risk assessment, though **banning these capabilities does not substitute for removing the Docker socket** from an app.

### 5.5. Seccomp: "Filter Mode Enabled" Differs from "Right Policy Enforced"

`seccompProfile: RuntimeDefault` provides a runtime baseline, yet default profiles/syscalls can vary across containerd/runc/CRI-O/kernel versions. Linux `Seccomp: 2` in `/proc/<pid>/status` indicates **seccomp filter mode** on the process, without describing the profile contents. A syscall blocked in staging might be unused by the app, or might be newly required after an update. Verify:

- Manifest/PodSpec `type` and (if `Localhost`) that the profile name/path is provisioned on the **right nodes**.
- Kubelet/CRI runtime OCI spec and seccomp status/denial audits where policy allows.
- Functional regressions on actual node/kernel/architectures, not just a one-off startup.
- Safe negative tests in a **platform-approved lab** for banned syscalls; no kernel exploits needed.
- If the workload runs on Windows or a runtime without Linux seccomp support, evaluate against the **OS-specific equivalent** rather than blindly marking `PASS`.

### 5.6. AppArmor and SELinux: Verify Node Support and Enforcement

On Linux, AppArmor/SELinux (distro-dependent) can constrain process behavior via mandatory access control. `securityContext.appArmorProfile` and `seLinuxOptions` are configured per Kubernetes version, yet **whether the node has the profile installed/enforced and proper labels** is a separate question. If a `Localhost` profile is missing or the runtime/LSM lacks support, Pod creation may fail or semantics may vary by version; never mark `LSM_ENFORCED` just because the YAML field exists. A profile in **complain/permissive** mode does not block like enforce mode. Verify using **trusted host policy/audit/denial events** alongside positive tests so you do not break the app.

### 5.7. A Read-Only Root Filesystem Still Permits Writable Volumes

`readOnlyRootFilesystem: true` prevents creating/modifying files in the container's rootfs layer, but **writable `emptyDir`, PVCs, projected secrets per semantics, tmpfs, and custom mounts** can remain writable depending on config. When comparing, join `volumeMounts` by `name` to `.spec.volumes` and evaluate source/mode. If the app needs `/tmp`, provide a bounded `emptyDir`/`tmpfs` rather than mounting the host's `/tmp`. `readOnly: true` on a host secret mount **does not block reading/exfiltration**; `:ro` on a Docker socket **does not restrict Docker API verbs**.

### 5.8. `privileged=false` Is Not Proof Against Host Control-Plane Access

A Pod with `privileged: false`, `allowPrivilegeEscalation: false`, and `runAsUser: 10001` that mounts `/var/run/docker.sock` can still invoke the daemon if socket permissions allow; a rootful daemon holds very high host authority. Audits must therefore inspect for **Docker/containerd/CRI sockets, `hostPath`, and remote Docker TLS/SSH client credentials**, not just Pod `securityContext`. This is why Docker sockets/mounts and Linux privilege controls must be checked separately.

### 5.9. Policy Effectiveness Depends on Exact Version, Runtime, and OS

No single `kubectl` command proves every Linux security mechanism across all platforms. The Kubernetes API reflects desired PodSpec and status; the CRI runtime can expose OCI spec/config per runtime implementation; the Linux host provides kernel evidence but demands **highly sensitive node privileges**. Windows containers use isolation/ACLs/job objects different from Linux, and several Linux fields do not apply. Reports must record **OS, architecture, runtime version, kernel, cgroup version, and LSM mode**—never assume unknown means disabled or enabled.

## 6. High Assurance: Reconciling CRI, `/proc`, and Cgroups on the Node

### 6.1. Why `kubectl get` Alone Cannot Confirm Kernel Enforcement

PodSpec is the control-plane contract, and kubelet/CRI runtime translate that contract into container processes. A node runtime bug, unsupported kernel feature, cluster policy exemption, admission mutation, or unstarted container can leave **expectations unenforced in the way teams assume**. Kernel evidence can include process credentials/capability sets, seccomp mode, namespaces/mountinfo, cgroup CPU/memory/PIDs, and LSM denials. However, this is **node security/platform owner activity**, not a default permission for applications.

### 6.2. CRI Introspection Is a Privileged Tool, Not an Application API

`crictl` communicates with the **Container Runtime Interface** on a node (e.g., containerd/CRI-O). Reading status typically requires accessing a protected runtime socket; anyone holding that socket can hold broad node/container administrative control. **Never mount the containerd/CRI socket into an application Pod to run `crictl inspect`.** If deep verification is needed, deploy a trusted node agent/attestation collector with approved scope, publisher, SA/RBAC/network/LSM, and auditing.

For an authorized operator on a **lab node**, an illustrative read-only pattern is:

```bash
# ONLY ON A LAB NODE managed by the platform owner; never run in an app Pod.
# crictl and CRI endpoint configured; ID verified via runtime/POD mapping.
crictl version
crictl inspect "$RUNTIME_CONTAINER_ID" \
  | jq '{status: .status,
         runtimeInfoKeys: (.info | if type=="object" then keys else [] end)}'
```

**There is no universal `.info.runtimeSpec` schema** across all CRI/runtime versions. Avoid publishing raw `crictl inspect` output: it can reveal mounts, labels, annotations, arguments, paths, and sensitive runtime details. If you lack permissions/node access, keep `NOT_VERIFIED_AT_CRI` and rely on other authoritative evidence rather than mounting the socket into a Pod.

### 6.3. `/proc/<pid>/status` Applies Only to One Specific Process

On an **authorized Linux lab node**, a trusted operator can view non-sensitive fields for a PID already mapped to the container instance:

```bash
# Only after platform owner verifies PID mapping and /proc access rights.
# DO NOT print /proc/<PID>/environ, cmdline, or fd symlinks holding secrets.
grep -E '^(Name|State|Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' \
  "/proc/$HOST_PID/status"
```

**Limitations:** `Uid`/`Gid` show real/effective/saved/filesystem IDs; interpret mappings through user namespaces. `Seccomp: 2` only shows filter mode, not the specific profile. `/proc` may be mounted restrictively (`hidepid`), processes may exit/restart, or the container runtime may sit in another namespace. Correlate PID/Pod UID/`containerID`/node/time before reading; without reliable mapping, **never pick an arbitrary PID as evidence**.

### 6.4. `mountinfo` and Read-Only Must Map to the Right Mount Namespace

On Linux, `/proc/<pid>/mountinfo` describes the process's mount namespace, including rootfs and submounts. `ro`/`rw` can appear in both mount options and filesystem superblock options, and overlayfs/volume mount sources look different from Pod YAML. A `readOnlyRootFilesystem` setup can have an **RO overlay root while `/tmp` is RW** via `emptyDir`; verify within the **exact process mount namespace** instead of running `mount` on the host and treating it as the container's mount table. Do not use `nsenter` or manipulate mount namespaces in production for lab convenience; delegate to approved node agents/forensics tools when needed.

### 6.5. CPU/Memory/PID Cgroups: Account for Cgroup v1/v2 and Systemd

Container resource limits can be reflected by the runtime via **Linux cgroup files**. On typical cgroup v2 setups, `cpu.max` holds quota/period (or `max` if unlimited), `memory.max` holds memory limit bytes (or `max`), and `pids.max` holds the process limit. On cgroup v1, filenames and semantics differ; systemd/Kubernetes may use nested cgroup paths. Collectors must know the **container cgroup path mapped from the PID**, kernel/cgroup mode, and unit conversions—never read `/sys/fs/cgroup/cpu.max` at the host root and treat it as the app Pod's limit.

| Layer | Platform Source | What to Check |
| --- | --- | --- |
| Kubernetes Pod spec | `containers[].resources.requests/limits` | Desired requests/limits, resize policy |
| Kubernetes Pod status | `containerStatuses[].resources` when supported | Currently reported CPU/memory resources configured for the container |
| CRI/OCI runtime | Container config/spec per runtime | Linux resource limits passed to the runtime |
| Linux cgroup v2 | Container cgroup `cpu.max`, `memory.max`, `pids.max` | Kernel-enforced quota/limit **when path and mode match** |
| Monitoring | CPU throttling, OOMKilled, restarts, memory pressure | Operational behavior; does not by itself prove exact configured limits |

**Specifically:** a `cpu: 500m` limit does not mean the container always consumes 0.5 cores; it is a **scheduler/cgroup CPU time/quota ceiling** when enforced. `memory: 256Mi` does not mean RSS stays at 256Mi; limit and usage measure two different quantities. Requests guide scheduling/allocation and **are not hard usage caps** like memory limits.

### 6.6. Even Trusted Node Telemetry Has Limits

Kernel/CRI status is captured at a point in time; an attacker might have read a secret before the snapshot, or a node agent might drop events under load. A runtime process showing `NoNewPrivs=1` does not prove application authorization; a NetworkPolicy blocking TCP egress does not govern a host Docker UNIX socket. Always combine **API policy + runtime evidence + incident/threat intel + least-privilege identity + application tests**.

### 6.7. Never Use Destructive Testing to Prove Security

Never create privileged test containers, attempt `nsenter` into the host, open the Docker socket to spawn new containers, read `/etc/shadow`, or run CVE exploit payloads. In an approved lab, validate **deny policies** using Pod admission dry-runs/fixtures, or harmless file writes inside `emptyDir` or restricted test filesystems. If deep proof of cgroup/seccomp enforcement is needed, platform/security teams perform **non-exploitative** checks on isolated nodes with logging, rollback, and an owner.

## 7. Image Identity: Tags, Manifest Digests, Platforms, and Running Containers

### 7.1. Same Image Tag Does Not Guarantee Same Bytes

`registry.example.com/finance/invoice-api:1.4.2` can be retagged or mirrored; a Pod created at T0 pulls digest D1, while another Pod at T1 pulls D2 even though `.spec.containers[].image` **still reads the same tag**. Thus, verifying "the container is running the approved release" requires linking **approved OCI subject digest → Pod image reference → runtime `imageID`/`containerID`**. Running `docker pull` right now on that tag **does not prove** an older container was created from the same bytes.

```mermaid
flowchart LR
    CI[Trusted CI release] --> D[Approved OCI digest D + platform]
    D --> SIG[Signature/SBOM/provenance verified]
    SIG --> DEP[Deployment image ref and policy]
    DEP --> POD[Pod UID / container ID]
    POD --> IMG[PodStatus imageID / CRI image identity]
    IMG --> COMP{Matches approved subject and platform?}
    COMP -->|yes| NEXT[Continue runtime security evaluation]
    COMP -->|no / unknown| DENY[Drift, hold or investigate]
```

### 7.2. OCI Index, Manifest, and Config Digests Differ

A **multi-platform image index** (manifest list) points to leaf manifests for `linux/amd64`, `linux/arm64`, and other platforms. `imageID` in Kubernetes status has a **CRI/container-runtime-dependent format** that may reference a digest differently than the raw OCI index digest; Docker Engine `.Image` is usually the **image config ID**. Never perform blind string comparisons and flag `MISMATCH` when one side is an index digest and the other is a leaf/config digest. Verification must account for media types, platform/node architecture, and registry descriptor mappings.

| Value | Source | Meaning |
| --- | --- | --- |
| `repo:tag` | Deployment/Compose image reference | Mutable pointer |
| `repo@sha256:INDEX` | OCI registry | Content-addressed digest of index containing platform descriptors |
| `repo@sha256:LEAF` | OCI registry | Manifest digest for one specific platform |
| `sha256:CONFIG` | Docker local image ID / OCI config | Config object; **does not equal manifest digest by default** |
| `status.containerStatuses[].imageID` | Kubelet/CRI | Runtime-reported image identity; format varies |
| `status.containerStatuses[].containerID` | Kubelet/CRI | Container instance ID; changes on restart/recreate |

### 7.3. Safe Commands for Collecting Image Evidence

```bash
# Read-only registry query; image ref provided by lab/CI.
docker buildx imagetools inspect "$IMAGE_REF"

# Raw index/manifest JSON to inspect mediaType/platforms (if an index).
docker buildx imagetools inspect --raw "$IMAGE_REF" \
  | jq '{mediaType, manifests: [(.manifests // [])[] |
       {digest, mediaType, platform}]}'

# Kubernetes: identity of each container instance and current node.
kubectl -n security-lab get pods -l app=invoice-api -o json \
  | jq '[.items[] | {pod: .metadata.name,
                     uid: .metadata.uid,
                     node: .spec.nodeName,
                     containers: [.status.containerStatuses[]? |
                       {name,image,imageID,containerID,ready,restartCount}]}]'
```

Image digests must come from **trusted release records/registry metadata**, not invented from the `sha256sum` of an exported tarball. If the OCI ref is unreachable, `imageID` is missing, or node/arch mismatches, mark **`IMAGE_IDENTITY_INCONCLUSIVE`**—never assume the image is right because "the name contains `1.4.2`".

### 7.4. Image Signatures Do Not Verify Runtime Security Context

An image signed by the right Cosign/Notation publisher with a passing SBOM and scan can still run with `privileged: true`, a Docker socket `hostPath`, broad egress, or root user due to Pod configuration. Conversely, a hardened Pod `securityContext` can still pull from an **untrusted registry/tag**. Release policy must enforce **both** `IMAGE_TRUST_VERIFIED` and `RUNTIME_CONFIG_VERIFIED`, bound to the same **image digest/container instance**. A signature on image D1 does not carry over to D2 merely because the tag matches.

### 7.5. Detecting Rollouts That Haven't Updated the Entire Fleet

The Deployment updated to image D2, yet Pod P1 still runs D1 due to draining, unavailable nodes, or a stalled rollout. Dashboards should show **replica counts per digest/Revision/Node**, not just `latestRelease=D2`. For an actively exploited CVE, policy may forbid Pod D1 from running past an emergency deadline even during a normal rolling update. Even then, never blindly force-delete stateful Pods: coordinate with IR/SRE to protect data and availability.

### 7.6. Verify Signatures and Scans by Subject Without Copying Credentials

If your organization uses Cosign/Sigstore, Notation, SBOMs, SLSA provenance, or vulnerability scanners, the verifier must check the **exact OCI subject digest and publisher identity**. Never run only `cosign tree` or `notation ls` and label it "trusted"; that may only perform signature discovery. Never embed registry credentials, private signing keys, or OAuth tokens in sample shell scripts or drift records. CI should record **verification decision, signer/issuer, trusted-root/policy revision, and subject D** in an appropriately protected system.

## 8. CPU, Memory, PIDs: When Desired and Actual Differ Validly

### 8.1. Distinguishing Request, Limit, Allocation, Utilization, and Enforcement

In Kubernetes, **requests** govern scheduling and resource allocation, while **limits** are consumption ceilings enforced by kubelet/runtime/kernel via their respective mechanisms; CPU throttling and memory OOM have distinct semantics. `status.containerStatuses[].resources` (where supported) reflects the **actual resources configured/recorded by kubelet** for the container, not utilization. `kubectl top` or metrics-server reports **utilization**, which does not prove exact cgroup `cpu.max`/`memory.max` settings.

| Data | Example | What Can Be Concluded? |
| --- | --- | --- |
| Spec CPU request | `100m` | Scheduler capacity planning, not a CPU usage cap |
| Spec CPU limit | `500m` | Desired quota per policy |
| Spec memory request | `128Mi` | Relative scheduling/reservation, not RSS |
| Spec memory limit | `256Mi` | Desired memory ceiling; OOM behavior per cgroup/kernel |
| ContainerStatus resources | Applied by kubelet/runtime, where API/runtime supports | Observed actual resource config; may temporarily differ from spec during resize |
| cgroup v2 `cpu.max` | Quota/period or `max` | Kernel CPU quota on the exact container cgroup |
| cgroup v2 `memory.max` | Bytes or `max` | Kernel memory limit on the exact cgroup |
| `kubectl top`/Prometheus | CPU/memory usage | Consumption behavior, subject to sample interval/lag |
| `restartCount` / `OOMKilled` | Restarts and termination reason | Instability signal; does not imply CPU/memory limits are absent |

### 8.2. Kubernetes Can Change CPU/Memory Without Replacing the Pod Instance

**In-place Pod vertical scaling** for container CPU/memory reached stable status in Kubernetes **v1.35** per official Kubernetes documentation. `spec.containers[*].resources` can hold desired resources updated via the **Pod resize subresource**, while `.status.containerStatuses[*].resources` reflects the resources currently applied/realized under that version's semantics. Kubelet may process resizes asynchronously or require restarts depending on resource/policy, so **spec differing from status within an allowed window** is not automatically an intrusion. Inspect conditions such as `PodResizePending` and `PodResizeInProgress`, generation/timestamps, and `resizePolicy`.

```mermaid
flowchart LR
    OLD[Container running: CPU 250m] --> REQ[Approved resize: desired CPU 500m]
    REQ --> WAIT[Pending/InProgress, kubelet tries apply]
    WAIT --> ACT[status.resources and cgroup match new allocation]
    WAIT --> FAIL[Deferred/Infeasible: review capacity or policy]
    ACT --> DONE[Record actual effective limit and time]
```

**Do not apply a blanket `spec == status` rule across all Kubernetes versions or field types.** Many security fields cannot be updated in-place; changing image/user/hostPath typically requires Pod replacement or carries different constraints. Cluster version documentation governs resize validity and status fields; Windows Pods and certain runtime policies have separate limitations.

### 8.3. Read-Only Command to Inspect Spec/Status Resource Mismatches

```bash
# View authorized data only; does not modify/resize the Pod.
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         uid: .metadata.uid,
         generation: .metadata.generation,
         desired: [.spec.containers[] | {name,resources,resizePolicy}],
         reported: [.status.containerStatuses[]? |
                    {name,containerID,resources,allocatedResources}],
         resizeConditions: [.status.conditions[]? |
           select(.type=="PodResizePending" or .type=="PodResizeInProgress") |
           {type,status,reason,observedGeneration}]}'
```

If `.status.containerStatuses[].resources` is absent on an unsupported version/runtime, **do not interpret `resources={}` as unlimited**. Conclusions must rely on known API support and CSI/runtime/cgroup validation if needed. Having `resources=500m` with usage at `200m` **is not drift**; resource utilization below the limit is normal.

### 8.4. Docker Resources Can Change via Update APIs

Docker Engine exposes certain `docker update` resource options (e.g., CPU/memory/PIDs depending on version), so current `.HostConfig`/cgroups can differ from the Compose file used when the container was created. To verify **authorization**, inspect Docker API audit/event logs, CI/change records, and current `HostConfig`. Never modify running lab containers to induce drift unless requested; build configuration/policy engine fixtures instead of performing resource attacks.

### 8.5. PIDs, Ephemeral Storage, and OOM Must Be Checked Separately

`pids_limit`/cgroup `pids.max` caps task/process counts per policy; Kubernetes PID limits may be configured at node/kubelet or workload level depending on implementation—never assume every Pod automatically has a per-Pod `pids.max` from YAML. `emptyDir` size and ephemeral storage pressure can fill node disks; `readOnlyRootFilesystem` does not bound writable volumes. `OOMKilled` and restart loops may indicate legitimate workload sizing needs or DoS; **never remove memory limits** just to make dashboards green—require SRE/Security review.

### 8.6. Never Treat a Single Resource Metric as Compliance

On a cgroup v2 node, `memory.max=max` read from the **wrong cgroup path** does not prove a real container lacks a memory limit; `cpu.max` after an in-place resize may update at a slightly different time than `PodStatus`. Collect the exact node/container ID/path, timestamp, and source trust; if the data plane/node is inaccessible, record `ENFORCEMENT_NOT_VERIFIED` and let policy decide whether to hold/review rather than closing the finding.

## 9. Network and Host Namespaces: PodSpec, Policy, CNI, and Actual Traffic

### 9.1. `hostNetwork: false` Is Not an Egress Reduction Policy

A Pod without `hostNetwork` can still call the Internet or internal services depending on CNI/network rules. Kubernetes **NetworkPolicy** largely operates on Pod selectors, namespace selectors, IPs/CIDRs, and ports at L3/L4 when supported by the CNI; it does not inspect OAuth scopes, HTTP methods, or request payloads. **Seeing `hostNetwork=false` alone does not prove lateral movement, SSRF, or exfiltration is blocked.**

### 9.2. Distinguishing Network Configuration Across Four Layers

| Layer | Evidence | Limitations |
| --- | --- | --- |
| PodSpec | `hostNetwork`, `dnsPolicy`, `hostAliases`, container ports | Intent only; `containerPort` does not open firewalls/ports |
| Kubernetes NetworkPolicy objects | `podSelector`, `policyTypes`, ingress/egress rules | API objects do not prove CNI enforcement; allow rules are additive |
| CNI/service mesh policies | Plugin-specific policies, L7 auth/identity/tunneling | Semantics vary; proxy injection can mutate Pods |
| Runtime flow tests/telemetry | Approved source/destination ALLOW, forbidden DENY, flow logs | Must verify identity, time, NAT/mesh paths; timeouts may reflect server failures |

### 9.3. NetworkPolicies Have Additive Allow Rules

One `default-deny` policy selecting a Pod alongside another `allow-all-egress` policy also selecting that Pod can defeat the intended deny. Never compare a single policy object against Git without checking **all policies selecting the Pod**, namespace labels, CNI support, service mesh, and host/node traffic exceptions. When verifying, run **positive tests** to allowed gateways/DBs and **negative tests** to forbidden mock endpoints in the lab namespace, paired with **CNI flow evidence** if available. Never send real SSRF or exfiltration payloads.

### 9.4. Service Mesh Mutations Alter Both PodSpec and Packet Paths

Sidecar injection can add containers, init rules, ports, volumes, env vars, and CNI/eBPF traffic interception depending on the mesh. A Pod with a clean `securityContext` for the app can still inherit new risks from an injected sidecar image or out-of-policy init privileges. Inspect the **effective PodSpec** post-admission, image digests/identities of every container, and runtime flow behavior; do not strip a sidecar just to make `PodSpec` match raw YAML if it is authorized and required for traffic policy.

### 9.5. Docker Network Inspect Does Not Prove API Authorization

Docker `HostConfig.NetworkMode` and container `NetworkSettings` confirm bridge/host/none modes and assigned IPs/ports; they do not verify whether a container can reach a secret manager or holds overly broad cloud/IAM credentials. An app on a bridge network can still call Docker Engine over a mounted UNIX socket invisible to TCP NetworkPolicies. Always review **filesystem API endpoints, network credentials, egress policies, and backend authorization**.

### 9.6. Network State Drift Can Stem from Label/Namespace Changes

Even when a Pod does not change, namespace labels, Service selectors, NetworkPolicy selectors, gateway configs, CNI versions, or policy modes can shift. Compliance dashboards must not re-evaluate only on image digest changes; trigger re-evaluation on **policy/label/config changes**, CNI upgrades, and observability agent failures. A passing negative test at T0 does not prove enforcement at T1 after another policy is added.

## 10. Volume Mounts, Host Filesystem, and Writable Paths: Source-to-Target Tracing

### 10.1. Mounts Are Part of Authority, Not Minor Technical Details

A Pod with the right image, UID, and capabilities still poses a severe vulnerability if it mounts `/var/run/docker.sock` or `/root/.ssh` via `hostPath`. Trace **`spec.volumes[].name` → `containers[].volumeMounts[].name` → source type/path → `readOnly`/`mountPropagation` → runtime mount target**. For Docker, compare Compose `volumes`/`tmpfs` with Engine `.Mounts`. Evaluate both **read confidentiality** and **write integrity**: `readOnly` does not prevent reading private keys or invoking a UNIX socket API if permissions allow.

| Volume/Mount Type | Appropriate App Intent | Risks to Check During Runtime Verification |
| --- | --- | --- |
| `emptyDir` | Temporary Pod-scoped files with size limit | Writable area despite RO rootfs; disk/memory exhaustion, cleanup |
| ConfigMap | **Non-secret** config, read-only | Accidentally holds passwords? Config version updated / mount refresh semantics? |
| Secret/projected | Necessary, narrowly scoped credentials | Process can read/exfiltrate; rotation/TTL/audience, SA/RBAC |
| PVC/CSI | App/stateful data via managed storage | Backend credentials/driver permissions, encryption, access modes, cross-tenant risk |
| Docker named volume | Persistent service container data | Storage ownership/ACL/driver; mounted only on the right container? |
| Docker bind mount | Curated, reviewed file/path on daemon host | Actual source, daemon context, symlinks, RW/RO, secret/host data |
| Kubernetes `hostPath` | Exception for trusted node agents | Admin sockets, node identity, host data/privileges; deny in app namespaces |
| Docker/runtime socket | Strictly scoped trusted admin/agent per policy | Rootful Docker API carries host-level authority; `:ro` does not filter API methods |
| `tmpfs` | Temporary work files/secrets per threat model | Memory pressure, file permissions, data lifetime, writable mount |

### 10.2. PodSpec Volume Names Do Not Reveal the True Data Source

A volume named `logs` might be an `emptyDir`, `hostPath: /var/log`, or a CSI volume depending on its source definition. Likewise, `mountPath: /app/config` does not prove files come from a safe ConfigMap; you must resolve the `volume.name` mapping. A `hostPath` volume can mount `/safe-data` inside the container while still pointing to `/var/run/docker.sock` or `/etc/kubernetes` on the node; therefore, **grepping target `mountPath` values alone** will miss it. Types like `DirectoryOrCreate` or `FileOrCreate` also have the side effect of creating paths during kubelet Pod setup.

### 10.3. Read-Only Rootfs Does Not Mean Nothing Is Writable

A Pod with `readOnlyRootFilesystem: true` still allows writes to `emptyDir`/PVCs at `/tmp`, `/cache`, or `/app/data`. Verifiers should separate **root filesystem mount status** from **writable exceptions** and verify writable mounts match allowlists, capacities, and ownership. If an app needs `/tmp`, grant an `emptyDir` with `sizeLimit` or an appropriate `tmpfs`—never switch to `privileged` or mount host `/tmp` just to make it work. If rootfs is RO yet a volume mounts `/var/run/docker.sock`, you must **DENY based on authority**, never PASS because rootfs is RO.

### 10.4. Safe Metadata Inspection on an Existing Pod

```bash
# Read-only, in an authorized/lab namespace; does not print secret contents.
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         uid: .metadata.uid,
         node: .spec.nodeName,
         volumes: [(.spec.volumes // [])[] |
                    {name,
                     types: (keys | map(select(. != "name"))),
                     hostPath: (if .hostPath then {path: .hostPath.path,
                                                type: .hostPath.type} else null end)}],
         appMounts: [.spec.containers[] |
                     {name, mounts: [(.volumeMounts // [])[] |
                                     {name,mountPath,readOnly,mountPropagation}]}],
         initMounts: [.spec.initContainers[]? |
                      {name,mounts: [(.volumeMounts // [])[] |
                                    {name,mountPath,readOnly,mountPropagation}]}]}'
```

`hostPath` paths themselves can reveal tenant names or infrastructure layout; keep outputs in an authorized artifact store. **Note that `readOnly: null`** when omitted defaults to `false`, not `true`. Also inspect **ephemeral containers** and service-mesh/init injected volumes per API version. With high node privileges, runtime mounts can be cross-checked against `/proc/<pid>/mountinfo`, but apps must never receive host `/proc` or CRI sockets for audit purposes.

### 10.5. Mount Synchronization Is Another Dimension of Drift

ConfigMap/Secret mounted volumes have **update semantics** different from image-baked files or env vars; env vars injected at process start generally **do not auto-update** when a Secret changes. `subPath` mounts of ConfigMaps/Secrets carry separate update limitations. If a team updates a Secret/ConfigMap in the API while an old process retains old values, that represents **stale effective configuration** requiring a rollout/reload per contract. Still, **never read/print raw Secret values to verify**: use **versions, checksums of non-secret configs, provider rotation audits, or application health/behavior** without exposing credentials.

### 10.6. `hostPath` Is Blocked by PSA Restricted Policy, Yet Exceptions Must Be Audited

Kubernetes Pod Security Standards `Baseline` and `Restricted` forbid `spec.volumes[*].hostPath` for normal workloads. `Pod Security Admission` in `enforce` mode rejects violating Pods; `warn`/`audit` **do not block**. A namespace for node agents may be exempted, so reports must record **namespace coverage, exception owners, path/mode/node scope, and existing Pods**; admission policies do not delete pre-existing Pods. Combining static CI checks on GitOps templates with runtime inventory confirms **no unauthorized `hostPath` remains**.

### 10.7. Never Equate the Host Filesystem with Container Ephemeral Storage

For bind mounts, `docker inspect .Mounts[].Source` refers to a path on the **daemon host**, which may be a remote Linux node or a Docker Desktop VM/file-sharing bridge. `.Mounts[].Type=volume` does not automatically guarantee encryption or tenant isolation (review the driver/backing store). Kubernetes `hostPath` depends on the **scheduled node**; identical YAML on node A and node B can expose completely different bytes. Capture **host/CSI backend identity** and avoid assuming identical paths mean identical content.

## 11. ServiceAccounts, Secrets, and Environment: Verifying Privileges Without Leaking Data

### 11.1. `automountServiceAccountToken: false` Is One Signal, Not Full Identity Posture

Applications that do not call the Kubernetes API should consider `automountServiceAccountToken: false` to avoid auto-mounting tokens. However, a Pod may still receive **Secret volumes/env, cloud workload identity tokens, sidecar identities, or KMS/SSH credentials**, or be permitted to call privileged internal APIs. Inventory all **identity sources** and effective permissions—never assume "no ServiceAccount token" means no credentials. A Pod's `serviceAccountName` still defaults to `default` even when `automountServiceAccountToken` is `false`.

### 11.2. Comparing Desired Credential Scope Against Actual Mounts/References

| Evidence | What It Shows | What Not to Do |
| --- | --- | --- |
| Deployment/PodSpec `serviceAccountName` | K8s identity bound to the Pod | Assume low privilege from SA name without checking RBAC |
| `automountServiceAccountToken` | Token projection rule on spec/SA | Treat `false` as proof all credentials are removed |
| Container `env[].name`, `valueFrom` kind | Metadata of env vars/secret references | Print `env[].value` or full `env` containing plaintext secrets |
| `volumes[].secret` names | Whether a Secret mount exists/is declared | Dump `kubectl get secret -o yaml` into CI artifacts to check |
| RBAC/IAM audit | Which APIs a service/user can call and when | Check only `get secrets` while ignoring Pod creation/exec rights |
| Runtime network/credential use | Anomalous calls to DB/cloud/registry | Log raw Authorization headers or client private keys |

### 11.3. Command to Inspect Environment Variable Names (Without Values)

```bash
# Metadata-only view; does not output env.value or Secret contents.
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         serviceAccountName: .spec.serviceAccountName,
         automountServiceAccountToken: .spec.automountServiceAccountToken,
         containers: [.spec.containers[] |
           {name,
            environmentNames: [.env[]?.name],
            envFromKinds: [(.envFrom // [])[] |
              {configMapRef: (.configMapRef != null),
               secretRef: (.secretRef != null)}]}]}'
```

**`automountServiceAccountToken: null`** means it was not explicitly set on the PodSpec; effective behavior depends on the ServiceAccount and Kubernetes defaults. Never convert `null` into `false` just to make dashboards look clean. **Environment variable names** themselves can be sensitive metadata in some organizations; avoid indefinite retention or public disclosure. For `docker inspect`, exclude `.Config.Env` as it can contain raw secrets.

### 11.4. API Secrets Updated While Processes Still Use Old Credentials

Rotation may involve a **new secret version** plus an **app reload/restart**, or dynamic tokens refreshed by an SDK. When an unchanged PodSpec has its old credential revoked, 401/403 errors can appear; conversely, a process may keep using a leaked long-lived token even after the secret manager issues a new version. Check **rotation version/last refresh/provider audits**, API behavior, error rates, and old-credential revocation **without printing credentials**. "Desired" state in the secret manager and "identity actively used by the process" are two layers that must be linked.

### 11.5. Indirect Permissions Bypassing `get secrets` Checks

A Kubernetes principal denied `get secrets` but granted **create Pod with SA/Secret mount**, patch Deployments, or `exec/ephemeralcontainers` still has a path to read/abuse data through workloads. Always review **RBAC verbs/subresources, admission controls, and workload identity permissions** alongside PodSpecs. Never run `kubectl auth can-i` as an unprivileged identity and conclude the app principal also lacks access; impersonation requires authorization and must be run by a trusted RBAC auditor.

### 11.6. Container Environments Can Change Post-Start Unreflected in PodSpec

An app may fetch config from remote feature flags, DBs, or secret providers, or alter environment variables **internally within the process**. Kubernetes PodSpec only records process-creation intent and cannot prove the values **actually used by the app at T1** when dynamic config exists. Prefer exposing a **safe configuration endpoint** returning only policy revisions/hashes of non-secret config and health checks (no raw ENV), linked to the release commit and Pod UID. Never expose a public `/debug/env` endpoint, which commonly leaks secrets.

### 11.7. Sidecar Identities and Injected Volumes Must Be in Scope

Service meshes, metrics agents, and secret injectors can add sidecar/init volumes, tokens, or sockets at Pod admission. Even when legitimate, they carry sensitive authority; policies must verify signers, image digests, SAs, and volume scopes for **every container**. A sidecar sharing an `emptyDir` with the app can read data the app writes; a read-only rootfs on the app does not protect data on shared writable volumes. Audit mutating webhook versions, workload opt-ins, and secret data minimization.

## 12. Building Security-Meaningful Drift Detection Rules

### 12.1. Pure "Desired Equals Actual" Rules Produce Both False Positives and False Negatives

Text diffs trigger false alarms on field ordering/defaults while missing shifts in **effective runtime privileges** or external API credentials. Express policies as **assertions backed by layered evidence sources**:

```text
ASSERT: Production Pods must run an approved image digest and platform.
  Intent: signed release record + deployed Pod image ref.
  Observed: Pod imageID + registry OCI manifest mapping + node architecture.

ASSERT: Application processes must not have host control-plane capabilities.
  Intent: no hostPath, docker.sock/CRI socket, privileged modes or remote admin credentials.
  Observed: PodSpec + runtime mounts + IAM/network authority review.

ASSERT: Runtime privilege escalation is disabled.
  Intent: allowPrivilegeEscalation=false, capabilities.drop=ALL, seccomp RuntimeDefault.
  Observed: admitted PodSpec + trusted CRI/kernel evidence when required.

ASSERT: Memory/CPU limits are appropriate and enforced.
  Intent: resource requests/limits, resize policy.
  Observed: status.resources + container cgroups + approved resize state.
```

### 12.2. Sample Runtime Drift Policy Contract (Not an Executable CRD)

```yaml
# Conceptual logic; not a Kyverno/Gatekeeper/OPA/CEL schema.
policy_id: invoice-api-runtime-trust-v1
environment: production
scope:
  namespace: finance
  workload_controller: deployment/invoice-api
  include_containers:
    - app
    - sidecars
    - init
    - ephemeral
desired_source:
  approved_git_commit: REPLACE_WITH_PROTECTED_RELEASE_COMMIT
  rendered_manifest_digest: REPLACE_WITH_VERIFIED_HASH
  image_manifest_or_index_digest: REPLACE_WITH_APPROVED_OCI_DIGEST
runtime_invariants:
  run_as_non_root: true
  privileged: false
  allow_privilege_escalation: false
  read_only_root_filesystem: true
  drop_linux_capabilities: ALL
  seccomp_profile: RuntimeDefault
  forbid_host_pid_ipc_network: true
  forbid_hostpath: true
  forbid_docker_containerd_cri_sockets: true
  restrict_service_account_token: true
  require_expected_mounts: true
  require_resource_limits: true
evidence:
  required_sources:
    - approved_release
    - admitted_pod_spec
    - pod_status
    - runtime_inventory
  freshness: ORG_DEFINED
  match_by:
    - pod_uid
    - container_id
    - node
    - platform
    - observation_time
allowed_transitions:
  rollout_grace_period: ORG_APPROVED_DURATION
  in_place_resize: VERIFY_BY_KUBERNETES_VERSION_AND_STATUS
exceptions:
  require_owner: true
  require_approver: true
  require_expiry: true
  require_exact_scope: true
failure_behavior:
  missing_runtime_status: INCONCLUSIVE
  identity_mismatch: DENY
  unsafe_host_mount: DENY
  scanner_error: FAIL_CLOSED_OR_REVIEW
```

`ORG_DEFINED`/`REPLACE_WITH_*` are placeholders, not real data; an illustrative policy contract **does not by itself enforce** Kubernetes. Implementation requires translating it into a **typed policy language** with test suites and protected policy repositories/owners. Never allow app developers to edit `require_runtime_inventory` or exception allowlists in the same PR without security review.

### 12.3. Classifying Drift by Impact and Cause

| Status | Signal | Action |
| --- | --- | --- |
| `MATCH_VERIFIED` | Identity, status, and invariants match; complete evidence | Can PASS within recorded scope/timestamp |
| `APPROVED_DEFAULT_OR_MUTATION` | Default/sidecar mutation falls within allowlist | PASS with explanation; monitor policy changes |
| `TRANSIENT_ROLLOUT` | Old Pod terminating within permitted window | Track deadline; do not auto-treat as compromise |
| `APPROVED_RESIZE_IN_PROGRESS` | CPU/memory resizing via supported API | Monitor status/conditions and actual cgroup |
| `UNAUTHORIZED_SECURITY_DRIFT` | Out-of-policy privileged/hostPath/caps/root/SA/image | DENY/escalate and contain according to risk |
| `DEPLOYMENT_NOT_CONVERGED` | New desired generation while old Pods persist | Investigate controller/health/rollout; review risk |
| `RUNTIME_ENFORCEMENT_MISMATCH` | API spec is compliant, but node/kernel fails to apply constraint | Security incident/bug triage; isolate node per policy |
| `COVERAGE_GAP` | Missing permissions to inspect node, sidecar, or namespace | `INCONCLUSIVE`; legitimately expand audit coverage |
| `EVIDENCE_STALE` | Snapshot precedes change, Pod restart, or root rotation | Re-collect on exact instance; never reuse stale PASS |
| `VERIFIER_ERROR` | JSON parser or runtime API failure | Fail closed or manual review; **never report 0 findings** |

### 12.4. Every Rule Needs `expected`, `observed`, `source`, `time`, and `confidence`

A credible `privileged=false` result must record **container name/ID**, expected value, admitted PodSpec, runtime OCI config (if required), node/OS, tool/policy version, observation timestamp, applicability, and owner. If only the template is known to have `false`, record `SPEC_PASS`, never `ENFORCEMENT_PASS`. Every exception requires **risk owner, exact workload/namespace/node/digest scope, expiration, compensating controls, and recheck triggers**.

### 12.5. Verification Paths Must Be Independent of the Evaluated App

If an application supplies its own JSON `"myRuntimeSecure":true`, an attacker with RCE in the app can forge the report. Rely on **the Kubernetes API, trusted node/CRI attestation, admission policy logs, registry provenance, and independent cloud audits**. Runtime agents themselves can be targets; protect agent images/privileges/identities and authenticate telemetry transport. Never pass raw Docker/CRI sockets into an app for self-checking, as that **opens host control paths** contrary to the goal.

## 13. Periodic Verification Workflow and Responding to Configuration Drift

### 13.1. Measurement Loop: Collect, Normalize, Compare, Classify, Remediate, and Re-Verify

```mermaid
flowchart TD
    A[Approved release and security baselines] --> B[Collect desired/rendered templates]
    B --> C[Collect live controller and admitted Pod specs]
    C --> D[Collect status, imageIDs, container IDs, node metadata]
    D --> E[Optional trusted CRI/kernel/CNI evidence]
    E --> F[Normalize fields, versions, selectors and identity]
    F --> G{Evidence fresh, complete, same instance?}
    G -->|No| HOLD[INCONCLUSIVE: retry or review]
    G -->|Yes| H{Security invariants satisfied?}
    H -->|Yes| PASS[PASS in recorded scope]
    H -->|Allowed transition| GRACE[Monitor rollout/resize deadline]
    H -->|No| DENY[Drift alert, block or contain]
    DENY --> J[Root cause and approved remediation]
    J --> C
```

**Do not build an automated comparator that only returns `true/false`.** The system must capture **missing sources**, **observation time**, **Pod types**, **policy revision**, **exceptions**, and **risk level**. For internet-exposed, high-privilege services, `INCONCLUSIVE` may require **holding release/failing closed**; for a read-only inventory report, it can queue retries/alerts without falsely reporting "fully compliant".

### 13.2. Define Baseline and Collection Scope Before Running

Minimum inventory scope: namespaces, Deployments/StatefulSets/DaemonSets/Jobs/CronJobs, standalone Pods, all containers (main/init/ephemeral), registries/platforms, Docker Engine contexts, nodes, CNI/CSI, admission/webhook policies, and known exceptions. Avoid relying solely on a single label selector unless label coverage is guaranteed. An unowned standalone Pod can still run under a privileged identity in the namespace; build inventory by **namespace + ownerRefs + selector/SA**.

### 13.3. Event Triggers Outperform Daily Scans Alone

| Trigger | What to Re-Evaluate | Why |
| --- | --- | --- |
| GitOps merge/promotion | Rendered manifests vs. approved commit, policy gates | Before config reaches the cluster |
| Deployment/ReplicaSet/Pod events | Generation/UID/revision/PodSpec/PodStatus | New/recreated Pods can alter image/sidecar/security context |
| Mutating/admission webhook version | Defaulted/injected fields and failure behavior | Effective PodSpec changes even without Git edits |
| `docker compose up`/recreate/update | `.HostConfig`, `.Config`, `.Mounts`, `.State` | Container instance differs from desired; resource limits changed |
| Kubernetes resize request | Desired vs. status vs. cgroup CPU/memory | Avoids false drift alerts while resize is pending |
| Node/CRI/kernel/CNI/LSM upgrade | Runtime enforcement/security assumptions | `RuntimeDefault` seccomp, egress, and cgroups semantics can change |
| Secret/IAM/SA/RBAC rotation | Identity/privileges and app refresh | Credential exposure can widen or app may retain stale tokens |
| OCI tag/registry signature/KEV update | Image trust/affected status | Updated digest/tag/trust/vulnerability intelligence |
| Security incident/IR containment | Host mounts, privileges, policies, `imageID`, evidence | Confirms controls are deployed across all affected workloads |

### 13.4. Scoping Collector Privileges So the Audit Tool Doesn't Become a Vulnerability

Reading Kubernetes Pods/Deployments in a namespace can use narrow `get/list/watch`, yet **reading full PodSpecs can expose env literals, secret names, and host paths**. Docker CLI against a rootful daemon socket holds immense power—**never grant it to an untrusted parser Pod**. CRI/host `/proc` requires a dedicated trusted node agent with restricted egress, signed images, and auditing. Push **summarized results** into dashboards with redaction/retention rather than dumping full `docker inspect` or `kubectl get pods -o yaml` into public CI logs.

### 13.5. Verify Evidence Freshness Instead of Trusting "Last Scanned PASS" Forever

Every PASS must carry a TTL/freshness appropriate to the control. For image digests/static signatures, content-addressed subjects do not mutate, yet **trust roots, revocations, and CVE intelligence** can change. For runtime permissions/mounts, a Pod restart, ephemeral debug container, or node rollout invalidates an old PASS **immediately**. Cache evidence keyed by **Pod UID + `containerID` + node + policy revision + observation timestamp**, never by Deployment name or tag alone.

### 13.6. Handling Drift: Act by Severity and Runtime State

- **Critical/privilege escalation:** Pod granted `privileged`, host Docker/CRI socket, kubelet secret `hostPath`, or unknown-publisher image → block rollout/new creations; triage/contain per IR policy.
- **Security configuration mismatch:** Missing seccomp/no-new-privileges, undropped caps, or out-of-policy writable rootfs → fix templates/admission, perform controlled rollout, and re-check runtime; avoid direct Pod edits that create unmanaged state.
- **Operational drift:** Resource limits differ from desired due to VPA/resize or approved hotfix → record source/change approval, expected transition window, and monitor without treating it as an intrusion.
- **Unknown:** Unobservable node/CRI or parser error → flag as a coverage issue; never default to safe.
- **Policy-approved exception:** Approved privileged node agent → verify exact workload/namespace/image digest/node/path scope, owner, and expiry; re-check on triggers.

### 13.7. Prevent Reconcilers from Causing Availability Loops

GitOps continuously reapplying a Deployment while a valid operator/Autoscaler updates a field can trigger a **reconciliation loop**. With in-place resource resizing, forcing Pod resources back to Git text without accounting for VPA/resize workflows can cause thrashing or restarts. Define **field ownership** using server-side apply/`managedFields` where applicable, plus policies for dynamic fields and approvals for hotfixes. When drift is a genuine violation, **fix the source of intent and rotate/recreate via the controller**, rather than only patching live state.

## 14. Lab A — Comparing Docker Security Baseline Against Running Containers (Harmless Data Only)

### 14.1. Objective and Safety Requirements

This lab creates **two small Alpine containers—unprivileged, with no `hostPath`, no secrets, and no network**—to examine the difference between a **declared read-only rootfs** and a **still-writable runtime rootfs**. The goal is inspecting **Docker Engine metadata** and spotting a missing flag, without performing exploits or container escapes. Run only on a **lab Docker daemon under your control**—never on a production runner/host or unverified remote Docker context.

Effective test pair:

| Fixture | Desired Security Invariant | Configuration Under Test |
| --- | --- | --- |
| `runtime-ok` | Non-root, read-only rootfs, `cap_drop=ALL`, no-new-privileges | All test flags present |
| `runtime-drift` | Must also have read-only rootfs | **Intentionally omits `--read-only`** in lab only; no host mounts/secrets |

### 14.2. Preflight and Starting Both Test Containers

```bash
# ONLY on a lab machine whose Docker context has been independently verified.
docker context show
docker version --format '{{.Client.Version}}'

# Pull benign test image authorized by your team.
# For full reproducibility, replace tag with a team-verified OCI digest.
docker pull alpine:3.21

# Baseline; no Docker socket, no host mounts, not privileged.
docker run --rm -d --name runtime-ok \
  --network none \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  alpine:3.21 sleep 600

# Negative fixture differing in one attribute: NO --read-only.
# Container remains non-root, network none, no host/daemon mounts.
docker run --rm -d --name runtime-drift \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  alpine:3.21 sleep 600
```

If `runtime-ok`/`runtime-drift` already exist, choose **distinct lab names** rather than touching someone else's containers. `--rm` removes only the test container upon stop and never deletes external images/volumes. Both commands still require Docker permissions on the host; users lacking Docker access **must not be added to the `docker` group just to bypass security policy**. `sleep 600` is a harmless, network-less process; if testing takes longer, there is no need to re-run repeatedly.

### 14.3. Inspecting Engine Metadata and Rootfs Flags

```bash
for name in runtime-ok runtime-drift; do
  docker container inspect "$name" --format \
    'Container={{.Name}} ID={{.Id}} Running={{.State.Running}} User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}} NetworkMode={{.HostConfig.NetworkMode}}'
done
```

**Expected:** `runtime-ok ReadonlyRootfs=true`, `runtime-drift ReadonlyRootfs=false`; all other fields match the test baseline. Inspect `.Mounts` on both if you want to prove no host bind paths exist. Checking Docker Engine config **is not direct proof** of syscall/kernel enforcement or image provenance; this lab verifies reconciling one specific control.

### 14.4. Negative File-Behavior Test Without Touching the Host

Neither container **mounts any host path**. Inside the sandbox, you can run an innocuous team-approved file-write check inside the container:

```bash
# Tests RootFS write semantics, NOT the Docker socket.
# Alpine /tmp is normally user-writable; neither fixture
# declares a tmpfs/volume mount at /tmp.
docker exec runtime-ok sh -c \
  'if printf demo >/tmp/safe-runtime-fixture 2>/dev/null; then echo UNEXPECTED_WRITE; exit 1; else echo WRITE_DENIED; fi'

# Fixture runtime-drift has an RW rootfs so it can write a benign file in /tmp.
docker exec runtime-drift sh -c \
  'printf demo >/tmp/safe-runtime-fixture && echo WRITE_ALLOWED_ON_RW_ROOTFS'
```

Here is a key technical subtlety: **`readOnlyRootFilesystem=false` does not mean every path is writable by UID 10001**, because DAC/ACLs can still deny writes. In these Alpine fixtures, `/tmp` normally allows writes for non-root UIDs and no extra tmpfs/volume is mounted, so the expected observation is **`runtime-ok` denies the write and `runtime-drift` allows it**. If results differ, check image version, mount list, permissions, and container instance before concluding. To verify rootfs configuration, combine **`HostConfig`/OCI mount flags** with meaningful tests rather than relying on a write-denied test at `/` that might fail purely due to UID. Never switch test containers to root or privileged just to force a test to pass.

### 14.5. Cleaning Up Exactly the Two Lab Containers

```bash
# Stop only the two fixtures you created in the lab.
docker stop runtime-ok runtime-drift
```

With `--rm`, Docker deletes the test containers once stopped. Never run wildcards like `docker rm -f $(docker ps -aq)` or purge all volumes/images to clean up a lab; that can destroy other containers/data on the daemon. If the context turns out to be production, **stop immediately and alert the platform owner** without making further host changes.

### 14.6. Lab A Results Table

| Check | Expected `runtime-ok` | Expected `runtime-drift` |
| --- | --- | --- |
| NetworkMode | `none` | `none` |
| User | `10001:10001` | `10001:10001` |
| Privileged | `false` | `false` |
| ReadonlyRootfs | `true` | **`false`: DRIFT** |
| CapDrop | `[ALL]` | `[ALL]` |
| No-new-privileges | Present in `SecurityOpt` | Present in `SecurityOpt` |
| Host mounts | None | None |
| Container ID | Distinct ID | Distinct ID |
| Image provenance | Unverified when using `alpine:3.21` tag alone | Unverified when using tag alone |

Never convert an expected row into an **observed PASS** without executing the commands. If you lack Docker access or the image registry is unavailable, record `NOT_RUN`/`INCONCLUSIVE` and perform a **paper fixture review**; lesson authors do not execute live Docker commands.

## 15. Lab B — Kubernetes: Reconciling Deployment, ReplicaSet, PodSpec, and PodStatus

### 15.1. Lab Prerequisites and Zero-Risk Rules

This lab uses only **read-only Kubernetes API commands** in an authorized `security-lab` namespace containing a sample `invoice-api` Deployment or team-provisioned equivalent. If the Deployment/Pod is missing or RBAC is unavailable, **do not create a production-like app yourself** to "fill the gap"; perform a dry-run/static exercise and mark `NOT_RUN`. Never run `kubectl exec -- env`, `kubectl get secrets -o yaml`, `hostPath`/privileged Pods, or `kubectl debug` against apps with real data.

Learners must select the **approved Git revision** and expected image digest from lab release records; never guess them from a tag name. If you only have a Git manifest without knowing the real CI release, mark `APPROVED_COMMIT_NOT_VERIFIED`.

### 15.2. Step 1 — Lock Cluster Identity and Scope

```bash
# READ-ONLY preflight; does not modify the cluster.
kubectl config current-context
kubectl version --client
kubectl -n security-lab get deployment invoice-api
kubectl -n security-lab get rs -l app=invoice-api
kubectl -n security-lab get pods -l app=invoice-api -o wide
```

Context name alone does not prove a cluster is non-production; verify **cluster UID/endpoint and namespace owner** per team procedure. `get rs -l app=invoice-api` may miss ReplicaSets with different labels; when scoring audit coverage, correlate UID/`ownerReferences` and controller selectors. Do not pass `-A` without permission.

### 15.3. Step 2 — Has the Deployment Template Converged?

```bash
kubectl -n security-lab get deployment invoice-api -o json \
  | jq '{controller: .metadata.name,
         controllerUID: .metadata.uid,
         generation: .metadata.generation,
         observedGeneration: .status.observedGeneration,
         desiredReplicas: .spec.replicas,
         updatedReplicas: .status.updatedReplicas,
         availableReplicas: .status.availableReplicas,
         expectedImages: [.spec.template.spec.containers[] |
           {name,image}],
         podSecurityContext: .spec.template.spec.securityContext}'
```

If `observedGeneration` lags behind `generation`, do not conclude the controller has processed the new manifest. If `updatedReplicas` is incomplete, classify as **rollout in progress** or **stalled**, and check events/status with timestamps; security policy may still require blocking old Pods carrying dangerous privileges. Do not run `kubectl rollout restart` in a read-only lab to force convergence.

### 15.4. Step 3 — Map Each Pod to Its Owner and Container Instances

```bash
kubectl -n security-lab get pods -l app=invoice-api -o json \
  | jq '[.items[] |
    {podName: .metadata.name,
     podUID: .metadata.uid,
     resourceVersion: .metadata.resourceVersion,
     node: .spec.nodeName,
     ownerRefs: [.metadata.ownerReferences[]? | {name,uid,kind}],
     creationTime: .metadata.creationTimestamp,
     desiredContainers: [.spec.containers[] |
       {name,image,securityContext,resources}],
     runtimeContainers: [.status.containerStatuses[]? |
       {name,containerID,imageID,ready,restartCount,state,
        resources,allocatedResources}]}]'
```

In real reports, **trim output further** to policy-relevant fields and omit full labels/annotations. Pods with different labels or deleted mid-query must be handled via **retries/coverage inventory**. `status.containerStatuses.resources` may be absent on unsupported cluster versions/CRIs; never report "unlimited memory" simply because the field is absent.

### 15.5. Step 4 — Inspect All Containers and Security Controls

```bash
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         uid: .metadata.uid,
         node: .spec.nodeName,
         serviceAccount: .spec.serviceAccountName,
         automountToken: .spec.automountServiceAccountToken,
         hostPID: .spec.hostPID,
         hostIPC: .spec.hostIPC,
         hostNetwork: .spec.hostNetwork,
         podSecurityContext: .spec.securityContext,
         volumes: [(.spec.volumes // [])[] |
                   {name,hostPath: (.hostPath // null)}],
         app: [.spec.containers[] |
               {name,image,securityContext,resources,volumeMounts}],
         init: [.spec.initContainers[]? |
                {name,image,securityContext,volumeMounts}],
         ephemeral: [.spec.ephemeralContainers[]? |
                     {name,image,securityContext,volumeMounts}]}'
```

**Analysis:** If the spec sets `seccompProfile: RuntimeDefault` while node LSM/seccomp support is unobserved, mark `SPEC_PASS` and `ENFORCEMENT_NOT_VERIFIED`. If an injected sidecar absent from the Git template exists, check mutating webhooks/approvals before calling it drift; if the sidecar is `privileged` or mounts a forbidden `hostPath`, mark **DENY** even though it was injected. If a Pod disables token automounting yet mounts a `secret` volume, review **other identities** received by the app; never treat `automountToken=false` as removing all secrets.

### 15.6. Step 5 — Reconcile `imageID` and Node Architecture

```bash
# Node metadata, if read access is granted.
kubectl get nodes -o json \
  | jq '[.items[] | {name: .metadata.name,
                     os: .status.nodeInfo.operatingSystem,
                     architecture: .status.nodeInfo.architecture,
                     kernel: .status.nodeInfo.kernelVersion,
                     containerRuntime: .status.nodeInfo.containerRuntimeVersion}]'

# Runtime Pod metadata; never use OCI tags as immutable evidence.
kubectl -n security-lab get pods -l app=invoice-api -o json \
  | jq '[.items[] | {pod: .metadata.name,
                     uid: .metadata.uid,
                     node: .spec.nodeName,
                     statuses: [.status.containerStatuses[]? |
                       {name,image,imageID,containerID,restartCount}]}]'
```

Registry release records must provide **OCI index/leaf digests** for the right platforms. If Pod `imageID` formatting varies by runtime, normalize against registry/CRI metadata or a trusted image resolver; never compare `sha256:` strings out of context and falsely flag `UNTRUSTED`. If `get nodes` is denied, mark `PLATFORM_NOT_VERIFIED` rather than assuming `amd64`.

### 15.7. Step 6 — Compare Rendered Manifest with Live Template Using Informed Dry-Run/Diff

In a lab with a team-provided manifest containing **public data only**, you can run:

```bash
# Checks differences only; does not apply or patch the workload.
# kubectl diff may exit 1 when differences exist — not a parser error.
kubectl diff -n security-lab -f ./invoice-api-reviewed.yaml
```

`kubectl diff` compares **desired input against the server-side view** per client/apiserver behavior, **not directly against the kernel runtime**. It is affected by defaulting, mutations, and `managedFields`, requiring version-aware normalization. When exit code 1 indicates a diff, classify every difference (image, replicas, injected fields, `securityContext`). **Never automatically run `kubectl apply`** just to clear a diff, lest you overwrite intentional autoscaler, admission, or incident hotfix edits.

### 15.8. Step 7 — Interpret Sample Scenarios

| Case | Hypothetical Data | Correct Conclusion |
| --- | --- | --- |
| `K-A` | Git wants `runAsUser=10001`, PodSpec has 10001, runtime UID unobserved | `SPEC_PASS`, **not** `KERNEL_ENFORCED_PASS` |
| `K-B` | Deployment template D2, Pod P1 under old ReplicaSet D1, rollout 3m old | `TRANSIENT_ROLLOUT`, check deadline/exposure; do not assume intrusion |
| `K-C` | Git bans `hostPath`, yet admitted PodSpec mounts Docker socket | **`UNAUTHORIZED_SECURITY_DRIFT`/DENY** if unexcepted; IR if exposed |
| `K-D` | PodSpec tag `:prod` matches Git, yet `imageID` differs from approved D | `IMAGE_DRIFT` or mapping issue; classify digest/platform |
| `K-E` | Spec CPU limit 500m, `containerStatuses.resources` 250m, resize Pending | `RESIZE_IN_PROGRESS`, monitor/grace period; escalate if overdue |
| `K-F` | App PodSpec passes, injected sidecar lacks provenance/signature | `INCOMPLETE_CONTAINER_COVERAGE` for Pod release gate |
| `K-G` | CNI NetworkPolicy API objects present, no negative egress test run | `POLICY_SPEC_PASS`, network enforcement unverified |
| `K-H` | Pod remains Running, yet `containerID` just changed after a restart | Re-collect identity/status/CRI; discard old evidence |

### 15.9. Sample Lab B Verification Record

```yaml
# Learning worksheet, not a Kubernetes resource.
exercise_id: LAB-B-K8S-RUNTIME-DRIFT
cluster_context_approved: NOT_VERIFIED
namespace: security-lab
workload: deployment/invoice-api
approved_git_commit: NOT_VERIFIED
controller_generation: NOT_COLLECTED
controller_observed_generation: NOT_COLLECTED
replicas_old_revision: NOT_COLLECTED
replicas_new_revision: NOT_COLLECTED
pod_uids: []
node_architectures: []
container_ids: []
image_ids: []
security_context_spec_check: NOT_RUN
hostpath_inventory: NOT_RUN
init_sidecar_ephemeral_coverage: NOT_RUN
cri_kernel_enforcement: NOT_VERIFIED
resource_resize_state: NOT_REVIEWED
diff_review: NOT_RUN
final_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_LAB_REPORT
```

Never fill in `PASS` before running commands or when lacking scope permissions. If your team has no lab cluster, learners can analyze **manifests and simulated scenarios** on paper without creating or controlling any Pods.

## 16. Lab C — Testing Admission and Security Policies with Host-Safe Fixtures

### 16.1. Objective: Test Controls Before Pod Creation, Not Container Escapes

A security policy banning `hostPath`/privileged and requiring non-root/`RuntimeDefault` should undergo **positive and negative tests**. There is no need to create privileged containers or touch node Docker sockets. Use **Kubernetes Pod Security Admission (PSA) `restricted`** or team-configured ValidatingAdmissionPolicy/OPA/Kyverno in **enforce** mode inside the lab namespace. `warn`/`audit` only emit warnings/audit records and do not prove admission rejection.

### 16.2. Policy Coverage Preflight

```bash
# READ-ONLY: verify context and lab namespace labels.
kubectl config current-context
kubectl get namespace security-lab --show-labels

# If permitted to read policy objects, inspect Binding/selector/mode.
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

If namespace `security-lab` lacks `enforce` mode or the Binding fails to match, **do not apply unsafe Pods**; mark `POLICY_NOT_ENFORCED` and ask the platform owner to provision the lab properly. `kubectl apply --dry-run=server` passes through admission per webhook/`sideEffects` support, yet **is not a runtime test** and does not automatically prove every admission plugin executed fully if version/config restricts it.

### 16.3. Negative Fixture — Fake `hostPath` Source Without Creating a Host Path

```yaml
# DO NOT ACTUALLY APPLY. Use only for static policy tests or server-side dry-run.
apiVersion: v1
kind: Pod
metadata:
  name: deny-hostpath-fixture
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: alpine:3.21
      command: ["sleep", "10"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      volumeMounts:
        - name: prohibited-host-mount
          mountPath: /sandbox
          readOnly: true
  volumes:
    - name: prohibited-host-mount
      hostPath:
        path: /tmp/hostpath-fixture-do-not-create
        type: Directory
```

**Why use `type: Directory` instead of `DirectoryOrCreate`?** Because a negative fixture **must never create a new host path** if accidentally applied for real. Even so, strictly use **dry-run** and never create a `hostPath` Pod. Properly scoped PSA Restricted/Baseline must reject `hostPath` even with `readOnly: true` and a non-secret path, confirming **source-type `hostPath` denial** rather than brittle Docker-socket regex matching.

### 16.4. Positive Fixture — `emptyDir`, Non-Root, and No Host Path

```yaml
# Positive fixture only, no host path; image tag is for demo.
apiVersion: v1
kind: Pod
metadata:
  name: allow-emptydir-fixture
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: alpine:3.21
      command: ["sleep", "10"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      volumeMounts:
        - {name: workspace, mountPath: /workspace}
  volumes:
    - name: workspace
      emptyDir: {sizeLimit: 16Mi}
```

### 16.5. Running Server Dry-Run If Team-Approved

```bash
# After saving fixtures to files INSIDE the dedicated lab, run server-side dry-run only.
kubectl apply --dry-run=server -f ./deny-hostpath-fixture.yaml
kubectl apply --dry-run=server -f ./allow-emptydir-fixture.yaml
```

Expect the negative fixture to be **DENIED citing `hostPath`**, and the positive fixture not to be blocked by the **`hostPath` gate** (it might still be blocked by image signer/registry/quota policies). Never rely on generic "request failed" text without classifying the cause; missing RBAC or an unreachable `kube-apiserver` is not proof of `hostPath` enforcement. If the negative fixture **succeeds**, stop; inspect namespace labels, VAP Bindings, admission mode/`sideEffects`, or exceptions—**never drop `--dry-run=server` to try running it for real**.

### 16.6. Checks Missing Even When Dry-Run PASSES/DENIES

- Admission does not prove **actual node kernel seccomp/cgroups/LSM**, as no Pod runs.
- A policy targeting `pods` may allow an invalid Deployment template YAML **to be saved**, causing controller Pod creation to fail later; CI must validate rendered controller templates.
- Existing Pods created before a policy update **are not automatically deleted**; inventory and coordinate remediation.
- `runAsNonRoot`/`seccompProfile` in fixtures do not verify image signers or vulnerability status.
- Admission may have **namespace/user/group exemptions** or mutating webhook sidecar injections requiring scope tests.
- In-place resource resizing on running Pods is separate; dry-run Pod creation does not verify cgroup limit updates.

### 16.7. Expected Outcomes Table

| Test | Expected | Interpretation If Different |
| --- | --- | --- |
| `ADM-01` Pod `hostPath` fixture | DENY | May lack PSA enforce/VAP Binding or have broad waiver |
| `ADM-02` Pod `emptyDir`/non-root fixture | Passes `hostPath`/PSS check | If DENIED, read exact image/quota/other policy reason |
| `ADM-03` Pod with valid `readOnlyRootFilesystem` plus `hostPath` | Still DENY | If PASS, policy confused rootfs flag with host mount risk |
| `ADM-04` Namespace set to `warn` only | May warn, does not DENY | Insufficient enforcement evidence |
| `ADM-05` Missing/mismatched VAP Binding | Policy not applied by that Binding | Coverage gap; do not mark PASS |
| `ADM-06` Pod already running before policy update | Not automatically re-admitted | Audit runtime separately |

### 16.8. Remaining Gaps Must Be Reported Explicitly

Even after these labs, **trusted runtime checks** are still needed when policy requires high assurance: UID/process, seccomp/LSM, exact mounts, memory/cgroup limits, `imageID`/platform, and CNI enforcement. Any unexecuted checks must stay `NOT_RUN`/`NOT_VERIFIED`, never flipped to `PASS` because the manifest looks clean.

## 17. CI/GitOps and Admission: Preventing Drift, Detecting Drift, and Verifying Remediation

### 17.1. Why a Single `kubectl diff` Check Is Insufficient

A **shift-left** workflow must check Helm/Kustomize/Docker Compose effective manifests prior to release; admission policies must block dangerous configs at the API boundary; GitOps reconcilers maintain desired state over time; runtime inventory verifies Pods/containers actually updated. If CI alone passes pre-deploy, an admin can patch the cluster afterward. If admission alone passes, policy updates may not retroactively cover existing Pods. If runtime monitoring works alone, a Pod may already run with broad privileges before an alert fires. These layers reinforce one another.

```mermaid
flowchart TD
    PR[Approved Git PR and policy revision] --> R[Render effective Compose/Helm/Kustomize]
    R --> S[Static security policy and schema validation]
    S --> T[Signing + SBOM + scan + provenance gates]
    T --> DEP[GitOps promotion by approved image digest]
    DEP --> ADMISSION[API server default/mutation + PSA/VAP/other admission]
    ADMISSION --> CTRL[Workload controllers schedule Pods]
    CTRL --> AGENT[Read-only runtime inventory: UID/imageID/mounts/resources]
    AGENT --> D{Matched invariants with fresh evidence?}
    D -->|Yes| PASS[Compliance record by Pod UID/container ID]
    D -->|No| REM[Drift alert, triage, approved reconcile]
    REM --> PR
```

### 17.2. Minimum Criteria for a CI Security Gate

| Gate | What Must Be Verified | What Happens If Missing? |
| --- | --- | --- |
| Render | Exact release files/profiles/values/overlays/env | `COVERAGE_GAP`; avoids comparing wrong version |
| Schema/semantic policy | Fields/capabilities/host mounts/service accounts/registries/limits | Block dangerous config or require review |
| OCI trust | Exact image digest, signer identity, SBOM/scan/provenance for same subject | Never label image trusted from tag or source scan alone |
| Admission | Was effective PodSpec validly defaulted/mutated and policy enforced? | Fail closed per risk tier; never rely on `warn` alone |
| Controller convergence | Generation/replicas/old Pods post-rollout | Hold or alert if un-updated within SLA |
| Runtime inventory | Pod UID/`containerID`/`imageID`/node/security constraints | `INCONCLUSIVE` if unstarted or unreadable |
| High-assurance checks | Seccomp/LSM/cgroups/UID/mount behavior from trusted source | `ENFORCEMENT_NOT_VERIFIED` rather than fake pass |
| Ongoing drift | Policy/secret/admission/node/OCI changes post-deploy | Re-evaluate; never reuse PASS indefinitely |

### 17.3. CI Rendering Must Record Inputs and Outputs to Avoid Mismatched Comparisons

A Helm project can have `values-prod.yaml` distinct from `values-stage.yaml`; Docker Compose has `compose.override.yaml`; Kustomize has per-cluster overlays. Pipelines should record **rendered manifest digest, render command/tool version, approved values set, image digest/architecture, and commit**. Never hash raw YAML and treat every whitespace change as drift: hash to **identify the rendered output**, while performing security comparisons via **schema-aware normalization**.

```bash
# Example output preparation in CI LAB only; does not deploy.
# Tools must be provisioned by a trusted runner.
helm template invoice-api ./chart -f ./values-lab.yaml \
  | kubectl apply --dry-run=client -f - -o name

# Above checks only limited client parse/render behavior;
# it DOES NOT check admission server, running Pods, or kernel enforcement.
```

**Scope note:** `kubectl apply --dry-run=client -f - -o name` creates no resources. Across client versions, check `kubectl apply --help` and handle render/schema errors properly—never switch to a real `kubectl apply` just to force success. In production pipelines, prefer **schema-aware validation tools** for multi-document manifests and verify actual admission in an authorized environment.

### 17.4. Illustrative `ValidatingAdmissionPolicy` to Ban `hostPath` in App Pods

```yaml
# ILLUSTRATIVE SAMPLE, DO NOT APPLY to clusters outside lab/approval.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: runtime-no-hostpath.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: '!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))'
      message: 'hostPath is not allowed for application Pods'
```

```yaml
# Binding applies only to platform-labeled lab namespaces.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: runtime-no-hostpath-lab.example.com
spec:
  policyName: runtime-no-hostpath.example.com
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/no-hostpath: "enforced"
```

This is a **scoped supplementary policy**. A `ValidatingAdmissionPolicy` enforces nothing without a matching Binding; matching **Pods** alone allows a bad Deployment template to be stored while failing Pod creation later. **PSA Baseline/Restricted already blocks `hostPath`** in app namespaces when set to `enforce`; VAP adds custom flexibility and scope, though you must avoid conflicting policies or broad exemptions. Protect permissions to edit namespace labels, policies/Bindings, and admission webhooks; if app developers can remove the label themselves, there is no guarantee.

### 17.5. Docker Compose/GitOps Lacks Kubernetes-Style Default Admission

Standalone Docker has no Kubernetes API server PSA; organizations can use **approved Compose templates, Docker authorization plugins, policy proxies, CI checks, rootless/daemon permissions, and trusted deployment services**. Still, a Docker daemon admin can alter container runtime settings outside Compose. Hence, post-deploy observation from Docker Engine/host inventory is essential. Never attach the Docker socket to an app for self-checking, as the socket carries excessive **control-plane authority**.

### 17.6. Admission Policies Always Need Positive and Negative Tests

- **Positive:** Non-root/seccomp/hardened Pods, valid `emptyDir`/ConfigMap/PVC; matching signer/image digest per policy.
- **Negative:** `privileged: true`, `hostPath`, forbidden `hostPID`/`hostNetwork`, out-of-allowlist `cap_add`, unsigned/wrong-signer images.
- **Mutation:** Injected sidecars must obey the same security policy, with no wildcard exemptions.
- **Failure:** Unavailable webhooks/roots/registries must fail closed according to security tier, not auto-`allow` all Pods.
- **Coverage:** Existing Pods, init/ephemeral containers, Jobs/DaemonSets, multiple namespaces, node pools, and latest Kubernetes versions.
- **Regression:** Policy edits and node/CRI upgrades require unit/integration tests, not a single `kubectl diff`.

### 17.7. Limitations of GitOps Reconcilers

GitOps keeps resources synced **within the controller's permissions and scope**; it is not forensic proof that a process lacks Linux capabilities or isn't calling a remote Docker API. Drift can occur **in the data plane** (kernel cgroups, CNI enforcement, writable mounts) or **outside watched namespaces** (node agents, dynamic credentials). Independent runtime telemetry and alerts when a GitOps controller loses access or fails to reconcile are needed—never equate a `Synced` dashboard with `Security Verified`.

### 17.8. Baseline Changes and Exceptions Require Approvers

An emergency hotfix raising a memory limit or temporarily swapping an image digest can be valid with security/SRE approval, provided you **update the source of intent, record a deadline, and preserve evidence**. Never create a namespace-wide `ignore all drift` rule. Exceptions need `subject`, `field`, `reason`, `owner`, `approver`, `valid_from`, `expires_at`, `compensating_controls`, and `verification evidence`. On expiry—or when `imageID`, Pod UID, or policy revision changes—the exception must be re-reviewed.

### 17.9. Sample Machine-Readable Decision Record

```yaml
# Illustrative audit result; not a tool-generated artifact.
evaluation_id: RUNTIME-DRIFT-LAB-001
policy_revision: runtime-trust-v1
approval_git_commit: NOT_VERIFIED
render_digest: NOT_VERIFIED
cluster: NOT_VERIFIED
namespace: security-lab
workload: deployment/invoice-api
pod_uid: NOT_VERIFIED
container_name: api
container_id: NOT_VERIFIED
image_manifest_digest: NOT_VERIFIED
platform: NOT_VERIFIED
node: NOT_VERIFIED
observation_timestamp: NOT_COLLECTED
sources:
  approved_release: NOT_COLLECTED
  admitted_pod_spec: NOT_COLLECTED
  pod_status: NOT_COLLECTED
  trusted_node_enforcement: NOT_COLLECTED
checks:
  image_identity: INCONCLUSIVE
  non_root: SPEC_NOT_VERIFIED
  privileged: SPEC_NOT_VERIFIED
  capabilities: SPEC_NOT_VERIFIED
  no_new_privileges: SPEC_NOT_VERIFIED
  seccomp_lsm: ENFORCEMENT_NOT_VERIFIED
  rootfs_and_mounts: SPEC_NOT_VERIFIED
  service_account: NOT_REVIEWED
  cpu_memory_resize: NOT_REVIEWED
  network_policy: NOT_REVIEWED
decision: INCONCLUSIVE
owner: platform-devsecops
evidence_reference: REPLACE_WITH_RESTRICTED_REPORT
```

`decision` cannot be flipped to `PASS` while sources remain uncollected. Granular statuses prevent confusing `spec PASS` with `enforcement PASS` and separate **not yet deployed** from **deployed yet unenforced**.

## 18. Playbook for Handling Runtime Drift and Incident Response

### 18.1. Classify a Mismatch Before Rolling Back

When a Pod is found running an `imageID` differing from desired D, or a PodSpec relaxes seccomp/capabilities, first confirm **identity and evidence trust**. It may be an ongoing rollout, valid webhook mutation, image index→leaf mapping, resource resize, or an **unauthorized change**. Each carries different urgency; never reflexively force-delete all Pods before accounting for stateful workloads and IR evidence.

| Level/Situation | Initial Action | Evidence to Preserve |
| --- | --- | --- |
| **Git config differs from live template** | Check GitOps sync, last applied changes, field ownership | Git commit/render hash, controller generation, `managedFields` summary |
| **New template while old Pods still run** | Inspect rollout status/ReplicaSets, SLOs, termination/readiness | Pod UID/revision/node/`createdAt`/`imageIDs` and deadline |
| **PodSpec differs due to webhook** | Check webhook/LimitRange/mesh identity and version | Admission audit, policy/Binding, PodSpec mutation delta |
| **Unauthorized `hostPath`/Docker socket/`privileged`** | Security triage, limit exposure, check rootful daemon authority | Pod/CRI/node identity, mounts, API/host audit, possible compromise window |
| **Image D differs from release, wrong signer** | Block promotion, check registry/tag/CI/signing events | OCI manifests, `imageIDs`, signatures, CI logs, registry audit |
| **Runtime `no-new-privileges`/seccomp/LSM unenforced** | Constrain workload/node per risk; platform bug/OS review | Kernel/CRI version, process status, deny events, security context |
| **Memory/CPU spec-status differ during resize** | Check resize policy/conditions, resource availability | Old/new desired/actual, timestamps, Pod UID, SRE approval |
| **Node agent elevated under exception** | Verify exact owner/scope/expiry | Signed agent image, node pool, SA, host mount paths/LSM logs |
| **Unable to collect runtime evidence** | Mark `INCONCLUSIVE`, restore collector/RBAC, follow up | Timeout/RBAC/tool errors, last successful observation |

### 18.2. Adjustable Triage Phases

1. **Detect & scope:** Confirm exact cluster, namespace, Pod UID, container ID, `imageID`, node, policy revision, and timestamp. Distinguish a drift alert from a data collection failure.
2. **Assess exposure:** Does the app handle untrusted input, hold Docker sockets/`hostPath`s/secrets/cluster-admin/network egress, or carry relevant high-severity CVEs?
3. **Preserve evidence:** Save controlled snapshots of Pod/CRI/audit/registry/CI records without raw env/private keys, maintaining chain-of-custody if IR applies.
4. **Decide containment:** Deny new Pods with bad configs, restrict traffic/identity, or isolate nodes/namespaces if risk is confirmed, weighing SLOs/stateful data.
5. **Root cause:** Unauthorized patch, broken webhook, stale ReplicaSet, manually modified Docker container, CRI/kernel incompatibility, admission waiver, compromised identity, or legitimate resize.
6. **Correct source and runtime:** Fix Git/Compose/policy with review, deploy/recreate safely or adjust approved dynamic fields; revoke excess credentials.
7. **Verify:** Re-collect exact new Pod UID/`containerID`/`imageID`, verify runtime security controls and functional SLOs, and close alerts only with complete evidence.
8. **Prevent recurrence:** Policy/unit tests, RBAC/namespace label protections, CI security gates, telemetry/node coverage, and owner/deadline tracking.

**If signs of compromise exist**, alongside fixing configuration you must run IR across data/identity/nodes: a privileged Pod that ran before deletion may have already read tokens or altered the host. Restarting a Pod **does not revoke leaked credentials** and does not automatically clean a node.

### 18.3. What NOT to Do When Drift Occurs

- Never run `kubectl edit` directly in production and treat it as a permanent fix; GitOps may revert it or introduce fresh drift.
- Never run ad-hoc `docker update` on a rootful host expecting to mimic security controls that require container recreation; know supported fields.
- Never mount `/var/run/docker.sock`, host `/proc`, or CRI sockets into an app Pod just to gather runtime evidence.
- Never print raw `docker inspect`, `kubectl get secret -o yaml`, `/proc/<pid>/environ`, or credentials into CI logs.
- Never treat `kubectl rollout status` or `GitOps Synced` as proof of signed images + seccomp/LSM enforcement.
- Never disable fail-closed admission cluster-wide to avoid an outage; any emergency bypass needs scope, approver, and expiry.
- Never run `kubectl delete pod --all` or force-delete stateful Pods blindly, destroying forensic evidence/data and widening blast radius.
- Never turn `INCONCLUSIVE` into PASS because a node agent is offline—that is when monitoring is weakest.

### 18.4. When Drift Stems from Unauthorized Identity/Privilege Changes

An actor with `patch deployments`, `update pods/ephemeralcontainers`, VAP binding/namespace PSA label edit rights, or Docker daemon API access can alter security posture post-release. Review **Kubernetes audit subjects, RBAC role bindings, CI/service account credentials, cloud IAM, registry pushers/signers, and node/daemon access**—not just YAML. Determine whether the actor merely caused drift or **read/altered data/secrets**; when misuse is evidenced, rotate/revoke credentials per IR approval and cross-check provider logs. `metadata.managedFields` reveals field managers but **does not prove malicious intent** and cannot replace the audit chain.

### 18.5. Rollbacks Can Create a New Security Event

If a seccomp patch crashes an app and SRE rolls the entire manifest back to an old `privileged` revision, availability may recover while **residual risk spikes**. Instead, identify the root cause (syscalls/permissions/paths), apply a **narrow, time-bound** hotfix keeping unaffected controls intact, and update the risk owner. If a security check must be temporarily relaxed, pair it with **compensating controls, an expiry, and active monitoring**—never strip all NetworkPolicies or PSA labels just to "unblock".

### 18.6. Sample Incident Record: Findings Are Not Automatically Compromises

```yaml
# Simulated report, NOT a real incident.
incident_id: DRIFT-DEMO-001
trigger: UNAPPROVED_RUNTIME_SECURITY_CHANGE
cluster: NOT_VERIFIED
namespace: security-lab
workload: deployment/invoice-api
pod_uid: NOT_VERIFIED
container_id: NOT_VERIFIED
node: NOT_VERIFIED
observed_runtime_value: NOT_VERIFIED
approved_baseline_value: NOT_VERIFIED
policy_revision: NOT_VERIFIED
first_observed_at: NOT_VERIFIED
last_compliant_at: NOT_VERIFIED
change_authorization: UNKNOWN
rollout_or_resize_in_progress: NOT_REVIEWED
secrets_potentially_exposed: NOT_REVIEWED
network_or_host_api_misuse: UNKNOWN
host_data_integrity: NOT_REVIEWED
containment: NOT_DECIDED
source_fix: NOT_MERGED
runtime_fix: NOT_DEPLOYED
old_credentials_revoked: NOT_ASSESSED
post_fix_verification: NOT_RUN
incident_owner: NOT_ASSIGNED
decision: INCONCLUSIVE
```

`runtime drift detected` **does not automatically mean** an attacker compromised the node/Pod; `no alert observed` **does not mean** no compromise occurred. State confidence/timelines clearly and pull logs from independent sources if a node shows signs of compromise.

## 19. Capstone Practice — Assessing Production Readiness of `invoice-api`

### 19.1. Simulated Context, Not Live Cluster Results

A DevSecOps team manages `invoice-api` on Kubernetes. Release CI approved the image **by OCI digest** and expects a non-root, unprivileged workload with dropped capabilities, `RuntimeDefault`, `readOnlyRootFilesystem`, no `hostPath`, narrow ServiceAccount scope, CPU/memory limits, and NetworkPolicy. However, the cluster runs service mesh injection, rolling updates, an autoscaler, and mixed `linux/amd64`/`linux/arm64` nodes.

**All IDs, values, and states below are hypothetical**, not real scan/investigation data. Learners need not deploy dangerous Pods; you can evaluate on paper or via read-only commands inside an authorized lab namespace.

| Component | Hypothetical Desired/Evidence | Meaning |
| --- | --- | --- |
| Source | Protected Git commit `C-APPROVED` | Must verify real commit/CI in actual use |
| OCI release | Image index `IDX-APPROVED`, leaves `AMD-OK`/`ARM-OK` | Labels are placeholders, not real `sha256:<hex>` digests |
| Workload | `deployment/invoice-api`, namespace `security-lab`, 3 replicas | Controller may be rolling out |
| UID/GID | `10001:10001` | App must be non-root per policy |
| Capabilities | `drop: ALL`, none added | Linux effective capability sets verified if required |
| Seccomp | `RuntimeDefault` | Spec baseline; node enforcement may still require proof |
| Rootfs | `readOnlyRootFilesystem: true` | Temp/data mounts can be writable per allowlist |
| Host access | No `hostPath`, Docker/CRI socket, hostPID/IPC/Network | Prohibits app control over nodes |
| ServiceAccount | No Kubernetes API needed; `automountServiceAccountToken: false` | Does not eliminate other identity sources |
| CPU/memory | CPU 100m/500m, memory 128Mi/256Mi | Requests differ from limits; resizes create transitions |
| Network | Gateway/DB/DNS allow, unauthorized egress deny | Requires CNI enforcement and positive/negative probes |

### 19.2. Single-Release Verification Flow

```mermaid
flowchart LR
    A[Get approved release C and OCI digest IDX] --> B[Render exact workload manifests]
    B --> C[Read live Deployment G and RS owners]
    C --> D[Enumerate every Pod UID and its spec]
    D --> E[Read status, containerIDs and imageIDs]
    E --> F[Validate platform, mounts, privileges, resources]
    F --> G[Check policy, CNI and trusted node evidence]
    G --> H{Complete and compliant?}
    H -->|Yes| P[PASS for exact instances and timestamp]
    H -->|Pending/unknown| I[INCONCLUSIVE and follow-up]
    H -->|Violation| X[DENY / IR triage / reconcile]
```

### 19.3. Scenario Data to Classify

| ID | Hypothetical Observation at Check Time | Learner Classification Task |
| --- | --- | --- |
| `RUN-01` | Deployment Generation 15, `observedGeneration` 15, 3 updated/ready; 3 Pods share approved digest, runtime UID/caps/LSM verified | Eligible for PASS if remaining invariants hold? |
| `RUN-02` | Template image D2 approved; 1 Pod from old ReplicaSet still runs D1 for 90 seconds | Rollout transition or unauthorized drift? Weigh SLA/risk |
| `RUN-03` | Template has no `hostPath`, yet admitted PodSpec mounts Docker socket from an unknown injector | Admission/runtime policy violation; injector identity? |
| `RUN-04` | PodSpec `runAsNonRoot: true`, yet process PID on node shows UID 0 with unexplained mapping | Enforcement mismatch needing investigation |
| `RUN-05` | PodSpec `RuntimeDefault`, runtime status reports seccomp filter mode 2 without exact profile name | Spec/filter mode PASS or full profile enforcement verified? |
| `RUN-06` | PodSpec rootfs RO with approved writable `emptyDir` at `/tmp` | Is this drift? |
| `RUN-07` | Release signed index IDX, runtime runs `linux/arm64` leaf ARM; scan covers only `amd64` | Is image trust/quality coverage complete? |
| `RUN-08` | Kubernetes API spec memory limit 256Mi, status resources 384Mi; approved resize `InProgress` | Transition or violation? Check generation/time/cgroup |
| `RUN-09` | Webhook injects reviewed metrics sidecar with matching signer/UID/capabilities | Valid mutation or drift? |
| `RUN-10` | `kubectl get pods` sees only 2 Pods because the third was deleted/recreated mid-collection | Is the snapshot complete? |
| `RUN-11` | PodSpec lacks `hostNetwork`, while a CNI allow-all egress policy is added | Egress policy drift despite unchanged PodSpec? |
| `RUN-12` | CI merged YAML fix, yet old Daemon/Pod on node fails to reconcile | Config fixed or runtime fixed? |
| `RUN-13` | Privileged Pod, debug admin has ticket/expiry, yet image digest is not on approved list | Is the exception broad enough to PASS? |
| `RUN-14` | PVC mount type is compliant, yet CSI backend credentials leak inside storage driver | Does Pod no-hostPath PASS mean the whole system is safe? |
| `RUN-15` | Node inventory agent failed; Kubernetes PodSpec is compliant, no seccomp audit | `INCONCLUSIVE` or `MATCH_VERIFIED`? |
| `RUN-16` | Docker Compose desires `read_only: true`, old container has `ReadonlyRootfs: false`, no recreate after merge | Incomplete rollout/drift; what is the remediation? |

### 19.4. Sample Decision Matrix with Layer-by-Layer Explanations

| ID | Appropriate Decision | Follow-Up Evidence / Next Steps |
| --- | --- | --- |
| `RUN-01` | **`MATCH_VERIFIED`** *if* coverage is truly complete | Record Pod UID/container IDs, `imageID`/leaf mapping, kernel/LSM/SA/network evidence, and timestamp |
| `RUN-02` | **`TRANSIENT_ROLLOUT`** within SLA; may escalate | Inspect old RS/Pod UID, readiness, D1 risk, rollout deadline; do not auto-call compromise |
| `RUN-03` | **`UNAUTHORIZED_SECURITY_DRIFT`/DENY**; IR triage if exposed | Audit webhooks, socket permissions, affected Pods/nodes; remove/invalidate capability |
| `RUN-04` | **`ENFORCEMENT_MISMATCH`/INCONCLUSIVE → security review** | Verify PID↔`containerID`, userns mapping, runtime process identity, node evidence |
| `RUN-05` | `SPEC_PASS`, filter mode observed, **exact profile `NOT_VERIFIED`** | Inspect CRI/runtime profile/host audit; `Seccomp: 2` lacks profile identity |
| `RUN-06` | **`APPROVED_WRITABLE_VOLUME`** if temp scope matches | RO rootfs paired with allowlisted writable `/tmp` is normal |
| `RUN-07` | **`PLATFORM_COVERAGE_GAP`** / HOLD arm64 | Check registry index/leaf, ARM manifest SBOM/scan, signer/predicate subject linkage |
| `RUN-08` | **`APPROVED_RESIZE_IN_PROGRESS`** if supported API/approved | Check spec/status resources, resize conditions, policy TTL, cgroups post-convergence |
| `RUN-09` | **`APPROVED_MUTATION`** when identity/scopes are reviewed | Record webhook version, sidecar image/SA/capabilities/mounts, admission audit |
| `RUN-10` | **`INCONCLUSIVE_SNAPSHOT_RACE`** | Re-list, map `ownerRefs`/Pod UIDs, bounded retry, and verify replica counts |
| `RUN-11` | **`NETWORK_POLICY_DRIFT`** | Inspect additive policies/namespace labels/CNI; run negative egress probes if lab permits |
| `RUN-12` | **`SOURCE_FIXED_RUNTIME_NOT_VERIFIED`** | Rollout/recreate via controller, verify actual PodSpec/CRI; do not close ticket prematurely |
| `RUN-13` | **`UNAPPROVED_IMAGE`/DENY** if exception excludes digest | Exceptions must be exact-scope; debug privileges do not waive supply-chain policy |
| `RUN-14` | **`STORAGE_BACKEND_RISK`**; Pod invariant alone may PASS | Review CSI/IAM/credential lifecycle; never infer whole-system safety from `hostPath` gate |
| `RUN-15` | **`INCONCLUSIVE_ENFORCEMENT`** | Repair trusted collector/authorization; never claim node-seccomp PASS without proof |
| `RUN-16` | **`DOCKER_RUNTIME_DRIFT`** | Identify daemon context/instance, safely recreate/redeploy per Compose, verify new `HostConfig` |

### 19.5. Acceptance Tests Expressed as a Verification Spec

```gherkin
Feature: Compare approved runtime configuration with running containers

Scenario: Approved release is running in the intended security context
  Given an approved OCI image digest and a protected deployment manifest
  And each running Pod maps to the correct controller revision
  And each containerID/imageID maps to an approved platform image
  And all required runtime security invariants are verified
  When the independent verifier evaluates the workload
  Then it records MATCH_VERIFIED for the exact Pod UIDs and timestamps

Scenario: Pod template updated but older replicas are still terminating
  Given a rollout from approved revision R1 to approved revision R2
  And one Pod from R1 remains within an approved transition window
  When the drift detector compares PodSpec with the newest Deployment template
  Then it records TRANSIENT_ROLLOUT rather than claiming compromise
  And it escalates if the grace period or risk threshold is exceeded

Scenario: Runtime carries an unauthorized host control-plane mount
  Given application policy prohibits Docker and CRI sockets
  And an admitted PodSpec contains a hostPath to a runtime control socket
  When the verifier evaluates the effective Pod configuration
  Then it records UNAUTHORIZED_SECURITY_DRIFT
  And it blocks promotion and invokes the approved security triage process

Scenario: Desired resource differs during an authorized in-place resize
  Given the cluster supports the relevant Kubernetes resize API
  And a CPU or memory resize was approved and is in progress
  When desired and reported resource allocations temporarily differ
  Then the verifier classifies an approved transition with a deadline
  And it does not mark final enforcement PASS before actual convergence

Scenario: Partial inventory must not be interpreted as compliance
  Given a Pod restarted while the verifier fetched status
  And the container ID changed before runtime inspection
  When the verifier attempts to combine stale and current observations
  Then it rejects the mismatched evidence
  And it re-collects or records INCONCLUSIVE if completeness cannot be restored

Scenario: Signed image does not excuse unsafe runtime privileges
  Given an image digest has a valid trusted publisher signature
  And the Pod runs with privileged=true outside an approved exception
  When the release policy evaluates supply-chain and runtime controls
  Then the deployment is denied despite a valid image signature
```

Gherkin is an **expected specification**, not executed tests; implementation requires fixtures and an app-independent recorder, exact policy/source versions, timestamps, Pod/CRI identities, and an approval trail.

### 19.6. Capstone Practice Rubric

| Criterion | Meets Expectations When |
| --- | --- |
| Source mapping | Exact approved commit, render inputs, controller generation/ReplicaSet revisions |
| Runtime identity | Pod UID, `containerID`, `imageID`, platform, node, and timestamp for every instance |
| Docker/Compose | Compares `config` vs. Engine `HostConfig`/Mounts/State without dumping env/secrets |
| K8s effective state | Inspects post-admission PodSpec, all init/sidecar/ephemeral containers, and statuses |
| Privilege controls | Checks non-root, no-new-privileges, capabilities, privileged, host namespaces, seccomp/LSM with clear evidence levels |
| Storage and identity | `hostPath`/secret/SA/CSI, RO rootfs vs. writable volumes, permission scope |
| Resource accuracy | Distinguishes requests/limits/status/cgroup/usage and valid resize transitions |
| Network | Never treats `hostNetwork: false` or NetworkPolicy YAML as actual egress enforcement |
| Drift classification | Distinguishes rollout, approved mutation, violation, unknown, and emergency escalation |
| Safe validation | No privileged tests, no reading host credentials, no mounting CRI/Docker sockets into apps |
| Recovery | Source fix + runtime rollout + re-check; never closes while risky old Pods remain |

### 19.7. Final Lab Record Template — Intentionally Starts at `INCONCLUSIVE`

```yaml
# Lab record, NOT an executed report.
exercise_id: INVOICE-RUNTIME-VERIFY-001
service_name: DEVSECOPS_CONTAINER_SECURITY
workload: deployment/invoice-api
namespace: security-lab
expected_git_commit: NOT_VERIFIED
render_inputs_and_hash: NOT_VERIFIED
approved_image_subject: NOT_VERIFIED
pod_owner_uid_mapping: NOT_COLLECTED
pod_uids: []
container_ids: []
node_os_and_arch: NOT_COLLECTED
imageid_subject_matches: NOT_TESTED
observed_generation_and_rollout: NOT_REVIEWED
securitycontext_spec: NOT_REVIEWED
docker_host_control_mounts: NOT_REVIEWED
readonly_rootfs_effective: NOT_VERIFIED
linux_uid_caps_no_new_privs: NOT_VERIFIED
seccomp_lsm_enforcement: NOT_VERIFIED
resource_resize_or_cgroups: NOT_VERIFIED
serviceaccount_and_secret_scope: NOT_REVIEWED
cni_egress_enforcement: NOT_TESTED
injected_and_ephemeral_containers: NOT_REVIEWED
exceptions_with_expiry: []
last_observation_time: NOT_COLLECTED
source_evidence: NOT_ATTACHED
runtime_evidence: NOT_ATTACHED
final_security_decision: INCONCLUSIVE
owner: devsecops-platform-lab
```

**Never change `INCONCLUSIVE` to `PASS` simply because all YAML fields in Git look right.** When runtime sources are inaccessible, record the exact unexecuted checks and risk owner. Never write raw secrets, private signing keys, Docker/CRI socket credentials, or production environments into lab worksheets.

## 20. Common Misconceptions, Verification Checklists, and Conclusion

### 20.1. False Conclusions That Produce "False-Green" Compliance Dashboards

| Inaccurate Claim | Why Wrong or Incomplete | Correct Check |
| --- | --- | --- |
| "Valid Git YAML means the running container is compliant." | Controller may not have deployed, old rollout, manual patch, admission mutation | Reconcile approved commit → template → Pod UID → `containerID`/runtime |
| "`kubectl apply` succeeded, so all Pods updated." | API accepts intent; controller/scheduler/kubelet must still converge | Generation/`updatedReplicas`, `ownerRefs`, PodStatus, and `imageIDs` |
| "`kubectl rollout status` PASSED, so runtime security PASSED." | Rollout health checks neither seccomp/LSM nor credentials/mounts | Independent security invariants + runtime evidence |
| "`docker compose config` shows running container configs." | It is effective rendered input, not Engine instance state | Selective `docker inspect` for exact container ID/context post-deploy |
| "Compose file didn't change, so the container can't drift." | Engine API/CLI/`docker update`/remote context can alter state | Compare Engine `HostConfig`/`State` and metadata change audits |
| "Container has the same name, so it's the right instance." | Names can be reused; Pods can restart/recreate | Use Pod UID/`containerID`/`createdAt`/node |
| "Image tag `:stable` is an immutable release." | Tags can be repointed | Pin OCI digest and reconcile `imageID`/index/leaf |
| "`.Image` in Docker inspect must be the OCI registry manifest digest." | Usually the local image config ID | Registry manifest/index mapping and `RepoDigests` in proper context |
| "`imageID` and approved index digest must be identical strings." | CRI format/leaf/config/image index differ | Normalize media type and platform before comparing |
| "Signed image means Pod `securityContext` is valid." | Signatures verify publisher/content, not runtime mounts/UID | Release signer gate **and** runtime policy gate |
| "Image is scanned for CVEs, so mounting Docker socket is harmless." | Socket API brings separate authority on rootful daemons | Ban host control sockets and audit runtime identity |
| "`runAsNonRoot: true` verifies every process's actual UID." | Kubelet/spec, UID mapping, and child processes differ | Actual process evidence + userns/CRI for high assurance |
| "`Config.User=10001` proves PID 1 is running as UID 10001." | Entrypoints/subprocesses can switch users | Verify process UID from trusted runtime source |
| "`privileged: false` means no host-level privileges." | Host sockets, secrets, namespaces/`hostPath` still grant power | Audit privileges, mounts, and external control credentials |
| "`allowPrivilegeEscalation: false` strips existing process privileges." | `NoNewPrivs` blocks gaining privilege via exec, not existing caps/credentials | Check effective UID/caps/API authority per threat model |
| "`capabilities.drop: ALL` means nothing sensitive can be done." | UID, Secrets, DB, K8s, and cloud APIs can still be abused | Identity scope, LSM/network, least privilege |
| "`Seccomp: 2` proves the `RuntimeDefault` profile is active." | Only indicates filter mode, not profile identity | OCI/runtime config, node profile/audit evidence |
| "AppArmor/SELinux field present means policy is enforcing." | Node may lack the profile or run permissive mode | Node/LSM mode, process label, and denial logs |
| "RO rootfs means every file/mount in the container is RO." | `emptyDir`, tmpfs, PVCs, and mounts have independent modes | Map all volumes and actual mount namespaces |
| "A read-only `hostPath` cannot be dangerous." | Still reads keys/host tokens; UNIX socket APIs ignore `:ro` for verbs | Deny `hostPath`/app sockets; inventory identities/secrets |
| "`mountPath` lacks 'docker', so no Docker socket is mounted." | `hostPath.path` can point to the socket under any target alias | Join volume names and inspect source/type/consumer |
| "Using a PVC eliminates all node/storage risk." | CSI/local PV backends/drivers carry separate permissions and data risks | Review StorageClass/CSI/IAM/encryption/tenant isolation |
| "No ServiceAccount token mounted means the Pod holds no secrets." | Cloud identities, env, Secret volumes, sidecar/remote API tokens exist | Inventory all credential sources and scopes |
| "Dumping `kubectl get pods -o yaml` to public logs is handy and safe." | PodSpec can contain literal env vars and sensitive references | Output only selected metadata fields; redact; control access |
| "A NetworkPolicy object exists, so CNI blocked traffic." | Depends on CNI, selectors, additive rules, and node exceptions | Positive/negative network tests, trusted flow evidence |
| "`hostNetwork: false` means the app has no Internet egress." | Pod networks can still egress via CNI unless blocked | Verify actual network policies/flows/identities |
| "`containerPort` defines a network firewall." | Mostly port metadata/contract, not egress rules | Validate Services/Ingress/NetworkPolicy/CNI |
| "PodStatus phase `Running` means the app is healthy and compliant." | Running differs from Ready/available/secure; sidecars/restarts may fail | Inspect `containerStatuses`, probes, and separate policy checks |
| "An old ReplicaSet during rollout means an attack." | Rolling updates allow old Pods within valid windows | `ownerRefs`/revision/readiness, transition SLA, and risk |
| "Observed Deployment generation means all Pods run the new revision." | Controller may have observed without yet converging | `updatedReplicas`, old RS, Pod UIDs/`imageIDs` |
| "Any webhook injection is unauthorized drift." | Injection may be policy-approved and needed for service mesh | Allowlist owner/identity; check sidecar security and scope |
| "Valid webhook injection means no need to check the sidecar." | Injected containers carry their own image/mounts/caps/secrets | Verify all main/init/ephemeral containers |
| "`kubectl debug` ephemeral containers appear in the Deployment template." | Ephemeral containers are added via a separate Pod subresource | Pod `.spec.ephemeralContainers` + RBAC/admission/audit |
| "`requests` and `limits` are live CPU/RAM usage." | Requests drive scheduling, limits set ceilings, usage is dynamic | Distinguish spec/status/cgroup/top metrics |
| "Spec resource differing from status is always a compromise." | In-place resize since K8s v1.35 has transitional states | Check resize conditions/approval/allocated resources/cgroups |
| "`memory.max=max` read at host root proves the Pod is unlimited." | Could be reading the wrong cgroup path | Map exact PID/container cgroup and cgroup v1/v2 semantics |
| "`OOMKilled` proves the limit is wrong." | Limit may be right while workload exceeds it, or memory pressure/DoS | Inspect usage, cgroups, workload, latency/restarts |
| "`kubectl diff` checks actual kernel enforcement." | Diff compares declarative objects/server view, not syscalls/kernel | PodStatus + trusted CRI/kernel checks where needed |
| "Missing `containerStatuses.imageID` means image is unsigned." | Pod may still be starting or CRI hasn't reported yet | Record status/coverage; verify OCI signature independently |
| "One passing check is valid forever." | Pod restarts and policy/root/secret/CRI/CNI changes invalidate it | Scope TTL/invalidation by instance + policy + timestamp |
| "Scanning one namespace with no `hostPath` means the cluster is clean." | Scope covered only one namespace/selector; DaemonSets/operators differ | Explicit coverage/inventory and exceptions |
| "Runtime agent unreachable means everything still PASSES." | Missing evidence; could indicate node outage or permission issues | Mark `INCONCLUSIVE`, fix collector, review risk |
| "A JSON `verified=true` sent by the app is sufficient proof." | An app under RCE can forge results | Use an independent verifier/audit/provenance source |
| "GitOps `Synced` means no security drift." | Sync covers controller scope only; runtime/node/credentials vary | Runtime validation + policy/admission + network probes |
| "Drift detected means force-delete all Pods immediately." | Could be valid rollout/resize; deleting destroys state/evidence | Classify, get IR/SRE approval, controlled rollout/containment |
| "Removing `hostPath` from Git revoked old host credentials." | Old running Pods or remote Docker certs/tokens may still live | Confirm runtime; rotate/revoke old capabilities and audit |
| "Scanner reporting 0 findings upon error means 0 unsafe configs." | Parser/API/permission errors kill coverage | Fail closed/`INCONCLUSIVE`; never treat empty output as PASS |

### 20.2. Checklist for Verifying Desired Source and Release

- [ ] Identify `MODULE`/service/repository/environment and **approved CI commit/release** instead of a moving HEAD.
- [ ] Capture exact Compose files/profiles/env mappings or Helm chart/values/Kustomize overlays and tool versions.
- [ ] Render the effective configuration; parse typed schemas rather than comparing raw YAML text/whitespace.
- [ ] Check policy revision and exception scope, approver, and expiry; allow no ownerless wildcard bypasses.
- [ ] Confirm OCI image has exact registry path, **approved index/manifest digest**, platform, and signer/provenance/SBOM/scan.
- [ ] Never use mutable image tag text as an immutable release identity.
- [ ] CI checks root/non-root, privileged, capabilities, no-new-privileges, seccomp/LSM, `hostPath`, namespaces, secrets, resource limits, and network intent.
- [ ] Never bake raw cloud/registry credentials or private signing keys into Dockerfiles, images, or CI logs.

### 20.3. Checklist for Kubernetes Effective PodSpec and Controller State

- [ ] Check `metadata.generation`, `status.observedGeneration`, `updatedReplicas`, `availableReplicas`, and specific rollout conditions.
- [ ] Map Deployment UID → ReplicaSet UID/revision → **every** Pod UID via `ownerReferences`, not a one-off label selector.
- [ ] Compare approved template with **persisted PodSpec after defaulting/mutating admission**, classifying legitimate mutations.
- [ ] Inspect all containers: main, init/restartable sidecars, and ephemeral debug containers, including `securityContext`/mounts/`imageRefs`.
- [ ] Verify `serviceAccountName`, `automountServiceAccountToken`, and credential source names/scopes **without printing secret contents**.
- [ ] Inspect `volumes` by source type and map every `volumeMount.name` → source, `readOnly`, and mount propagation.
- [ ] Check `hostPID`, `hostIPC`, `hostNetwork`, `privileged`, `allowPrivilegeEscalation`, UID/GID, capabilities, and seccomp/LSM.
- [ ] Verify PSA `enforce` vs. `warn`/`audit`, VAP/Binding/webhook scopes, and namespace exemptions.
- [ ] Separate temporary old Pods in valid rollouts from overdue security drift.
- [ ] Record a **coverage gap** instead of PASS whenever RBAC/namespace scope limits visibility.

### 20.4. Checklist for Running Containers and Runtime Enforcement

- [ ] Collect `containerID`, `imageID`, `restartCount`, state, ready, node, and timestamps for each container instance.
- [ ] Reconcile `imageID` properly against approved OCI manifest/leaf/platform without confusing config and index digests.
- [ ] Compare running Docker Engine `HostConfig`/`Mounts`/`State` with Compose effective config on the **exact daemon context**.
- [ ] When high assurance is required, use **trusted node/CRI/kernel** evidence for UID, caps, `NoNewPrivs`, seccomp/LSM, mounts, and cgroups.
- [ ] Never mount Docker/CRI sockets, host `/proc`, or host root into apps solely for audit data collection.
- [ ] Verify RO rootfs and writable exceptions separately; never treat `readOnlyRootFilesystem` as blocking secret reads.
- [ ] Confirm no host control-plane sockets, remote Docker admin credentials, unexpected `hostPath`, or node identity access.
- [ ] Check CNI network policies for **additive allows**, positive/negative flows where allowed, and mesh mutations.
- [ ] Classify requests, limits, status resources, cgroup usage, and in-place resize transitions accurately per cluster version.
- [ ] Align evidence collection timestamps after Pod restarts, rollouts, or node updates; never reuse stale container IDs.

### 20.5. Checklist for Drift Monitoring and Response

- [ ] Every finding records expected/observed/source identity, version, timestamp, confidence, policy revision, and owner.
- [ ] Result codes distinguish `MATCH_VERIFIED`, `TRANSIENT_ROLLOUT`, `APPROVED_MUTATION`, `RESIZE_IN_PROGRESS`, `UNAUTHORIZED_DRIFT`, and `INCONCLUSIVE`.
- [ ] Parser/collector failures or missing API permissions emit **`INCONCLUSIVE`**, never zero findings.
- [ ] Re-evaluation triggers on image/Pod/CRI/node/CNI/LSM/admission/Secret/SA/RBAC/KEV/trust-root changes.
- [ ] CI/admission negative tests block `hostPath`/privileged/wrong image digests; positive tests do not break valid apps.
- [ ] Untrusted PRs cannot arbitrarily edit approval gates, webhook/policy/namespace enforce labels, or data-plane permissions.
- [ ] Telemetry/alerts route to on-call and IR triage for unexpected `privileged`/host sockets, actual image mismatches, and identity misuse.
- [ ] Containment procedures preserve forensic data and stateful workload consistency during incidents.
- [ ] SRE/security approvals exist for canaries, reconciles, rollbacks, and time-bound exceptions.
- [ ] Remediation closes only when **source and runtime converge**, obsolete Pods/credentials requiring revocation are handled, and post-fix evidence PASSES.

### 20.6. Official Technical References

The following documents are authoritative sources for verifying semantics per **actual** Docker/Kubernetes/OCI versions. In real deployments, always check the running tool/OS/CRI/CNI versions and organizational permissions; lessons do not replace field testing:

1. [Docker Docs — `docker container inspect`](https://docs.docker.com/reference/cli/docker/container/inspect/): Engine container metadata, `--format`, and container instance details.
2. [Docker Docs — Docker Compose `config`](https://docs.docker.com/reference/cli/docker/compose/config/): effective configuration after merge/render.
3. [Docker Docs — `docker container update`](https://docs.docker.com/reference/cli/docker/container/update/): resource options updatable per Engine version.
4. [Docker Docs — Protect Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): API authority, UNIX sockets, SSH/TLS.
5. [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): daemon host sources, read-only, propagation, and path semantics.
6. [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory limits and cgroup conditions.
7. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): ReplicaSets, rollouts, and controller convergence.
8. [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): PodSpec and Pod lifecycle.
9. [Kubernetes — Pod lifecycle/status](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): `status`, Pod phases/conditions, `containerStatuses`.
10. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, seccomp, read-only rootfs, and no-new-privileges.
11. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted and `hostPath`/privilege controls.
12. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels `enforce`/`audit`/`warn`.
13. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL, bindings, and validation actions.
14. [Kubernetes — In-place Resize of CPU and Memory for Containers](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/): stable since v1.35, spec/status resources, resize conditions/policies.
15. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, cgroups, and resource lifecycle.
16. [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/): debug subresource, RBAC, and audit.
17. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, ConfigMap, Secret, PVC, `hostPath`, and read-only behavior.
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): selectors, additive allow rules, and CNI enforcement dependencies.
19. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): Pod status/events/containers and observability limits.
20. [OCI Image Specification](https://github.com/opencontainers/image-spec/blob/main/spec.md): image index/manifest/config/layer digest distinctions.

## Conclusion

**Verifying desired configuration against running containers is a multi-boundary verification process, not a diff between two YAML files.** You must determine the approved configuration, render the exact inputs, inspect the post-admission PodSpec, link controller/Pod/container identities, verify image digest/platform, check runtime status, and confirm which permissions and limits the node/kernel actually enforce. A single Deployment can host both old and new Pods during a rolling update, injected sidecars, or valid CPU/memory resizes; security systems must **classify states** rather than treating every difference as an intrusion or every neat YAML file as a PASS.

In `DEVSECOPS_CONTAINER_SECURITY`, the trustworthy chain of evidence is **approved Git commit and OCI image digest → effective controller/Compose configuration → admitted PodSpec → Pod UID/`containerID`/`imageID`/node → trusted runtime evidence of UID, capabilities, seccomp/LSM, mounts, resources, credentials, and network → scoped decision with timestamp and policy revision**. Whenever a required evidence source is missing, record **`INCONCLUSIVE`** rather than defaulting to safe. When unauthorized privileges, host control-plane sockets, or disallowed images appear, respond per risk/IR policy and **fix both the source of intent and the runtime state**. **A change is only remediated when the exact running container, on the exact node, at the exact check time, genuinely complies with the approved policy.**

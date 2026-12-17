# Lifecycle from Source Code to a Running Container

A container serving users is the result of multiple sequential steps: source code is managed and verified, a CI system builds the image, the image is evaluated and released to a registry, an orchestrator ingests the deployment configuration, a node downloads the artifact, and the runtime launches the process. Each step generates a distinct type of evidence and carries its own set of risks.

In **DEVSECOPS_CONTAINER_SECURITY**, this entire journey must be viewed as one continuous security chain. A low-vulnerability image can still be swapped along the distribution path; a signed image can still run with excessive privileges; a well-isolated container can still run an application containing logic flaws. Therefore, protecting containers begins when code changes are authored and continues until the workload terminates.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the stages from a source code commit to a running container process.
2. Distinguish between build inputs, image, SBOM, signature, provenance, tag/digest references, and deployment configuration.
3. Identify security control points across source, CI, build, registry, admission, node, and runtime.
4. Explain how Kubernetes instructs a node to launch containers via kubelet and the Container Runtime Interface (CRI).
5. Read failure signals at each stage and identify what evidence must be collected.
6. Design a release pipeline traceable from commit to image digest and running workload.

## 2. Lifecycle map

A common flow in a Kubernetes environment:

~~~mermaid
flowchart TD
    A["Source code, dependencies, build configuration"] --> B["Commit / Pull Request"]
    B --> C["CI: source and dependency checks"]
    C --> D["Build OCI image"]
    D --> E["Image inspection, SBOM and provenance generation"]
    E --> F["Sign image / attach attestations"]
    F --> G["Push image to registry"]
    G --> H["Deployment referencing image digest"]
    H --> I["Kubernetes API and admission"]
    I --> J["Scheduler selects node"]
    J --> K["Kubelet invokes runtime via CRI"]
    G -->|"Pull by digest"| K
    K --> L["Runtime prepares sandbox, filesystem, and config"]
    L --> M["Launch container process"]
    M --> N["Probes, logs, metrics, and runtime monitoring"]
~~~

Every arrow is a boundary requiring control. For instance, CI inspects commits and build outputs; the registry governs distribution permissions; admission evaluates deployment configurations; the runtime and kernel enforce process isolation. No single tool covers all of these boundaries comprehensively.

### 2.1. Objects to trace

| Object | Meaning | Used to answer |
|---|---|---|
| Commit SHA | Locked source code revision | Which code change produced the image? |
| CI run/build ID | A pipeline run with deterministic inputs and outputs | Who or which workflow built the artifact? |
| Build context | Set of files sent to the builder | Did unexpected files or secrets leak into the build? |
| Image tag | Human-readable label attached to an image | How is the release named? |
| Image digest | Hash-based content identifier of the manifest | Which exact image content is deployed? |
| SBOM | List of software components inside the artifact | Which packages/libraries does the image contain? |
| Provenance | Statement about the origin and process creating the artifact | From which source, builder, and parameters was the artifact built? |
| Signature/attestation | Evidence signed by a trusted identity | Did the artifact or claim come from an accepted source? |
| Deployment revision | Version of the deployed workload configuration | Which image and configuration was the cluster asked to run? |
| Container ID | Identifier of a specific running instance | Which process/container instance is under investigation? |

These objects connect to each other without substituting for one another. An SBOM does not prove which commit built an image; a digest does not prove the builder was trustworthy; a signature is only meaningful when signing identities and verification policies are controlled.

## 3. Stage 1 — Managing source code and build inputs

### 3.1. Protecting the starting point

Source code, Dockerfiles, dependency lockfiles, and pipeline definitions can all alter an image's contents or how it is released. A malicious modification in a pipeline can be just as dangerous as a malicious change in the application itself.

Practices to adopt:

- Enforce pull requests/code reviews and branch protection on main branches; restrict who can approve changes to pipelines, Dockerfiles, and release configurations.
- Enable secret scanning across repositories and commit history. When committed credentials are found, revoke/rotate them immediately; removing them in a new commit does not invalidate old credentials.
- Pin dependency versions with lockfiles and manage updates systematically. Verify packages come from trusted sources, especially dependencies with install scripts.
- Scan source code and dependencies with appropriate steps such as SAST, dependency analysis, license checks, and secret scanning.
- Keep Dockerfiles, build configs, and workflows under version control; review runner permissions and secrets accessible to runners.
- Isolate pull-request pipelines from untrusted forks away from environments holding image push or artifact signing permissions.

### 3.2. Build context and .dockerignore

When running a build command, the client sends the **build context** to the builder. If the context contains `.env`, private keys, the `.git` directory, caches, or personal files, those files can be transmitted to the build environment. They only become part of the image if build instructions add them to layers, yet sending an overly broad context still expands risk and can expose data to the builder, logs, or cache.

Example `.dockerignore`:

~~~text
.git
.env
.env.*
!.env.example
secrets/
*.pem
*.key
__pycache__/
.venv/
node_modules/
coverage/
dist/
~~~

Tailor the list to the project layout. Avoid accidentally excluding dependencies or files required for the build. `.dockerignore` limits data sent into the build context; it does not replace secret scanning, nor does it protect secrets already committed or supplied through another channel.

### 3.3. Questions to answer before building

1. Which repository and commit does the source come from?
2. Are dependencies locked with controlled download sources?
3. Is the builder updated and isolated from production workloads?
4. Does the build receive any secrets? Are secrets provided only when needed rather than written into build arguments, environment variables, or layers?
5. Can pipelines triggered by untrusted pull requests access push or signing credentials?

## 4. Stage 2 — CI checks and image creation

### 4.1. What does CI do?

Continuous Integration (CI) automatically checks out source at a commit, prepares dependencies, runs checks, and invokes build tooling. The build output is typically an OCI image comprising a manifest, config, and filesystem layers.

Check categories serve different purposes:

| Check | Scope | Examples of detectable issues |
|---|---|---|
| Unit/integration tests | Application behavior | Broken logic, non-functioning APIs |
| SAST | Source code | Coding bugs or risky code patterns |
| Secret scanning | Source, history, and related files | Exposed tokens, private keys, passwords |
| Dependency/SCA scan | Declared libraries and packages | Dependency versions with CVEs or disallowed licenses |
| Dockerfile/linter scan | Build configuration | Running as root, unapproved base images, insecure instructions |
| Image scan | Filesystem/packages inside the built image | CVEs in OS packages, runtime libraries, or application packages |

One check does not replace another. SAST cannot inspect every package in the final image; image scanning does not fully understand source-level logic flaws; unit tests do not prove an image was signed by a trusted pipeline.

### 4.2. Designing a safer Dockerfile

Illustrative example of a Python application structured with `requirements.txt` and an `app/` directory. The base image version in this example is illustrative; in actual releases, use an organization-approved version and consider digest pinning.

~~~dockerfile
# syntax=docker/dockerfile:1.7
FROM python:3.13-slim AS dependencies
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.13-slim AS runtime
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app app
COPY --from=dependencies /opt/venv /opt/venv
COPY --chown=10001:10001 app/ /app/
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "my_service"]
~~~

Design choices in this example:

- **Multi-stage build:** the dependency-installation stage is separated from the runtime stage. Only required artifacts are copied into the runtime image.
- **Lean base image:** reduces unnecessary packages and tools. Smaller images are usually easier to inventory and reduce patching overhead, though suitability and provenance must still be evaluated.
- **Non-root:** the application process runs under a dedicated UID/GID by default.
- **Exec form of CMD:** launches the process directly, supporting shutdown signals better than shell form in many cases.
- **No COPY of secrets:** the image contains no credential files or private environment configs.

This example assumes a version-locked `requirements.txt` and that `my_service` actually exists. In other projects, adjust build/run commands and UID/GID accordingly. Non-root in the image is a baseline layer; Kubernetes security contexts should still reaffirm the policy at runtime.

### 4.3. Supplying build secrets properly

Never pass passwords, tokens, or private keys via `ARG` or `ENV` when they are only needed at build time. Values can surface in metadata, logs, caches, or layers depending on tool behavior.

With Docker BuildKit, secrets can be temporarily mounted for the exact step that needs them:

~~~dockerfile
# syntax=docker/dockerfile:1.7
FROM python:3.13-slim AS dependencies
WORKDIR /build
COPY requirements.txt .
RUN --mount=type=secret,id=pip_config,target=/etc/pip.conf \
    python -m pip install --no-cache-dir -r requirements.txt
~~~

Building with a secret provided by the host/runner:

~~~bash
docker buildx build \
  --secret id=pip_config,src=/secure/path/pip.conf \
  --tag registry.example.com/team/my-service:build-123 .
~~~

Secret mounts avoid storing values in image layers through normal mechanisms, yet build commands can still leak secrets if printed to logs, copied into other files, or transmitted to untrusted services. Runners must enforce least privilege, short lifetimes, and credential revocation.

## 5. Stage 3 — Evaluating the image before release

After building, inspect the **final image** to be distributed. Image scanning should target the exact digest or build output artifact to prevent scanning a tag that was repointed to different content.

### 5.1. Vulnerability scanning

Example with Trivy:

~~~bash
trivy image --severity HIGH,CRITICAL --exit-code 1 \
  registry.example.com/team/my-service:build-123
~~~

The illustrative command fails the pipeline when findings match the chosen severity levels. Real policies must also weigh exploitability, exposure, patch availability, approved exceptions, and remediation deadlines. Do not copy a single severity threshold across all services without context evaluation.

Image scanning has limitations:

- CVE databases may lag behind the latest disclosures or misinterpret package versions.
- Unrecognized packages, custom application code, and misconfigurations are not always detected.
- A CVE may not be exploitable in how the workload uses it, but that requires evidence and an accountable exception.
- An image clean at build time can accumulate new risks when vulnerabilities are disclosed later.

Therefore, store scan results alongside the image digest, scan timestamp, scanner/database version, and finding status. Schedule re-scans of deployed images to assess newly disclosed CVEs.

### 5.2. Generating an SBOM

A Software Bill of Materials (SBOM) lists software components in an artifact. An SBOM can record packages, versions, dependency relationships, and identifiers in formats like SPDX or CycloneDX.

Example using Syft to generate an SPDX JSON SBOM:

~~~bash
syft registry.example.com/team/my-service:build-123 \
  -o spdx-json=sbom.spdx.json
~~~

An SBOM is useful for:

- Identifying which services contain a package affected by a new CVE.
- Inspecting direct and transitive dependencies.
- Supporting license reviews and software supply-chain requirements.
- Comparing components across two releases.

An SBOM reflects only what the tool can recognize inside the artifact at generation time. It does not prove packages are safe, does not prove source was reviewed, and does not replace scanning.

### 5.3. Provenance and signatures

**Provenance** records metadata about how an artifact was produced, such as source repository/commit, builder, parameters, and build inputs. **Signatures** help recipients verify an artifact or attestation was created/asserted by an identity they trust.

A trustworthy workflow needs:

1. Defining identities allowed to build and sign (e.g., CI workload identity).
2. Protecting access to signing keys or mechanisms; never storing private keys in source code.
3. Binding provenance to the exact image digest.
4. Checking identity, issuer, repository, workflow, and build conditions during verification.
5. Enforcing policy to reject non-compliant artifacts before deployment.

Illustrative example of signing and verifying with Cosign using securely managed public/private keys:

~~~bash
IMAGE_REF=registry.example.com/team/my-service@sha256:<digest-thuc-te>

cosign sign --key cosign.key "$IMAGE_REF"
cosign verify --key cosign.pub "$IMAGE_REF"
~~~

Replace the placeholder with a real digest. Never commit `cosign.key` to a repository. Production environments may use keyless signing and CI OIDC identities; in that case, enforce issuer/identity and workflow policies. A valid signature only proves an identity signed the referenced content; the deployer must still decide whether that identity is trusted.

### 5.4. Defining release criteria

An image can be cleared for release when organizational policy conditions are met, such as:

- Build originates from an approved commit/branch.
- Mandatory tests pass.
- No unresolved secrets are detected.
- Image scan meets thresholds and any exceptions remain valid.
- SBOM and provenance are generated and bound to the exact digest.
- Signature verifies against the trust policy.
- Artifact is uniquely identified and trace records are stored.

This is a **release gate**. Gates should have owners, decision logs, rejection reasons, and time-bound exception workflows. A generic `PASS` line unlinked to commit and digest is of little use during investigations.

## 6. Stage 4 — Distributing the image via a registry

After passing the gate, the pipeline pushes the image and associated metadata to the registry. The registry acts as the artifact distribution hub; nodes pull images from it when needed.

### 6.1. Tags and digests in releases

Example:

~~~text
registry.example.com/team/my-service:1.4.2
registry.example.com/team/my-service@sha256:<digest>
~~~

Tag **1.4.2** is readable but can be reassigned if the registry does not block overwrites. The digest identifies exact manifest content. For deployments requiring traceability, record tags for human clarity and use digests as the deployment reference.

A release can include:

- Version tag for lookup and communication.
- Immutable digest of the approved artifact.
- SBOM, signature, and provenance bound to that digest.
- Scan results and release gate decision.

If a tag changes after CI verification, tag-based deployments can receive different content than what was approved. Digest pinning eliminates this ambiguity.

### 6.2. Protecting the registry

| Risk | Control |
|---|---|
| Compromised pipeline account pushes malicious image | Short-lived tokens, per-repository push rights, separated push/pull rights, CI identity protection |
| User overwrites a released tag | Immutable/protected tags, write authorization, change auditing |
| Node pulls image from a spoofed source | Registry allowlist, TLS, digest pinning, and signature verification |
| Old images persist with newly disclosed CVEs | Periodic re-scanning, retention policies, update and revocation workflows |
| Unknown who distributed an artifact | Push/pull auditing, recording identity and access timestamps |

Do not assume every registry automatically scans, signs, or blocks images. Confirm product capabilities, enable the relevant policies, and validate with a test case.

## 7. Stage 5 — Deployment declaration and admission checks

In Kubernetes, operators typically declare workloads using Deployments, StatefulSets, Jobs, or appropriate resources. The manifest specifies the image reference, replica count, container configuration, probes, resources, and security context.

Example Deployment referencing an image by digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: my-service
  template:
    metadata:
      labels:
        app: my-service
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/team/my-service@sha256:<digest-thuc-te>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
~~~

The digest placeholder must be replaced with the actual approved digest. Probe endpoints are illustrative; the application must implement them with accurate semantics. `readOnlyRootFilesystem` requires the application not to write arbitrarily to the root filesystem; if temporary or writable directories are needed, declare volumes/mounts with appropriate permissions.

### 7.1. API server and admission

When a manifest is submitted to the Kubernetes API:

1. The API server authenticates the caller and checks RBAC authorization.
2. The request passes through configured admission steps.
3. Admission policies can inspect registry, digest, signatures/provenance, security context, labels, or other requirements.
4. If policy rejects the request, the resource is denied and no Pod is created from it.
5. If accepted, the workload object is persisted for controllers to act upon.

Kubernetes does not automatically verify image signatures just because an image is signed. Verification requires configured admission/policy engines or integrations. Likewise, Pod Security Admission can enforce Pod Security Standards per namespace, but does not replace full supply-chain policies like provenance verification.

### 7.2. Scheduler and controllers

- The Deployment controller compares actual replicas to desired replicas and creates/updates the ReplicaSet.
- The ReplicaSet controller creates Pods from the template.
- The Scheduler selects a suitable node based on resources, taints/tolerations, affinity, and scheduling constraints.
- Once a Pod is bound to a node, kubelet on that node watches and executes Pod creation requests.

The Scheduler neither downloads images nor directly starts container processes. It decides **which node a Pod is placed on**.

## 8. Stage 6 — Node pulls image and runtime launches container

This is where the approved artifact becomes an executing workload on a specific machine.

### 8.1. Kubelet and CRI

Kubelet is the agent on each Kubernetes node. Upon receiving a scheduled Pod, kubelet coordinates with the container runtime over the **Container Runtime Interface (CRI)**. Common runtimes include `containerd` and `CRI-O`; they manage images and container lifecycles, typically invoking a low-level OCI runtime like `runc` or `crun` to set up and run the container.

Simplified flow:

~~~text
Deployment / Pod accepted by API
            |
            v
Scheduler assigns Pod to node
            |
            v
Kubelet on the node
            |
            | CRI
            v
containerd or CRI-O
            |
            +---- pull manifest/layers from registry if needed
            |
            v
OCI runtime (e.g., runc)
            |
            v
Container process starts running
~~~

CRI is the kubelet–runtime interface. OCI defines standards related to images and runtimes. These two concepts are related but not synonymous.

### 8.2. Pulling and preparing the image

The runtime needs the image's layers. If content is not yet cached on the node, the runtime/client fetches the manifest and blobs from the registry using the image reference. For private registries, the node must have suitable pull identity/permissions, such as via `imagePullSecrets` or platform credential providers.

Points to verify:

- Registry, repository, and digest match the release record.
- Node has DNS, TLS connectivity, and pull permissions.
- Image supports the node's architecture/platform.
- Credentials have least privilege and are not logged.
- Signature/provenance verification policies are enforced at the intended point.

Digests detect content mismatches against the content identifier. However, verifying a digest does not prove an artifact came from a trusted builder. Signature and provenance checks must run separately per trust policy.

### 8.3. Creating the sandbox and isolation configuration

In Kubernetes, the runtime prepares the Pod sandbox and creates containers per specification. Depending on the runtime and node setup, tasks may include:

- Setting up the network namespace and integrating with the network plugin (CNI).
- Preparing the filesystem from image layers and the writable layer.
- Mounting volumes, projected ConfigMaps/Secrets, or declared resources.
- Configuring namespaces, cgroups, and CPU/memory/PID limits.
- Applying user, Linux capabilities, seccomp, and LSM mechanisms like AppArmor/SELinux if configured.
- Setting environment variables, working directory, command/args, and other settings.

Not every detail is handled by the same process; runtime, kubelet, CNI, CSI, and node components coordinate according to cluster configuration.

### 8.4. Launching the process

The runtime launches the container's entrypoint/command. On Linux, containers normally share the host kernel and are isolated via OS mechanisms. Containers do not automatically possess an independent kernel like virtual machines.

At this point, ensure:

- Processes run with the least privileged UID/GID feasible.
- Privileged mode is disabled unless the workload has an evaluated requirement.
- Unused Linux capabilities are dropped and privilege escalation is blocked.
- Read-only root filesystem is used if compatible; dedicated writable mounts are provided for required data.
- Host sockets, host paths, devices, and host namespaces are mounted only when strictly necessary.
- Secrets are scoped to the specific workload and lifetime needed; restrict read/access rights.
- Appropriate resource requests/limits and network policies are in place.

**A container in the Running state does not automatically mean the application is ready to serve traffic.** The process may be alive yet unable to reach dependencies, load config, or open its listening port.

## 9. Stage 7 — Health checks and runtime observability

Once the process is running, the system must evaluate serving readiness and monitor behavior.

### 9.1. Distinguishing states

| Concept | Meaning | Impact |
|---|---|---|
| Container process running | Main process exists | Does not prove the application is ready |
| Startup probe succeeds | Application finished initialization per check | Allows subsequent probes to activate per configuration |
| Readiness probe succeeds | Pod qualifies to receive traffic per readiness check | Service endpoints/controllers can route traffic to the Pod |
| Liveness probe fails enough times | Kubernetes considers the container unhealthy per check | Kubelet may restart the container |

Probes must measure the right condition. Readiness checks capacity to handle traffic; liveness detects hung states requiring a restart. If liveness depends too heavily on an external service, a dependency outage can trigger cascading container restarts.

### 9.2. Collecting trace records

To link a running workload back to the exact artifact, retain:

- Commit SHA and CI run/build ID.
- Image digest, release tag, and registry repository.
- Scan results, SBOM, provenance, signature, and admission decisions.
- Deployment revision, Pod UID, node name, and container ID.
- Start/restart timestamps, exit codes, reasons, and kubelet events.
- Application logs, resource metrics, Kubernetes audit logs, and runtime alerts.

When investigating, start with the affected Pod and container ID, then trace back to the image digest, release record, CI run, and commit. Never rely solely on a tag name because tags can change.

### 9.3. Monitoring anomalous behavior

Signals that may warrant alerting:

- Shell processes or administrative tools spawning in a container with no need for them.
- Child processes, binaries, or filesystem edits diverging from baseline.
- Network connections to rare destinations or outside business flows.
- Unusual access to service account tokens, metadata endpoints, or secret mounts.
- Sudden spikes in CPU, memory, process counts, or syscall errors.
- Repeated container restarts or unexplained state transitions.

Runtime monitoring complements image scanning and admission. It detects what happens after launch; it does not replace protecting source, registry, or Pod configuration.

## 10. Lab: tracking a release from build to Kubernetes

This lab uses Docker/Buildx, Trivy, Syft, Cosign, and Kubernetes. Access to a test registry and lab cluster is required. Registry names, namespaces, digests, and credentials below are placeholders; substitute values from your authorized environment.

### Step 1 — Build an image identified by commit

In CI, obtain the commit SHA from source control. Example shell commands:

~~~bash
GIT_SHA="$(git rev-parse --short=12 HEAD)"
IMAGE_TAG="registry.example.com/team/my-service:$GIT_SHA"

docker buildx build --pull --load --tag "$IMAGE_TAG" .
docker image inspect "$IMAGE_TAG"
~~~

`--pull` checks/updates the declared base image reference; `--load` loads the image into the local Docker Engine for subsequent scan steps on compatible builders. Multi-platform pipelines or direct pushes may export artifacts differently.

### Step 2 — Scan and generate SBOM

~~~bash
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE_TAG"
syft "$IMAGE_TAG" -o spdx-json=sbom.spdx.json
~~~

Store outputs alongside the build ID and image reference. If scanning fails, inspect findings, verify package/version, and apply an approved exception policy if appropriate. Never delete or ignore findings just to turn the pipeline green.

### Step 3 — Push image and obtain digest

~~~bash
docker login registry.example.com
docker push "$IMAGE_TAG"
docker buildx imagetools inspect "$IMAGE_TAG"
~~~

Extract the manifest digest from registry/tooling output and save it as the release record. Do not fabricate a digest by hashing an arbitrary tar file: deployment digests must be the image manifest digest reported by the registry.

### Step 4 — Sign and verify the artifact

In a lab using securely managed keys:

~~~bash
IMAGE_DIGEST_REF="registry.example.com/team/my-service@sha256:<digest-thuc-te>"

cosign sign --key cosign.key "$IMAGE_DIGEST_REF"
cosign verify --key cosign.pub "$IMAGE_DIGEST_REF"
~~~

In production, signing keys must be protected or replaced by short-lived signing identities. Verification must check signing identity and policy, not merely check that "a signature exists."

### Step 5 — Deploy the exact digest

Replace the digest in the sample Deployment above with the recorded digest, then run:

~~~bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/my-service
kubectl get pods -l app=my-service -o wide
kubectl describe pods -l app=my-service
kubectl logs deployment/my-service
~~~

If the cluster requires signature verification via admission, configure the corresponding policy prior to deployment. Running `cosign verify` manually on a developer laptop does not become an enforced cluster policy.

### Step 6 — Reconcile artifact and workload

Record the image ID/digest used by the Pod, container ID, Pod UID, and node. Compare the digest against the release record. Inspect the effective security context, probe status, events, and logs. If the manifest declares an approved digest yet the observed workload differs, halt the release and investigate the source of change.

## 11. Reading failures by lifecycle stage

| Symptom | Suspected stage | Evidence to inspect |
|---|---|---|
| CI fails to checkout/build | Source, runner, or build context | Commit, repo permissions, runner logs, `.dockerignore`, dependencies |
| Build succeeds but image scan fails | Image evaluation | Findings, package paths, CVE database, severity policy and exceptions |
| Push rejected | Registry/authentication | Token permissions, repository, quota, TLS, and audit logs |
| ImagePullBackOff / ErrImagePull | Node pulling image | Pod Events, image reference, registry credentials, DNS/TLS, image architecture |
| Pod rejected by admission | Deployment policy | API server messages, RBAC, Pod Security, signature/digest, and policies |
| Pod Pending | Scheduling | Events, requests/limits, quotas, taints/tolerations, affinity |
| CreateContainerError | Kubelet/runtime/Pod config | Kubelet events, mounts, security context, runtime logs |
| CrashLoopBackOff | Entrypoint/runtime app | Current and previous logs, exit code, command, env, volumes, probes |
| Container Running but Pod NotReady | Readiness/dependencies | Readiness probe, endpoints, networking, dependencies, and app logs |
| Workload running with abnormal behavior | Runtime/host/workload | Runtime alerts, audits, process trees, network flows, file access, and node events |

These states are directional clues, not root-cause conclusions. For example, `CrashLoopBackOff` indicates the container restarted repeatedly with backoff; read exit codes and logs to determine whether the process exited due to config, app errors, or another reason.

## 12. End-to-end security control points

| Boundary | Security question | Evidence to retain |
|---|---|---|
| Source → CI | Who modified code/pipeline? Are dependencies trusted? | Commit, reviews, SAST/SCA/secret scan results |
| CI → image | Are the builder and build inputs controlled? | Build ID, builder identity, build parameters, provenance |
| Image → release | Does the artifact have CVEs/secrets? Can components and origin be verified? | Scan report, SBOM, digest, signature, attestations |
| Release → registry | Who can push/overwrite/distribute? | Audit log, token permissions, tag policy, registry digest |
| Registry → cluster | Is the approved artifact actually deployed? | Image digest, pull identity, admission decision |
| Control plane → node | Does the Pod have appropriate privileges and resources? | Manifest revision, RBAC, policy results, scheduling events |
| Runtime → process | How is the process isolated and restricted? | Effective security context, runtime config, node/kernel version |
| Process → operation | Does the application show anomalous behavior? | Logs, metrics, audits, runtime alerts, and incident timeline |

Effective controls require clear owners and actionable rules. For instance, "scan images" is too vague; you must specify which scanner, which digest, which threshold, who triages exceptions, where results are stored, and whether the cluster blocks non-compliant artifacts.

## 13. Self-check scenarios

**Scenario 1.** The pipeline scan of `my-service:1.2.0` passes, but the tag is overwritten before the cluster pulls. The cluster deploys the new image. Why did the earlier scan not ensure safe content?

**Suggested answer:** Tags can change the content they reference. Release by digest, enforce tag protection, and verify signatures/provenance per policy.

**Scenario 2.** An image has a valid signature, yet the Pod requests `privileged: true` and mounts the host's `/var/run`. Should it be accepted solely because the signature is valid?

**Suggested answer:** No. A signature verifies origin/identity under a trust policy; admission and runtime security must independently evaluate Pod privileges, host mounts, and business necessity.

**Scenario 3.** `kubectl get pods` shows `Running`, yet the Service routes no traffic to the Pod. What should you inspect?

**Suggested answer:** Readiness probe, EndpointSlice/Service selector, application listening port, network policies, and logs. `Running` only reflects that the process/container exists.

**Scenario 4.** The node fails to pull a private image, even though a developer can pull it on a laptop. Why?

**Suggested answer:** Identity and credentials on a laptop are not automatically shared with nodes/Pods. Inspect `imagePullSecrets` or cluster pull identity setup, along with DNS/TLS/registry connectivity.

**Scenario 5.** An image's SBOM does not list a package affected by a newly disclosed CVE. Can you conclude the workload is unaffected?

**Suggested answer:** Not yet. Verify SBOM coverage, how packages are bundled, unrecognized dependencies, vendored binaries, and scanner data. An SBOM is point-in-time, tool-dependent component evidence, not an absolute guarantee.

## 14. Release checklist from source to runtime

Before allowing a workload into operation, development and operations teams can use this checklist:

- [ ] Source commits and pipeline changes are reviewed; dependencies use lockfiles/trusted sources.
- [ ] Build runners are isolated with least privilege; secrets are never embedded in images or logs.
- [ ] Build context is scoped; Dockerfile uses approved base images and minimizes unnecessary packages.
- [ ] Application runs non-root where compatible; final image omits build tools and unneeded secrets.
- [ ] Tests, SAST, secret scans, dependency scans, and image scans run according to policy.
- [ ] SBOM and provenance are generated and bound to the exact image digest.
- [ ] Signatures are created by a trusted identity; verification rules are defined.
- [ ] Registry enforces TLS, least-privilege push/pull, auditing, and tag protection.
- [ ] Deployment references an approved digest; admission enforces required policies.
- [ ] Pod has suitable security context, requests/limits, probes, service account rights, and network policies.
- [ ] Nodes/runtime are patched with proper isolation; pull credentials are managed securely.
- [ ] Logs, metrics, audits, and runtime monitoring suffice to trace containers back to image digest and CI run.
- [ ] Processes exist for updates, rollbacks to known digests, and responding when malicious artifacts/workloads are detected.

Tailor this checklist to workload criticality and platform specifics. If an item does not apply, document the reason, approver, and review expiration date.

## 15. Takeaways

The lifecycle from source code to a running container is a handoff chain across multiple components:

- **Source and CI** establish inputs, verify changes, and produce artifacts.
- **Builder** transforms source/dependencies into an image.
- **Scans, SBOM, provenance, and signatures** provide evidence of components, risks, and artifact origin.
- **Registry** stores and distributes images.
- **Admission and orchestrator** decide which configurations are accepted and where workloads run.
- **Kubelet and runtime** pull/prepare images, establish isolation, and launch processes.
- **Probes and monitoring** assess serving readiness, record state, and detect anomalous behavior.

To secure containers, maintain a verifiable link across **commit → build → image digest → release evidence → deployment revision → running Pod/container**. During an incident, this chain identifies what artifact came from where, who approved it, what the cluster deployed, and what the process is actually doing.

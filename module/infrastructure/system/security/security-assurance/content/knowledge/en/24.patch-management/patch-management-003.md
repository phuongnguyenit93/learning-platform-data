# Runtime Patching: Updating and Proving Execution Environments Are Patched

## 1. What Is Runtime Patching and Why Does It Matter?

A Java learning platform development team discovers a vulnerability in the Java Runtime version running in production. The team updates `pom.xml`, upgrades several libraries, and runs Maven tests successfully. Source-level SCA tools no longer flag the application libraries. However, the production container still starts with the old JDK/JRE present in the base image. Is the runtime vulnerability resolved?

**No.** Upgrading application dependencies does not mean the Java Runtime, native libraries, or OS packages inside the container have changed. Conversely, pushing a new image to a registry does not prove the cluster deployed it: workloads may still run an old image digest, nodes may not have rotated, or one replica may remain unupdated.

**Runtime patching** is the process of applying and verifying fixes, security updates, or appropriate alternatives for **the execution environment components** that an application depends on at runtime. Scope can include the Java Virtual Machine (JVM), Java Runtime/JDK, application servers, native libraries, OS packages, container base images, agents, sidecars, and related platform layers.

What makes runtime patching distinct is having to answer two questions simultaneously:

1. **Does the chosen runtime build actually remediate the issue under the applied configuration?**
2. **Are user-serving instances/workloads actually running that verified build?**

In the **Patch management** chapter of **SECURITY_SECURITY_ASSURANCE**, runtime patching is a **continuous security assurance** activity: identifying risks and control requirements, selecting fixes, pre-release testing, deployment tracking, evidence retention, auditing, and addressing remaining findings.

### Learning Objectives

After this lesson, you can:

1. Distinguish runtime patching from library updates, rebuilds, restarts, hot patches, and infrastructure updates.
2. Accurately inventory running runtime versions and dependency layers in target environments.
3. Evaluate patches by affectedness, exploitability, impact, compatibility, and deployability.
4. Design workflows for preparation, testing, rolling rollout, verification, and patch monitoring.
5. Analyze cases where a new image is built but pods/hosts still run the old runtime.
6. Formulate assurance claims and evidence proving patches are applied in the right scope.
7. Manage rollback risk, exceptions, emergency patches, and patch debt.

## 2. Identifying the Exact "Runtime" in Architecture

Runtime is more than a `java -version` line. A Java application spans multiple execution software layers:

| Layer | Illustrative Component | Example Issues Requiring Patching |
|---|---|---|
| **JVM/JDK/JRE** | Java VM, class libraries of the JDK distribution | Data processing flaws, TLS, standard library, JVM/JIT bugs |
| **Application server** | Embedded servlet container or standalone server | HTTP handling, session, request parsing flaws |
| **Framework/runtime library** | Spring Framework, logging, JSON/XML parsers | Vulnerabilities in code invoked by the app at runtime |
| **Native library** | OpenSSL or native libraries invoked via process/JNI | Flaws in native code, native parsers, crypto |
| **Base image/container userland** | OS packages, libc, CA bundle, and tools in image | OS package or trust store vulnerabilities |
| **Runtime agent/sidecar** | APM agent, service mesh proxy, secret agent | Flaws in agents or proxies running with significant privileges |
| **Container host/node** | Kernel, container runtime, kubelet, node OS | Vulnerabilities affecting multiple workloads on the same node |
| **Orchestration platform** | Kubernetes control plane, ingress controller, managed services | Flaws and security configs of operational components |
| **Dynamically loaded software** | Plugins, external JARs, runtime-loaded artifacts | Version drift, components outside build inventory |

Not every component in this table is updated by the same team or operation. For example:

- Changing the **JDK in a container image** usually requires rebuilding and replacing the running image.
- Patching the **node kernel** is not solved by rebuilding a JAR; it may require updating nodes or switching node pools.
- Updating a **service mesh sidecar** may be managed by the orchestration platform, independent of app release cycles.
- A **Java agent** attached to the JVM may have its own lifecycle and compatibility requirements.

### Distinguishing Actions Often Loosely Called "Patching"

| Action | What Actually Happens? | Can You Conclude Runtime Is Patched? |
|---|---|---|
| **Upgrade app dependency** | Changes library version in build | Only if the finding belongs to that library and artifact/runtime updated |
| **Rebuild image** | Creates a new image from source/base image | Not yet; must verify base layer, digest, and deployment |
| **Restart process** | Restarts the same binary/image/config | Usually changes no patch state if components remain old |
| **Redeploy same mutable tag** | Pulls or reuses the named tag | Not yet; tags do not guarantee a new digest |
| **Rolling update** | Instances replaced sequentially by new build | Only when all in-scope workloads run the fixed build and pass health/security checks |
| **Host patch** | Updates packages/OS on the host | Must verify package is active and check restart/reboot requirements |
| **Live patch / hot patch** | Applies modifications to running system via supported mechanism | Only within the scope and conditions guaranteed by that mechanism; restarts may still be needed |
| **Mitigation** | Restricts exploit paths, disables features, reduces privileges | May reduce risk, but does not mean runtime is fixed |

**Restart is not a patch.** If a process restarts with the same vulnerable JDK, the result is merely a fresh instance running the old build. Conversely, if a host package changed while a process holds the old loaded library, assess whether a restart or reboot is required for the fix to take effect.

## 3. Security and Assurance Objectives of Runtime Patching

A runtime patching program should achieve:

1. **Accurate inventory:** know which components run where, and who owns them.
2. **Risk-based prioritization:** know which builds are affected and when remediation is due.
3. **Trusted patch sources:** use releases/patches from trusted channels matching support policies.
4. **Compatibility:** new builds do not break security controls or critical functionality.
5. **Controlled rollout:** replacing instances does not cause outages or open unexpected attack paths.
6. **Runtime verification:** verify the running environment, not just source or intended images.
7. **Traceable evidence:** link advisory → patch decision → build → test → artifact → deployment → observed runtime.
8. **Continuous monitoring:** detect reappearing old runtimes, drift, or new advisories.

```mermaid
flowchart TD
    A["Advisory / asset inventory / detection"] --> B["Affectedness and risk assessment"]
    B --> C["Select patch + trusted distribution source"]
    C --> D["Build new image / package"]
    D --> E["Compatibility and security regression checks"]
    E --> F{"Criteria met?"}
    F -->|No| G["Revise plan / mitigation / exception"]
    G --> C
    F -->|Yes| H["Change approval and rollout"]
    H --> I["Verify actual runtime"]
    I --> J{"Right version and controls active?"}
    J -->|No| K["Containment / remediation / rollback decision"]
    K --> C
    J -->|Yes| L["Record evidence, close finding within scope"]
    L --> M["Monitor drift / new advisories"]
    M --> A
```

Key condition: **"deployed" and "vulnerability remediated" are two distinct claims**. A deployment controller reporting success does not prove the new runtime eliminates the affected condition, nor guarantee every instance runs the right build.

## 4. Inventorying the Actually Running Runtime

### 4.1. Sources to Cross-Check

| Source | Helps Identify | Limitations |
|---|---|---|
| `pom.xml` / Gradle manifest | Declared app dependency versions | Does not show production JDK or OS packages |
| Maven dependency tree | Libraries resolved for a build/scope | Does not cover all OS packages or dynamically loaded runtimes |
| Dockerfile | How the image is intended to be built | Tags/base images can change; does not prove deployed output |
| JAR/image SBOM | Component list per tool scope | May miss native/dynamic assets or mis-map |
| OCI manifest/image digest | Exact referenced image contents | Does not prove processes are running that image |
| Kubernetes Deployment/Pod spec | Declared image and rollout status | Must cross-check `imageID` and actual pods |
| Runtime inspection | Effective process/JDK versions and packages | Depends on inspection method, privileges, and instance count |
| Host/managed node inventory | Kernel, OS, and node runtime | Does not reveal versions inside every app container |
| CMDB/asset inventory | Owner, criticality, environment, deployment | May be stale; must reconcile against reality |

A single source is rarely enough. For a Java Runtime issue, link at minimum:

**Service/release → container/image digest → JDK vendor/build in image → running workloads → advisory/patch status.**

If the vulnerability lies in the node kernel, extend linkage to **node identity, kernel version, node image/patch level, workloads on the node, and reboot status**.

### 4.2. Verifying the Java Runtime

In authorized environments, inspect:

```bash
# Read the version of the java executable invoked in the current environment.
java -version

# Inspect vendor, VM, and runtime path of the current java command.
java -XshowSettings:properties -version
```

Key outputs include Java feature version, update/security update level, vendor/distribution, VM build, and system architecture. **Do not compare only major versions like Java 17 or 21.** Two builds of the same major version can have different security patch levels; vendors also differ in versioning/backport conventions and fix schedules.

Running `java -version` in a developer's terminal **does not prove the production runtime**. Execute against the target workload or collect trustworthy data from running-process inventory/telemetry.

For running applications, avoid inferring the runtime from `PATH` when multiple JDKs exist. Use process metadata, startup metadata, runtime diagnostics, or platform inventory mechanisms to match the actual JVM executable in use.

### 4.3. Inspecting Running Containers and Pods

The following commands are **read-only status checks**; they require appropriate permissions, exact context/namespace, and must not log full secrets:

```bash
# View declared image and pod status of the target service.
kubectl -n learning get deployment grade-service -o wide
kubectl -n learning get pods -l app=grade-service -o wide

# Read pod name, declared image, and actual imageID per container.
kubectl -n learning get pods -l app=grade-service \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{" "}{.image}{" "}{.imageID}{"; "}{end}{"\n"}{end}'
```

In Docker/Kubernetes, distinguish tag-based image references, registry image digests, and pod `imageID`/runtime identities. The format of `imageID` varies by container runtime; for multi-platform images, compare at the proper level between image index digests and per-platform manifest digests.

Do not conclude a cluster is patched by inspecting one pod. Check all replicas, in-scope namespaces/regions/tenant deployments, and background workers or periodic jobs that might use old images.

### 4.4. When Containers Are Minimal

Distroless or minimal images may lack a shell, `java` CLI on `PATH`, or package managers. Do not add a shell to production images just for inspection. Instead:

- Capture version/build metadata and SBOMs in CI via controlled mechanisms.
- Use image provenance, digests, and manifests/attestations to verify build origins.
- Use platform-trusted inventories/agents or management interfaces.
- Cross-check configs and process info via properly privileged debug mechanisms without altering release images.

The goal is trustworthy evidence without expanding the runtime attack surface.

## 5. Determining Whether a Patch Applies to Your Environment

A scanner alert alone is insufficient to conclude an entire JVM upgrade is needed. Initial assessment should clarify:

1. **Component identity:** affected vendor, distribution, package, module, or library.
2. **Affected versions:** version range, build, configuration, and platform stated in the advisory.
3. **Actual presence:** is the component in the running runtime image, host, or agent?
4. **Affected function:** is the flawed feature/class used or reachable?
5. **Exposure:** where can an attacker reach it, and what privileges/conditions are required?
6. **Threat signals:** are there exploitation alerts, KEV listings, or intel raising urgency?
7. **Fix availability:** what patch, backport, or mitigation has the vendor released?
8. **Patch prerequisites:** OS version, CPU architecture, configs, license/support, and compatibility changes.

### 5.1. Java Runtimes Have Multiple Distributions

Applications may use OpenJDK distributions from different vendors. Even within the same Java major version, they can differ in:

- Vendor release cadence and support levels.
- Version strings, build numbers, and backported fixes.
- Included package/binary scope.
- CA certificates/truststores, crypto mechanisms, and defaults.
- Platform/OS architecture requirements and test scope.

Therefore, cross-check the **advisory of the exact vendor/distribution and actual binary**. Never assume a package is vulnerable solely from a short version number if the vendor backported the patch; conversely, never assume safety solely because a tag name looks recent.

### 5.2. Signals Supporting Prioritization

| Signal | Meaning | What Must Not Be Inferred |
|---|---|---|
| **CVE/advisory** | Identifies vulnerability, versions, and remediation | All runtimes are equally affected |
| **CVSS** | Technical severity per scoring metrics and version | Probability the service will be exploited |
| **EPSS** | Estimated probability a CVE is exploited within model forecast window | Probability specific to the organization's workload |
| **CISA KEV** | Signal that CVE has known real-world exploitation per catalog criteria | That the service has been compromised |
| **Vendor patch notes** | Fixed builds, changes, requirements, and guidance | That the patch is deployed on organizational systems |
| **Inventory/exposure** | Services/instances within affected scope | Absence of bypass paths or dynamically loaded components |
| **Incident/runtime telemetry** | Indicators of attack or abnormal activity | Absence of logs means no attack occurred |

Prioritize remediation by **actual risk**, not solely by CVSS score or scanner noise. In a multi-tenant system handling exam grades, a flaw enabling unauthorized data reads or exam disruption may demand faster action than a finding affecting only a low-privilege test environment.

## 6. Lifecycle Workflow for Runtime Patching

### Step 1 — Intake Alert and Scope

Receive advisories, scanner reports, incidents, or vendor notices. Link the finding to services, environments, owners, runtime builds, image digests/nodes, and relevant sensitive data.

### Step 2 — Verify Affectedness and Assess Risk

Cross-check versions, configurations, exploitability, threat signals, and business impact. Weigh both the impact of delaying the patch and the disruption risk of updating.

### Step 3 — Select Patch Source and Deployment Strategy

Choose a supported vendor distribution/version; verify download/image source, signatures/digests where applicable. Decide whether to patch the **application image**, **nodes**, **agents/sidecars**, or coordinate across layers.

### Step 4 — Evaluate Compatibility Changes

Read release notes/security notes and changes potentially affecting TLS, crypto, truststores, bytecode, reflection, GC, JNI, serialization, timezones, performance, and application behavior.

### Step 5 — Build New Artifact and Update Inventory

Rebuild from approved sources/recipes, lock dependencies, and store artifact digests, SBOMs, provenance, and test records. Avoid modifying running containers directly in irreproducible ways.

### Step 6 — Pre-Deployment Testing

Run unit/integration/security regression tests, verify connectivity and critical business flows, review security configs, and run appropriate fault/recovery tests. If patching nodes, use canary environments or nodes to verify workload compatibility.

### Step 7 — Approve and Execute Controlled Rollout

Define windows, rollback/roll-forward capabilities, canary or rolling rollout, stop conditions, monitoring, and accountable owners.

### Step 8 — Verify Actual Runtime

Reconcile digests, runtime versions/builds, and updated replica/node counts; verify controls and health of the new build; confirm no old instances remain outside approved exception scopes.

### Step 9 — Record Evidence and Manage Findings

Close findings only once criteria are verified. Record results, residual gaps, risk decisions, and full traceability from advisory to deployment.

### Step 10 — Continuous Monitoring

Monitor runtime drift, image/node pool changes, new advisories, restarted old instances, release policy updates, and expiring exceptions.

**Patch management does not end at a "green pipeline".** It concludes with a verified claim for the actual running runtime, transitioning into continuous monitoring.

## 7. Designing Strategies Across Runtime Layers

| Patch Scope | Common Approach | Operational Risks to Weigh | Core Evidence |
|---|---|---|---|
| JDK/JRE in image | Pick new base image, rebuild app image, redeploy | Compatibility, memory/GC, TLS, startup | Vendor/build version, image digest, pod runtime |
| OS packages in image | Rebuild from patched base image; scan final image | Native dependency ABI, missing packages, architecture | SBOM/image scan and deployed digest |
| Embedded app server | Update dependency/server, build, and test | Sessions, HTTP handling, API changes | Resolved dependency, regression, artifact scan |
| Native/JNI component | Upgrade native package and Java bindings as needed | ABI, load paths, crashes, platform behavior | Runtime loaded module/version, tests |
| Agent/sidecar | Update agent/proxy per platform lifecycle | Telemetry, TLS, network, overhead | Sidecar/agent version per pod |
| Node OS/kernel | Replace or update nodes, verify reboot/patch level | Workload disruption, PDB, capacity, storage/network | Node image/kernel, rollout, scheduling |
| Container runtime/Kubelet | Update per platform lifecycle | Multi-workload impact, cluster compatibility | Node agent/runtime inventory, node tests |
| Managed platform | Follow provider update/maintenance channels | Shared responsibility, version drift | Provider evidence, observed config, acceptance tests |

**Responsibility boundaries must be explicit.** With managed Kubernetes, the provider may handle parts of the platform control plane, yet operations teams may still manage node pools, runtime images, sidecars, and dedicated verification requirements.

### 7.1. Do Not Patch "In Place" When Immutable Artifacts Are Feasible

In container environments, prefer building a new image and replacing instances running old images rather than installing packages directly inside running containers. Reasons:

- Easy linkage from patch to source, build, SBOM, and digest.
- Reproducible, auditable, and controllable rollbacks.
- Avoids divergence between fresh images and runtime state.
- Better detection of unupdated workloads.

However, image immutability **does not mean** patches are active on nodes or dynamic layers; verify each finding type individually.

### 7.2. Hot Patching / Live Patching

Some platforms support patching code or kernels while running. That does not mean every JDK or OS vulnerability can be patched without restarting. When using hot patching:

1. Does the vendor support the patch for the exact version and environment?
2. Which layer does it apply to: kernel, process, or library?
3. Does it require special agents/privileges or carry support caveats?
4. Is there evidence the patch is actually active, not just "installed"?
5. After a restart/reboot, does the patch persist properly?
6. Is there a rollback and incident plan if the patch fails?

Never use "hot patch" as marketing for replacing a binary and restarting a process. The two mechanisms have different assumptions and evidence.

## 8. Java/Spring Boot Example: Selecting a New JDK and Rebuilding the Image

Suppose `grade-service` runs Java in a container image serving exam results. A scanner alerts on a Java Runtime component for which the vendor has released a fix. The team selects a supported JDK build, rebuilds the image, and deploys by digest.

### 8.1. Illustrative Dockerfile

```dockerfile
# Conceptual example: replace <verified-base-digest> with the real digest
# of an approved base image.
FROM eclipse-temurin:21-jre@sha256:<verified-base-digest>

# JAR path is illustrative; artifact must be built/tested before this step.
WORKDIR /app
COPY --chown=10001:10001 target/grade-service.jar /app/grade-service.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/grade-service.jar"]
```

This is **not a verbatim production Dockerfile**, as the digest and JAR name are placeholders. Production pipelines must verify image sources, digests, and how tested JARs enter builds. Depending on design, digest pinning must pair with a process to **proactively update** patched digests; pinning an old digest indefinitely preserves vulnerabilities.

### 8.2. What Must Be Checked in the New Base Image?

| Item | Question |
|---|---|
| Vendor/build | Exact JDK distribution, update version, and announced security patch? |
| OS architecture | Matches `linux/amd64`, `linux/arm64`, or node architecture? |
| OS userland | Required packages and native libraries updated? |
| Truststore | Do CA certificate, algorithm, and TLS policy changes break integrations? |
| JVM behavior | Did startup, memory, GC, JIT, reflection, or module access change? |
| File permissions | Do non-root, least-privilege filesystem, and writable dirs still work? |
| Security agents | Are APM, profiling, service mesh, and native integrations compatible? |
| SBOM/SCA | Does the new artifact have complete inventory and avoid reintroducing flaws? |
| Provenance | Are builder, source, workflow, and output digest traceable? |

A JDK update can impact systems without changing application APIs. For example, truststore or algorithm default changes may cause connections to legacy services to fail. Critical TLS/authorization connectivity tests belong in the patch plan, not just isolated unit tests.

### 8.3. Do Not Overlook the Java Runtime Inside the Image

Java libraries packaged in the JAR and the Java Runtime installed in the image come from separate update streams. For instance, `mvn dependency:tree` does not necessarily reveal JDK or OS components. For Java Runtime vulnerabilities, rely on **runtime image and distribution metadata** and verify the actual launched runtime.

When using multi-stage Docker builds, inspect the **final runtime stage**. Upgrading the compiler JDK in the builder stage does not ensure the JRE in the final stage was upgraded. Conversely, upgrading the final-stage JRE does not patch vulnerable build plugins in the build stage; those carry separate supply-chain risks.

## 9. Rolling Update and Canary Rollout Workflows

Runtime patching may require restarts or instance replacements. Rollouts must avoid creating security gaps or business disruption.

### 9.1. Common Strategies

| Strategy | Characteristics | Suitable When |
|---|---|---|
| **Rolling update** | Gradually replaces old replicas with new ones | Stateless services or good readiness and capacity |
| **Canary** | Shifts a small traffic/instance share to the patched build | Need to observe regressions before broad rollout |
| **Blue-green** | Prepares a new environment, then switches traffic | Sufficient infrastructure and state sync capability |
| **Maintenance window** | Planned downtime or load reduction for updates | Apps hard to update zero-downtime, special requirements |
| **Node replacement/drain** | Replaces nodes or shifts workloads to patched nodes | Kernel, container runtime, or host OS patches |
| **Emergency mitigation** | Restricts attack paths while preparing the patch | Fix cannot deploy immediately or risk is escalating |

No single strategy is inherently safest for all systems. Canaries can prolong how long vulnerable builds keep running; blue-green can cause data or policy drift between environments. Choose based on exploitation speed, regression risk, traffic shifting, statefulness, and rollback plans.

### 9.2. Kubernetes Deployment Configuration Example

```yaml
# Illustrative configuration template, not a complete deployment manifest.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: grade-service
  namespace: learning
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: grade-service
  template:
    metadata:
      labels:
        app: grade-service
    spec:
      containers:
        - name: grade-service
          image: registry.example.org/learning/grade-service@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 20
```

**This template contains placeholders and omits full resource limits, permissions, `securityContext`, `startupProbe`, `resources`, network policies, or endpoint governance policies.** Actuator health endpoints must be properly configured/authorized and avoid leaking internal details. `maxSurge` and `maxUnavailable` values must account for spare capacity, availability requirements, and workload behavior; they do not automatically guarantee zero downtime.

### 9.3. Inspecting Rollout and Instances

```bash
# Monitor rollout status in the exact namespace.
kubectl -n learning rollout status deployment/grade-service

# Observe pods and actual imageIDs.
kubectl -n learning get pods -l app=grade-service -o wide

# Inspect revisions, events, and reasons for unready pods if any.
kubectl -n learning describe deployment grade-service
```

A successful `kubectl rollout status` is **operational evidence**, not sufficient proof the CVE is fixed. Compare JDK/OS package versions and digests across **all in-scope instances**, and verify security tests and critical configs post-deploy.

### 9.4. Draining Nodes for Kernel/OS Patching

In Kubernetes, draining nodes can disrupt workloads if scheduling, capacity, and PodDisruptionBudget (PDB) conditions are unmet. A patch plan must verify:

- Do target nodes have sufficient capacity for rescheduled workloads?
- Do PDBs and replica counts permit eviction?
- How are StatefulSets, local storage, or singleton workloads handled?
- Is the sequence of patch, reboot, and kernel/version verification enforced?
- Are network/storage/CSI/CNI components compatible?
- Post-replacement, does the service have sufficient ready endpoints without drift?

Do not run mass drain/reboot commands against production based solely on sample commands. This is potentially disruptive infrastructure change requiring planning, approval, monitoring, and recovery procedures.

## 10. Pre-Production Patch Testing

### 10.1. Functional and Compatibility Testing

| Test Group | What Must Be Proven |
|---|---|
| **Startup/smoke** | JVM boots, configs load, and health checks pass on the new image |
| **Unit/integration** | Business flows are not broken by the runtime update |
| **Authentication/authorization** | JWT/OIDC, tenant permissions, and object permissions work |
| **TLS/crypto** | HTTPS, mTLS, truststores, ciphers/protocols meet policy |
| **Database/messaging** | JDBC, transactions, serialization, and queues are compatible |
| **Native/agent** | JNI, image processing, APM/observability do not crash or bypass controls |
| **Data integrity** | No data loss/corruption; transactions and batches remain consistent |
| **Performance/capacity** | CPU, memory, GC pauses, latency, throughput within thresholds |
| **Resilience** | Retries, timeouts, failover, pod termination/graceful shutdown work |
| **Security regression** | Key negative tests still deny unauthorized access |
| **SBOM/SCA/artifact scan** | Affected version no longer exists in the artifact within verification scope |
| **Rollback/roll-forward readiness** | Recovery scenarios execute under approved conditions |

Testing should mirror production in Java vendor, base image, kernel, network policies, CPU architecture, and representative data. However, **staging passing does not prove production has no differences**; check drift and run post-deploy verification.

### 10.2. Special Java Runtime Edge Cases

- **JDK updates:** crypto algorithms, truststores, certificate validation, and security properties can change.
- **GC/JIT:** resource usage and latency may differ under real load.
- **Timezone/locale:** time calculations and exam/study schedules can be impacted if runtime tzdata changes.
- **Serialization/bytecode:** libraries using reflection or bytecode instrumentation may need testing.
- **JNI/native access:** depends on ABI and OS libraries; test on exact target architecture.
- **Java agents:** runtime patches can interact differently with profilers and security/monitoring agents.
- **Container memory limits:** heap settings and container limits must align to prevent OOMs.

A primarily security-focused patch can still trigger business outages. Compatibility testing aims to **reduce change risk**, not serve as an excuse to indefinitely delay patching actively exploited vulnerabilities.

## 11. End-to-End Example: Patching the Java Runtime of `grade-service`

### 11.1. Hypothetical Scenario

An exam results system uses Spring Boot, PostgreSQL, and Kubernetes. APIs process multi-tenant learner data. A hypothetical advisory warns that the running JDK build has an input-processing flaw under a specific configuration. The vendor released a supported update.

**No real CVE or vulnerable version numbers are asserted in this scenario.** This is a workflow illustration to avoid falsely implying a specific version is vulnerable.

Assume:

- The app runs 4 pods in namespace `learning`.
- Current deployment uses image digest `D-OLD`, containing runtime build `R-OLD`.
- New pipeline produces image digest `D-NEW` with runtime build `R-FIXED`.
- The service must prevent cross-tenant grade disclosure and maintain availability during exams.

### 11.2. Pre-Upgrade Triage

| Question | Action Required | Evidence |
|---|---|---|
| Which build is affected? | Cross-check vendor advisory with JDK distribution/build in image | Advisory, runtime inventory |
| Is it in production? | Read running image digests and runtimes across all pods | Pod/image status, SBOM, runtime metadata |
| Is there an exploit path? | Inspect inputs, endpoints, privileges, config conditions | DFD, logs, code/config review |
| Is a suitable fix available? | Select supported release for exact OS/architecture | Vendor patch notes, image source/digest |
| Any disruption risk? | Assess exam traffic, readiness, session state, capacity | SLOs, traffic patterns, rollout plan |
| Interim mitigation? | If patch cannot deploy immediately, restrict exposure per risk | Verified mitigation, exception if needed |

### 11.3. Build and Evidence Chain

```text
Advisory / Finding F-JDK-01 (hypothetical)
         |
         v
Risk assessment: grade-service, production, 4 pods, runtime R-OLD
         |
         v
Approved patch target R-FIXED
         |
         v
Reviewed Dockerfile/base image digest + trusted build
         |
         v
Security tests + compatibility tests + image/SBOM scan
         |
         v
Image artifact D-NEW + provenance + release approval
         |
         v
Canary / rolling update
         |
         v
Observe each pod imageID + runtime R-FIXED
         |
         v
Verify authz/TLS/health/performance + monitoring
         |
         v
Close F-JDK-01 for verified scope; retain evidence
```

If a scanner still reports the old version on one pod, the finding cannot be closed for the full `grade-service production` scope. Investigate whether that pod belongs to an incomplete rollout, an old Job, another deployment, or an artifact-layer mismatch.

### 11.4. Post-Patch Failure Scenario

During `D-NEW` rollout, two new pods fail readiness because TLS handshakes to a legacy integration fail. The system must not declare the patch "succeeded" simply because the new image was pushed.

Workflow:

1. Keep rollout within approved limits; monitor capacity of remaining ready pods.
2. Collect sanitized TLS errors, JDK version, truststore config, and affected endpoints.
3. Determine root cause: new runtime behavior, misconfiguration, invalid certificate, or legacy integration design.
4. Evaluate options: fix config/partner, roll forward, or conditional rollback.
5. **Never** disable certificate validation or enable weak protocols just to "get the service up quickly" without risk assessment and authority.
6. Re-run security regression and deployment checks after every change.
7. Document how long old instances remained active and the interim residual risk.

This illustrates **patch risk**: fixing one vulnerability must not disable other security controls.

## 12. Rollback Is Not Always a Safe Option

In routine changes, rollback is a standard recovery option. For security patches, rolling back to a vulnerable build can reopen an attack path.

### Decision Matrix When a Patch Causes Failures

| Condition | Path to Consider | Required Evidence/Approval |
|---|---|---|
| Minor flaw in new build, safely fixable via config | Roll forward/patch forward | Config tests, monitoring, security control verification |
| New build breaks critical availability | Containment and recovery assessment | SLOs, blast radius, risk owner, rollback/forward criteria |
| Old build has actively exploited vulnerability | Avoid uncontrolled revert; prefer reducing exposure or alternate fix | Threat signals, mitigation tests, emergency approval |
| Old build's risk is conditionally accepted temporarily | Scoped/time-bound rollback per policy | Exception, owner, expiry, monitoring, and re-patch plan |
| Data/schema migrated incompatibly | Safe application rollback may be impossible | Migration plan, data integrity validation, recovery |
| Multiple image versions running concurrently | Control mixed-version behavior and state | Compatibility tests, routing, pod inventory |

Rollback must be designed **before** deployment, especially when runtime updates alter schemas or crypto defaults. Do not auto-revert production to a vulnerable image just because a health check fails without weighing the vulnerability and impact.

### 12.1. Clear Patch States

| State | When Used |
|---|---|
| **IDENTIFIED** | Finding/advisory exists, affectedness not yet concluded |
| **AFFECTED_CONFIRMED** | Affected runtime and conditions verified |
| **PATCH_PLANNED** | Patch target and test/rollout plan selected |
| **PATCH_BUILT** | New artifact exists, not yet deployed |
| **PATCH_TESTED** | Pre-deploy tests passed within documented scope |
| **ROLLOUT_IN_PROGRESS** | Subset of instances updating |
| **DEPLOYED_NOT_VERIFIED** | Deployment reported complete, runtime/controls not yet proven |
| **PATCH_VERIFIED** | All in-scope targets confirmed running fixed build and meeting criteria |
| **MITIGATED_PENDING_PATCH** | Temporary control active, vulnerability not yet fully patched |
| **EXCEPTION_APPROVED** | Residual risk conditionally accepted by authority |
| **FAILED_ROLLOUT / ROLLED_BACK** | Failure/recovery occurred; actual risk and state must be recorded |

Labels are illustrative for workflow implementation. The key is never conflating **built**, **deployed**, and **verified patched**.

## 13. Post-Deployment Verification: Proving the Patch Is Active

### 13.1. Minimum Checks

1. **Deployment identity:** revision, image digest, and actual artifact match the approved release.
2. **Runtime build/version:** running process/JDK or OS/agent actually uses the fixed version.
3. **Coverage:** all in-scope pods, nodes, tenant environments, regions, workers, and scheduled jobs.
4. **Affectedness:** final binary/config no longer satisfies affected conditions per advisory/vendor.
5. **Security controls:** authorization, TLS, logging, secret handling, and related controls hold.
6. **Functional correctness:** service meets business requirements and acceptable SLOs.
7. **Monitoring:** alerts, telemetry, logs, and rollback triggers operate.
8. **Residual risk:** unpatched/untested portions have clear owners and decisions.

### 13.2. Do Not Confuse "Image Pulled" with Running Process

A node may pull a new image while an old pod keeps running. A pod may use a new image digest that still contains an old JDK due to a bad Dockerfile build or cache. A Java process may dynamically load plugins/JARs from an external volume. Therefore:

**Execute deploy → observe instances → inspect executing components → reconcile advisory → store evidence.**

Verification should rely on safe mechanisms with appropriate privileges and minimal production disruption. If processes cannot be accessed directly due to minimal images, combine inventory/provenance/attestation with grounded workload checks, and document remaining assumptions.

### 13.3. Drift and Automatic Pod Recreation

Post-patch, autoscalers, rollback controllers, CronJobs, or node replacements can respawn old instances if templates still reference vulnerable images. Therefore:

- Update the deployment configuration **source-of-truth** (GitOps/IaC/Helm charts if used).
- Check all templates, CronJobs, and workflows referencing runtime images.
- Enforce admission/policies to block banned digests from returning.
- Monitor image/runtime inventory and detect drift.
- Re-review exceptions if a new workload spawns outside the approved scope.

"Replaced pods today" is not enough to assert "no vulnerable runtime tomorrow".

## 14. Assurance Claims for Runtime Patching

A sweeping statement like "the system is fully patched" is too broad. Break it into scoped claims with criteria and evidence.

| Claim | Acceptance Criteria | Appropriate Evidence |
|---|---|---|
| **CLM-01: Runtime scope inventoried** | Services, images, nodes, agents, and owners complete for finding | Asset inventory, SBOM, cluster/node inventory |
| **CLM-02: Running builds identified** | Actual vendor/build/digest linked to every workload | Runtime metadata, observed `imageID`, node versions |
| **CLM-03: Patch resolves finding** | Patch target outside affected range or backed by backport proof | Vendor advisory, release notes, package patch evidence |
| **CLM-04: Patched artifact from trusted source** | Build, source, and inputs traceable | Build logs, provenance, artifact digest, registry policy |
| **CLM-05: Compatibility and security controls tested** | Key tests pass on matching image/build | Test suites, SCA, TLS/authz regressions, performance smoke |
| **CLM-06: Rollout covers full scope** | All in-scope replicas/nodes updated or excepted | Deployment history, pod/node reports, rollout records |
| **CLM-07: Runtime patch truly active** | Running process or host version/patch level meets requirement | Runtime inspection, diagnostics, reboot verification |
| **CLM-08: No security degradation from patch** | No weak protocols enabled, logging dropped, or auth checks loosened | Config diffs, security regressions, observability |
| **CLM-09: Residual risk governed** | Remaining findings have owners, expiries, mitigations/approvals | Risk register, exception records, control checks |
| **CLM-10: Post-deploy drift detected** | Old images blocked or flagged upon reappearance | Admission policies, alerts, inventory reconciliation |

### 14.1. A Condensed Assurance Case

```text
GOAL: Production grade-service no longer runs a Java Runtime
      affected by finding F-JDK-01 across all 4 replicas
  |
  +-- CLAIM A: Vendor patch target addresses the finding
  |     +-- EVIDENCE: Vendor advisory + runtime build information
  |
  +-- CLAIM B: Released image contains the target runtime
  |     +-- EVIDENCE: SBOM + base image digest + build provenance
  |
  +-- CLAIM C: Image passed compatibility and security testing
  |     +-- EVIDENCE: CI test results + negative authorization/TLS tests
  |
  +-- CLAIM D: Every in-scope production pod runs the approved image
  |     +-- EVIDENCE: Pod imageID/revision + runtime version per instance
  |
  +-- CLAIM E: Patch did not weaken critical controls
  |     +-- EVIDENCE: Post-deploy checks + monitoring + security review
  |
  +-- ASSUMPTION: No dynamically loaded runtimes/plugins outside inventory
  +-- LIMITATION: Node kernel patching is managed under a separate change
```

When a limitation could falsify a claim, narrow the scope or perform additional verification. For instance, fixing the Java Runtime does not allow claiming node kernels are patched.

### 14.2. Evidence Requires Provenance and Freshness

Good evidence retains:

- Finding/CVE/advisory, product, affected vendor/build, and patch target.
- Assets, environments, tenant/region scope, owner, and verification timestamp.
- Source commit, Dockerfile/recipe revision, JDK/base image reference, and digest.
- CI run ID, tests, scans, SBOM, provenance, and new artifact digest.
- Release approval, change record, rollout window, and per-instance running state.
- Before/after test results, security regressions, and health status.
- Open findings/exceptions, approvers, expiries, and next actions.

Store evidence with proper access controls and retention; omit registry tokens, secrets, or learner data from public reports.

## 15. Negative Tests and Fault Injection for Patching Workflows

Do not test only the success path. To assert the patch process works, test failure scenarios in authorized environments.

| Test | Setup | Expected Outcome |
|---|---|---|
| **Old runtime remains** | One replica still runs old digest/JDK | Patch coverage reports incomplete; finding stays open |
| **Wrong base image** | Pipeline builds new JAR, Dockerfile uses old JRE | SCA/SBOM or policy detects; release gate blocks |
| **Mutable tag drift** | Tag points to an image different from approved digest | Verification/admission rejects unapproved digest |
| **Sidecar omitted** | App patched, proxy/agent still on affected version | Inventory shows partial coverage; separate finding created |
| **Node not rebooted** | Host installed new package, old kernel still active | Running kernel verification fails; node patch incomplete |
| **Canary authz regression** | JVM update breaks control or auth config | Negative tests fail; rollout halts/escalates |
| **TLS incompatibility** | Endpoint relies on old certificate/algorithm | Caught in integration tests; validation not blindly disabled |
| **Pod restart with old template** | Autoscaler spawns pod from vulnerable image | Admission/inventory alerts and blocks reintroduction |
| **Version backport ambiguity** | Distro version string looks old, vendor backported | Neither auto-false-positive nor false-negative; vendor evidence saved |
| **Stale scanner data** | Scanner uses outdated advisory database | Record scope, update data, and re-evaluate |
| **Release verification skipped** | Deploy bypasses evidence requirements | Policy blocks or requires authorized audit/exception |
| **Rollback to vulnerable version** | Attempt to restore old image in test env | Triggers alert and requires risk decision |
| **Patch only staging** | Staging has new image, production remains old | Do not close production finding |
| **Patch beyond support boundary** | Using unsupported JDK or OS distribution | Gate or review flags; select supported target |

### 15.1. Test Business Controls Too

For example, a JVM patch affects serialization or the HTTP stack. The API may still return 200 for valid requests while leaking another tenant's data through a rare cache path. Thus, patch testing should prioritize risk-based **negative security regressions**: invalid tokens, cross-tenant access, revoked privileges, malformed inputs, transaction integrity, audit logging, and TLS failures.

### 15.2. Failure Injection Must Have Boundaries

When testing pod kills, network loss, DNS failures, service timeouts, or node drains:

- Use test environments or explicitly authorized production scopes.
- Define blast radius, stop conditions, and recovery capability.
- Never intentionally disrupt exams or sensitive operations outside plan.
- Record expected/actual results, timestamps, builds, and config changes.
- Verify post-test state is restored without leaving weakened policies.

Fault injection results prove behavior only under tested conditions; they do not automatically guarantee every real-world failure mode is controlled.

## 16. Emergency Patching and Patch Windows

Patching timelines should not rely solely on fixed maintenance schedules. When a vulnerability is actively exploited or critical assets face high exposure, urgent action may be needed.

### Risk Prioritization Model

| Criterion | Question |
|---|---|
| **Known exploitation** | Are there KEV signals, active exploitation, or relevant alerts? |
| **Exploitability** | Which actors can meet trigger preconditions, at which entry points? |
| **Impact** | How severe is learner data exposure, grade tampering, or exam outage? |
| **Blast radius** | How many services/tenants/nodes does one vulnerable runtime affect? |
| **Patch readiness** | Is a compatible patch, trusted image, and fast test/canary available? |
| **Mitigation feasibility** | Can exploit paths be closed temporarily while building/testing? |
| **Operational risk** | Could patching now cause outages or data loss? Are mitigations planned? |
| **Business constraints** | What windows do exam schedules, peak periods, and service duties permit? |

No single fixed timeline fits every organization. SLAs must reflect internal policies, risk appetite, asset criticality, and specific obligations; deferrals require proper authority and expiration.

### 16.1. Emergency Changes Still Require Evidence

An emergency patch may reduce approval rounds or test depth per predefined policy, but **must not skip**:

- Identifying exact affected assets/affectedness and patch target.
- Verifying patch source, artifact digest, and trust.
- Smoke tests for high-impact business flows and controls.
- Assigned owners, containment measures, and rollback/forward criteria.
- Verifying actual deployment and logging findings/decisions.
- Post-change review to supply remaining evidence, fix process gaps, and address technical debt.

An unrecorded emergency change can leave an organization blind to what is actually running and unable to prove the patch took effect.

## 17. Exceptions, Patch Debt, and Unsupported Assets

Not every runtime can be patched immediately. Legacy systems may run unsupported JDKs, older frameworks, or native modules incompatible with newer JDKs. This is a risk to manage, not an excuse to mark "safe".

### 17.1. Exception Record

```yaml
exception_id: "PATCH-EX-DEMO-01"
service: "legacy-report-worker"
runtime: "Legacy JDK distribution (illustrative)"
affected_finding: "F-RUNTIME-DEMO-01"
scope: "Internal worker, defined environment"
reason: "Application currently incompatible with fixed runtime"
residual_risk:
  impact: "Potential impact on confidentiality and availability"
  uncertainty: "Some plugins lack sufficient test coverage"
compensating_controls:
  - "Restrict network and identity access"
  - "Disable untrusted data sources"
  - "Monitor and alert on anomalous activity"
verification:
  - "Verify network policy at runtime"
  - "Negative tests on remaining permitted input paths"
owner: "service-risk-owner"
approval: "<authorized-approval-reference>"
expires_at: "<approved-expiry-date>"
reassessment_triggers:
  - "Compatible runtime becomes available"
  - "New exploit/KEV/threat signal"
  - "Exposure or controls change"
remediation_plan: "Replace legacy dependency, upgrade JDK, and retest"
status: "CONDITIONAL_ACCEPTANCE"
```

This template is **illustrative only**; populate with real data in practice. If no patch exists due to end-of-support runtime, invest in migration/replacement or stronger isolation. Exceptions must not perpetuate indefinitely via auto-renewal.

### 17.2. What Is Patch Debt?

**Patch debt** is the accumulated backlog and risk from deferred patches, severely outdated versions, incompatible dependencies, or lack of automated deployment/verification capabilities.

Consequences:

- Widening gap between running runtimes and supported releases.
- Large upgrades carry higher regression risk than small, steady updates.
- Inconsistent states across builds/regions/instances.
- Rising audit and incident response costs from poor inventory.
- Inability to apply emergency fixes rapidly.

Reduce patch debt through regular update cadences, clear ownership, standardized runtime images, automated testing, accurate inventories, and legacy retirement plans.

## 18. Roles and Responsibilities

| Role | Typical Responsibility |
|---|---|
| **Service owner** | Defines criticality, impact scope, change decisions, and finding remediation |
| **Development/Java team** | Evaluates JDK compatibility, updates build configs, fixes code/deps, runs regressions |
| **Platform/DevOps/SRE** | Manages base images, nodes, deployments, rollouts, monitoring, and drift |
| **Security/AppSec** | Provides triage criteria, advises on exploitability, verifies security controls/evidence |
| **Vulnerability management** | Coordinates inventory, finding lifecycles, SLAs, exceptions, and dashboards |
| **Risk owner** | Decides or approves residual risk within authority |
| **Change/release approver** | Confirms release criteria, maintenance windows, and change evidence |
| **Audit/assurance reviewer** | Samples evidence, evaluates control effectiveness, reviews conclusion quality |

A single patch can span multiple owner groups. For example, JDK updates may be proposed by the Java team, runtime images managed by Platform, rollouts executed by SRE, and exam-window risk accepted by the business/risk owner. Define RACI or responsibility matrices before emergencies strike.

## 19. Metrics for a Runtime Patching Program

| Metric | Meaning | Interpretation Caveat |
|---|---|---|
| **Runtime inventory coverage** | Percentage of workloads/nodes with known vendor, version, owner | Paper inventories may not match reality |
| **Patch compliance by asset criticality** | Percentage of assets meeting approved runtime baseline | Baselines must update as advisories evolve |
| **Time to triage** | Time from advisory/finding to owned affectedness assessment | Speed does not replace accuracy |
| **Time to deploy** | Time from patch availability to artifact/deployment swap | Deployment does not prove patched |
| **Time to verify** | Time from deploy to verified running runtime | Measure separately from time to deploy |
| **Vulnerable runtime exposure window** | Duration affected runtimes remain serving in scope | Cross-reference flaw disclosure and detection times |
| **Partial rollout count/age** | Workloads stuck in mixed-version states | Mixed versions may be tolerable within approved windows |
| **Rollback due to patch regression** | Count and causes of rollbacks | Rollback preventing outage is not failure, but poses security risk |
| **Unsupported runtime count** | Assets running end-of-support builds | Requires migration plan and risk acceptance |
| **Exception age/expiry** | Open/overdue exceptions and control verification | Never let exceptions replace patching indefinitely |
| **Patch verification evidence coverage** | Percentage of patches with artifact/instance evidence and tests | Do not count only "closed" tickets |
| **Runtime drift rate** | Frequency old versions/images reappear | Watch autoscaling/CronJobs/node replacements |
| **Emergency patch lead time** | Response speed upon severe threat signals | Speed must not trade away integrity checks |

**Never use "number of patches installed" as the sole safety metric.** What matters more is whether high-risk assets are patched on time, actually run the fixed build, and preserve security controls afterward.

## 20. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Updating `pom.xml` only for a JDK finding | Runtime image remains vulnerable | Identify affected layer and replace right runtime |
| Running `java -version` on dev laptop only | Does not reflect production | Inventory running processes/pods or env metadata |
| Using image tags to prove patching | Tags can be repointed | Pin/verify digests and release evidence |
| Rebuilding image without redeploying | Workloads still run old image | Rollout + runtime verification |
| Inspecting only one pod | Unpatched replicas/workers/nodes remain | Verify full scope and autoscaling templates |
| Restarting same binary and closing finding | Vulnerability not fixed | Verify effective version/patch level |
| Bumping build JDK while final JRE image stays old | Release lacks patched runtime | Review multi-stage Dockerfile and final artifact |
| Ignoring base OS, sidecars, or nodes | Portions of attack surface remain exposed | Layer-by-layer inventory with assigned owners |
| Running unit tests only | Misses runtime TLS/GC/agent/authz flaws | Targeted integration and security regressions |
| Defaulting to rollback to vulnerable build | Reopens attack path | Risk decision, containment, and roll-forward plan |
| Disabling TLS verification to fix post-patch errors | Weakens security | Fix root cause with review and testing |
| Closing ticket on green CI | Production may remain unupdated | Mark `PATCH_VERIFIED` only after runtime check |
| Suppressing scanner for vendor backport without proof | Hard to audit, risks missing flaws | Retain vendor patch evidence and scope |
| Ignoring CronJobs and intermittent workloads | Old runtimes reappear post-patch | Audit templates, job images, and policies |
| Unowned or expired exceptions | Persistent unaddressed risk | Proper approval, expiry, and re-review triggers |

## 21. Implementation and Assurance Checklist for Runtime Patching

### A. Inventory and Analysis

- [ ] Exact affected runtime layer identified: JVM, image OS, native lib, sidecar, host/kernel?
- [ ] Actual versions/builds/vendors and digests captured for all in-scope assets?
- [ ] Inventory covers services, pods/nodes, namespaces, regions, owners, and criticality?
- [ ] Advisories/affected versions/backports verified against the exact vendor?
- [ ] Exploitability, exposure, threat signals, and impact analyzed?
- [ ] Plan defined when patch cannot deploy immediately?

### B. Patch Preparation

- [ ] Supported patch target selected from trusted distribution channel?
- [ ] Base images, plugins, toolchains, and build inputs reviewed?
- [ ] New artifact has digest and appropriate SBOM/provenance?
- [ ] Release notes read and TLS, crypto, DB, JNI, agents, performance checked?
- [ ] Risk owner, rollout plan, and stop conditions defined?

### C. Testing and Deployment

- [ ] Key unit/integration/security regression tests passed?
- [ ] Canary/rolling strategy, capacity, readiness, and monitoring in place?
- [ ] Authorization, TLS validation, auditing, or secret handling not weakened?
- [ ] Node drain/reboot and PDBs accounted for if patching hosts?
- [ ] Clear decisions established for rollback, roll-forward, and containment?

### D. Post-Deployment Verification

- [ ] Image digest/deployment revision matches approved release?
- [ ] Running JDK/JRE/OS/agent versions meet target patch level?
- [ ] All in-scope pods, workers, CronJobs, and nodes inspected?
- [ ] Post-deploy security smoke tests and health/SLOs pass?
- [ ] No old runtimes respawned by autoscalers/templates?
- [ ] Findings closed on evidence, not pipeline status alone?
- [ ] Residual risks/exceptions have owners, expiries, and verified controls?
- [ ] Evidence stored with appropriate retention and audit trail?

Checklists help assess scope and progress. Security assurance conclusions must rest on **actual running runtimes, advisory conditions, and traceable tests/evidence**.

## 22. Scenario Exercise

A Java/Spring Boot platform has three components:

- **A — Grade API:** 4 Kubernetes pods; final image uses a JRE build with a security advisory; multi-tenant data.
- **B — Export worker:** spawned by a CronJob from an old image template, processing PDFs in the background.
- **C — Kubernetes nodes:** kernels have a separate finding; platform team updated packages on disk, but has not completed reboots/node replacements.

Engineering merged a PR updating Maven dependencies, built a new image, and pushed to mutable tag `release-latest`. Pipeline tests pass. One pod of A restarted, while the other three still run the old image. B's CronJob template was not changed. C still runs the old kernel.

**Tasks:**

1. Identify which claims remain **unproven** despite passing CI.
2. Distinguish the three patch scopes: JRE image, CronJob worker, and node kernel.
3. Build the required inventory table: asset, version, digest, owner, environment, status.
4. Propose how to select patch targets, verify sources, and test compatibility.
5. Design a canary/rolling rollout plan for A, template update for B, and node patching for C.
6. State conditions under which rolling back to old builds poses security risks.
7. Design three negative tests to detect lingering vulnerable images/JDKs/kernels.
8. Write an assurance claim for "all production Grade API is patched", with required evidence before closing findings.
9. Propose monitoring to prevent CronJobs/autoscalers from respawning old runtimes.
10. If B cannot be updated this week, what information is required for a conditional exception?

**Assessment hints:** Merged PRs and passing pipelines do not prove workloads changed. Inspect image digests, runtime builds per pod, CronJob templates, and running node kernels. Close findings strictly within evidenced scope; unpatched components need clear owners, mitigations/exceptions, or remediation plans.

## 23. Self-Review Questions

1. Why does updating a dependency in `pom.xml` not necessarily fix a JVM vulnerability?
2. What is the difference between "new image built", "deployment succeeded", and "runtime patch verified"?
3. When is restarting a process required for a patch to take effect, and when does restarting achieve no patching?
4. Why is `java -version` on a developer machine insufficient to close a production finding?
5. Why cross-check Java distribution/vendor and backports instead of comparing version strings alone?
6. How can a multi-stage Dockerfile cause confusion over which JDK is patched?
7. In a rolling update, what must be checked to ensure every in-scope replica was replaced?
8. A node installed a kernel patch without rebooting: how do you verify whether the kernel patch is active?
9. Which security tests should be prioritized when a JDK patch may affect TLS and authorization?
10. Why must rolling back to an older vulnerable image be treated as a risk decision?
11. How can an instance launched by an autoscaler post-rollout introduce drift?
12. How do you construct an assurance case tracing a patch from advisory to running workloads?

## 24. Key Takeaways

- **Runtime patching** updates and verifies **what actually executes**, not merely changing dependencies or rebuilding source.
- Inventory every layer accurately: **JVM/JDK/JRE, application servers, OS packages, native libraries, container images, agents/sidecars, nodes/kernels**.
- Traceable workflow: **advisory → affectedness/risk → patch target → trusted build → testing → artifact digest → rollout → observed runtime → evidence → monitoring**.
- **Tags, PR merges, CI passes, and rollout status** are helpful, but do not independently prove runtime is patched.
- Patching must balance security risk **and** compatibility/availability risk; rollback can reintroduce vulnerabilities into production.
- Exceptions require **owners, authority, compensating controls, expiries, and reassessment triggers**.
- Assurance claims must state **scope, versions, methods, tests, and limitations**; if unpatched pods/nodes remain, the entire environment cannot be declared remediated.
- Patch management is a **continuous** program encompassing post-deployment verification and drift detection.

### Reference Guidance

- **NIST SP 800-40 Rev. 4 — Guide to Enterprise Patch Management Planning: Preventive Maintenance for Technology:** guidance on structuring patch programs and reducing maintenance risk.
- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** controls covering flaw remediation, configuration, and change management.
- **CISA Known Exploited Vulnerabilities (KEV) Catalog:** signal of vulnerabilities exploited in the wild for prioritization.
- **FIRST Common Vulnerability Scoring System (CVSS) and Exploit Prediction Scoring System (EPSS):** supporting tools for severity and model-based exploitation likelihood.
- **JDK/runtime vendor documentation and security advisories:** defining fixed builds, affectedness scopes, distribution channels, and support.
- **Kubernetes Documentation — Deployments, Rolling Updates, PodDisruptionBudgets, Node Maintenance:** deployment and availability maintenance strategies.
- **OWASP Application Security Verification Standard (ASVS):** verification requirements for application controls to preserve during patching.
- **CycloneDX / SPDX and SLSA/in-toto:** references for SBOMs, provenance, and artifact traceability where applicable.

In real-world application, verify current documentation versions, advisories, tools, and organizational policies at decision time. **A runtime is considered patched within a defined scope only when evidence shows the fix is active on the actually running target and relevant security controls still meet criteria.**

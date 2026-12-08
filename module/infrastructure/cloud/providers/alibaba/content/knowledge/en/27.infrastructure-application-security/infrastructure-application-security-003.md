# Container Image Vulnerability Assessment and Patching Workflow

## 1. Context and Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners deploy applications on Alibaba Cloud using RAM, VPC, ECS, ACR, ACK, OSS, databases, and observability services. In the **Infrastructure and Application Protection** chapter, a key risk is **container images containing exploitable software**, secrets, insecure configurations, or malware, even when the application appears to run normally.

Running example: an `orders-api` service written in Java/Spring Boot is packaged as an OCI image, pushed to **Alibaba Cloud Container Registry (ACR)**, and run on **Container Service for Kubernetes (ACK)**. The image may include a JDK/JRE, OS libraries, Maven dependencies, and application code. If a CVE is discovered in an underlying library, **fixing Java source code alone is not enough**; you must know which layer contains the CVE, whether it affects the live service, how to build a clean new image, and how to prove Pods are running the patched version.

After this lesson, learners will be able to:

- Understand the layers composing an image and distinguish **known vulnerabilities (CVEs)**, misconfigurations, leaked secrets, and malicious behavior.
- Maintain an image inventory by **digest**, linking registry images to live ACK workloads and service owners.
- Scan images via **ACR Enterprise Edition**, **Security Center**, or suitable CI tools, understanding edition/region prerequisites and each scanner's limits.
- Triage findings by **severity, exploitability, exposure, blast radius, and patch availability**, rather than counting CVEs blindly.
- Execute the full lifecycle: **detect → prioritize → fix in build source → rebuild → rescan → sign → deploy → verify runtime → monitor**.
- Design gates blocking non-compliant images in pipelines/admission, manage time-bound exceptions, and handle emergency patches.
- Operate an auditable process without leaking credentials, manually patching running containers, or shipping new images merely because a single scan showed few CVEs.

**Scope:** architecture uses Alibaba Cloud ACR/ACK/Security Center and Java 21 examples. ACR/Security Center capabilities depend on edition, region, configuration, and permissions; all CLI, SLA, and policy examples are **learning templates**, not mandatory Alibaba Cloud policies.

## 2. What Actually Lives Inside a Container Image

An OCI/container image typically consists of **immutable layers**, a manifest, metadata, and a reference to a base image. When a Pod runs, the container runtime adds a writable layer on top of the image, but that layer **does not** modify the underlying image stored in ACR.

```mermaid
flowchart TB
    S["Java source + pom.xml<br/>Dockerfile + build config"] --> B["CI/CD Build"]
    O["Base image JRE + OS packages"] --> B
    B --> I["OCI image by digest sha256:..."]
    I --> A["ACR Enterprise registry"]
    A --> SC["Scan CVE / secrets / baseline / malware"]
    SC --> G{"Meets policy?"}
    G -->|No| F["Ticket, triage, patch, and rebuild"]
    F --> B
    G -->|Yes| K["Sign and release image digest"]
    K --> D["ACK admission + Deployment"]
    D --> P["Pod / container runtime"]
    P --> R["Monitor and rescan continuously<br/>as new CVEs are published"]
```

### 2.1. Risk Layers

| Component | Examples | Common Remediation |
| --- | --- | --- |
| **Base image / OS packages** | `glibc`, `openssl`, `zlib`, distro packages, JRE native libraries | Choose a maintained base image, update tag/digest and rebuild; check distro backported patches. |
| **JVM and Java runtime** | Outdated JRE/JDK or missing security fixes | Upgrade to a supported JDK patch version and update the runtime image. |
| **Application dependencies** | `spring-web`, `jackson-databind`, transitive Maven/Gradle libraries | Update BOM/dependency versions, remove unused libraries, rebuild the artifact. |
| **Third-party binaries and libraries** | Extra CLIs baked into the image, native libs, monitoring agents | Upgrade or remove them; verify vendor provenance and signatures. |
| **Dockerfile / build instructions** | Missing `USER`, overly broad `COPY`, secrets in `ARG`/`ENV`, sensitive files | Fix Dockerfile and build context, use BuildKit secrets, rebuild and inspect layers. |
| **Malware or sensitive files** | Webshells, private keys, tokens, `.env` baked into layers | Quarantine artifact, investigate incident, revoke/rotate secrets, clean source and rebuild. |
| **Runtime / cluster config** | Privileged Pods, hostPath, open egress, overly broad RAM roles | Fix manifests, Pod Security Admission/RBAC/NetworkPolicy; **image scanning does not replace runtime checks**. |

**Do not confuse "image scan PASS" with "the system is secure."** Scanners may miss zero-days, business-logic flaws, or dependencies dynamically loaded at startup. Conversely, a `HIGH` finding may warrant checking actual usage, distro backports, and exposure before setting remediation priority.

### 2.2. Tags and Digests Are Not the Same

- `registry.example.invalid/team/orders-api:1.4.2` is a **tag**; it can be overwritten unless an immutable tag policy is enforced.
- `registry.example.invalid/team/orders-api@sha256:<digest>` identifies the exact image manifest content (in practice, also accounting for multi-platform manifest lists and architecture).
- Two different tags can point to the same digest; the same tag can point to different digests over time.
- Scan results, Software Bills of Materials (SBOMs), signatures, test results, and release evidence should be bound to a **specific digest** to avoid tag mutation after approval.

Never use the `latest` tag or the Java version string in a Dockerfile as proof that running Pods are patched. Always inspect the **`imageID`/digest of running containers**.

## 3. Overview of Tools on Alibaba Cloud

### 3.1. ACR Enterprise Edition: Scanning at the Registry

In **Container Registry Enterprise Edition**, navigate to **Instances → select instance → Security and Trust → Image Scanning** or repository → Image Version → Security Scan (menu labels vary by UI). ACR documentation describes two scan engines:

| ACR Scan Engine | Primary Scope | Notes |
| --- | --- | --- |
| **Trivy Scan Engine** | OS package and application dependency vulnerabilities | Regularly updated vulnerability database; does not support the **Fix** feature for system vulnerabilities in ACR. |
| **Security Center Scan Engine** | System/application vulnerabilities, baseline risks, malicious samples | Provides fix guidance and the **Fix** feature for supported system vulnerabilities; requires enabling related service authorizations. |

ACR provides **scan rules** on push, manual scans, and delivery chain integration to block artifacts that fail policy. **Do not assume every registry or image is scanned automatically**: verify enabled rules/policies, edition, scan quotas, and task status. ACR documentation notes an important limitation: the Trivy engine can fail if **a single layer exceeds 3 GiB**; in that case, use the other engine or reduce layer size.

After scanning, inspect `CVE number`, severity, package, installed version, fixed version (if any), layer/location, and status. An old scan may become stale as new CVEs are disclosed; rescan on a schedule and whenever the digest changes.

### 3.2. Security Center: Broad Risk Categories and Runtime Context

**Security Center → Protection Configuration → Container Protection → Container Image Scan** manages image scanning and risks. Per 2026 documentation, categories include:

1. **System Vulnerability**: OS/library vulnerabilities; some have quick fixes.
2. **Application Vulnerability**: application dependencies/middleware; typically requires version/config updates and rebuilding.
3. **Image Baseline Check**: Dockerfile or security settings failing baseline rules.
4. **Malicious Image Sample**: malicious code/files; investigate origin before any use.
5. **Sensitive Image File**: configurations or files containing credentials, private keys, or sensitive data.
6. **Image Build Command Risks**: risky build commands, such as omitting `USER` or placing secrets in `ENV`.

**Critical licensing prerequisite:** container image scanning is a Security Center add-on; current documentation lists eligible editions for purchase as **Advanced, Enterprise, Ultimate, and Value-added Plan**. Security Center can synchronize repository metadata from both **ACR Enterprise** and **Personal**, but **scanning ACR images via this feature only supports ACR Enterprise Edition**. Never equate "seeing the repository in the UI" with "authorized to scan."

Costs and quotas depend on service tier and billing mode; do not assume a fixed flat rate. Before enabling wide scans across thousands of digests, verify quotas, regions, terms, and current pricing.

> **Source distinction:** ACR Image Scanning and Security Center Container Image Scan may share underlying scan engines, yet they differ in workflows, permissions, billing, and UI. If your organization also runs Trivy/SCA in CI pipelines, standardize the source of truth and triage ownership so duplicate CVE reports across tools are not mistaken for separate vulnerabilities.

### 3.3. ACK: Blocking at Deployment, Monitoring at Runtime

At **deployment** time, ACK can enforce **validating admission webhooks / image security policies** to reject workloads using non-compliant images (unscanned, severity above threshold, or invalid signatures); exact enforcement depends on available add-ons/controllers and editions. ACK documentation describes **kritis-validation-hook** for verifying image signatures integrated with ACR/KMS. **Image signing verifies integrity and publisher authenticity; it does not prove an image has zero CVEs.**

At **runtime**, Security Center provides capabilities to monitor running images/containers and emerging risks; kernel/node patching, privilege restrictions, and RBAC/NetworkPolicy remain separate defense layers. Static scanners do not replace runtime detection, host vulnerability scanning, and ACK node updates.

### 3.4. Where to Use Which Tools

| Stage | Tool / Method | Questions to Answer |
| --- | --- | --- |
| Pre-build | Maven/Gradle dependency scanning, secret scanning, SCA | Which transitive libraries are risky? Does the build context contain secrets? |
| Post-build | Local/CI Trivy/Grype, SBOM generator, container linter | What packages and CVEs are in the final image? |
| After push to ACR | ACR Image Scanning, Security Center scan (per edition) | Does the stored registry digest pass policy, and has the scan task completed? |
| Pre-deployment | CI/CD gate, signing, admission verification | Does the approved artifact match the exact digest and signer? |
| Post-deployment | ACK inventory, Security Center/runtime, monitoring | Are Pods running the new digest? Have new CVEs emerged? |

## 4. Building an Image Inventory by Digest

A patch program cannot operate with only a CVE list if it lacks visibility into **which images are running where**. A minimal inventory should track:

| Field | Example | Purpose |
| --- | --- | --- |
| Service / owner | `orders-api / team-orders` | Identify who must remediate and approve. |
| Environment, region, cluster, namespace | `prod / Singapore / ack-prod / orders` | Identify exposure and affected infrastructure. |
| Registry/repository + digest | `.../orders-api@sha256:...` | Immutable artifact identifier. |
| Build commit, release timestamp | `git commit`, build ID | Trace origin, reproducible builds, and rollbacks. |
| Base image and Java dependency BOM | `JRE 21`, `Spring Boot BOM` | Pinpoint risk origin. |
| SBOM and scan timestamp | CycloneDX/SPDX link, scanner/version/DB update | Evaluate evidence quality and freshness. |
| Open vulnerabilities, priority, ticket/SLA | CVE, severity, owner, due date | Coordinate remediation and reporting. |
| Runtime status | Pod count and `imageID` | Prove patches reached production. |

For namespaces containing Deployments, StatefulSets, DaemonSets, Jobs/CronJobs, and init containers, **do not list only Deployments**. Sidecars injected by service meshes or agents are also images that require tracking; being vendor-managed does not exempt them from CVE monitoring.

### 4.1. Inspecting Running Images on ACK

```bash
# List image references declared in PodSpec.
kubectl -n orders get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\n"}{end}'

# Inspect the imageID/digest actually used by the container runtime.
kubectl -n orders get pod <orders-api-pod> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'

# Include init containers if the workload defines any:
kubectl -n orders get pod <orders-api-pod> \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'
```

These commands use `kubectl` `jsonpath` syntax with sample Pod names; substitute real names/namespaces. The `imageID` field may include runtime-specific prefixes; cross-check the digest against the ACR repository and CPU architecture. When auditing cluster-wide, grant appropriately scoped read-only permissions rather than `cluster-admin`.

### 4.2. Why Pushing a Patched Tag Leaves Pods Vulnerable

If Pods are running an old digest, pushing a new image under the **same tag** does not cause running processes to reload layers. Kubernetes Deployments may also skip rolling out if the Pod template has not changed. Reliable workflow:

1. Release a **new version tag** and record the new digest.
2. Update manifests/Helm/GitOps to reference the approved digest.
3. Roll out via rolling update or canary policy.
4. Verify `imageID` across **all Ready Pods** and check whether other workloads still reference the old digest.
5. Close the ticket only when risk on **runtime assets** is reduced, not merely when ACR receives a new image.

## 5. Reading Scan Results Correctly

Common fields in a finding:

```json
{
  "imageDigest": "sha256:example-digest-placeholder",
  "findingId": "CVE-EXAMPLE-0001",
  "severity": "HIGH",
  "package": "library-example",
  "installedVersion": "1.2.0",
  "fixedVersion": "1.2.4",
  "source": "os-package-or-application-dependency",
  "status": "OPEN",
  "detectedAt": "2026-11-29T07:00:00Z"
}
```

**This is a hypothetical record**; `CVE-EXAMPLE-0001` is not a real CVE, and schemas vary across Trivy, ACR, and Security Center. Read each field carefully:

- **CVE/advisory ID:** look up description, impact, exploit vector, and vendor advisory.
- **Severity:** technical rating; insufficient alone for prioritization without knowing whether the application reaches the vulnerable code path.
- **Package/installedVersion/fixedVersion:** evidence of package presence; `fixedVersion` may be unavailable or already **backported** by the distro while the version string looks older.
- **Location/layer:** where the scanner found the package; a build tool present only in a **build stage** may not exist in the final image, though it still poses risk to the CI build environment.
- **Image digest and scan time:** binds results to the deployed artifact; stale scans miss newly disclosed CVEs.
- **Status:** OPEN/FIXED/ACCEPTED/FALSE_POSITIVE must carry **evidence** and audit trail; never close merely because a ticket was filed.

### 5.1. CVE Severity Is Not Organizational Risk

During triage, combine:

| Factor | Question |
| --- | --- |
| Exploitability | Is there a public exploit, active exploitation in the wild, or listing in **CISA KEV**? |
| Exploitation probability | **EPSS** estimates 30-day exploitation probability, without knowing your company's specific context. |
| Exposure | Does the image run a public API behind ALB, or an internal batch job without untrusted input? |
| Process privileges | Does the container run as root/privileged, mount a host socket, or hold broad secrets? |
| Attack path | Can external input reach the vulnerable component/code path? |
| Impact | Could it expose customer data, compromise RAM credentials, escape the container, or disrupt service? |
| Patch availability | Is there a fixed version, mitigation, or vendor advisory confirming a backport? |
| Service criticality | Production payment/order processing or an isolated test environment? |

**CISA Known Exploited Vulnerabilities (KEV)** signals vulnerabilities observed being exploited in the wild; FIRST's **EPSS** estimates the probability of wild exploitation within 30 days, **not** the impact on your specific company. Use them alongside CVSS, exposure, and asset criticality—never as a substitute for technical triage.

### 5.2. Prioritization Example

Suppose a scanner reports three findings:

| Hypothetical Finding | Context | Suggested Priority |
| --- | --- | --- |
| A: Critical, evidence of active exploitation, image runs in public backend with secret access | Clear attack path, severe data impact | **Urgent:** isolate/reduce exposure immediately; patch and check for compromise. |
| B: High in a transitive Java library, service only runs internal batch jobs; code path unconfirmed | No active exploitation observed, fixed version available | **High:** schedule dependency upgrade, test, and rescan; continue reviewing execution conditions. |
| C: Medium in base distro; vendor advisory confirms package backported the fix | Scanner may use naive semver comparison and report a false positive | **Verify:** check distro advisory, mark false positive/accepted with documentation and review date. |

These classifications are **illustrative**, not default conclusions for all CVEs. Never turn "code path not yet confirmed" into an indefinite excuse to ignore an easily exploitable vulnerability.

### 5.3. Reference Internal SLAs

An internal SLA matrix might start as follows and adapt to your threat model, industry, and regulatory obligations:

| Actual-Risk Priority | Triage Start | Remediation Target |
| --- | --- | --- |
| **P0**: actively exploited, risk of data/infrastructure takeover | Immediately upon detection | Mitigate immediately; ship patch fastest via incident response. |
| **P1**: high/critical with credible exploit path | Same day | Around 1–3 business days depending on safe change window. |
| **P2**: high/medium with patch, limited impact | Within vulnerability cycle | Around 7–30 days. |
| **P3**: low or no fix available | At periodic review | Next release cycle or periodic review with threat intel. |

**Do not treat the day counts above as an Alibaba Cloud SLA or legal standard.** Some vulnerabilities require faster emergency changes; complex patches may require mitigations and time-bound approved exceptions.

## 6. End-to-End Patching Workflow

```mermaid
flowchart TD
    A["ACR/Security Center/CI detects finding"] --> B["Link digest, owner, runtime assets"]
    B --> C["Triage: severity + KEV/EPSS + exposure + fixed version"]
    C --> D{"Safe remediation path?"}
    D -->|Yes| E["Fix source/BOM/Dockerfile/base image"]
    D -->|Not yet| X["Mitigation + time-bound exception + monitor"]
    E --> F["Rebuild artifact and new final image digest"]
    F --> G["Unit/integration tests + SBOM + rescan"]
    G --> H{"Passes policy?"}
    H -->|No| C
    H -->|Yes| I["Sign image, promote digest, deploy canary"]
    I --> J["ACK rollout + verify imageID/metrics"]
    J --> K{"SLO & security OK?"}
    K -->|No| L["Rollback/contain and investigate"]
    K -->|Yes| M["Close ticket, store audit, periodic rescan"]
    X --> M
```

### Step 1 — Detect and Accurately Identify Scope

1. Retrieve scan output with timestamp, engine/version, and digest; never act solely on screenshots missing metadata.
2. Locate where the image digest runs across ACK workloads, namespaces/regions, and associated service owners.
3. Check package vendor and upstream advisories. Verify whether the finding is in OS, JDK, Java dependency, custom binary, config, malware, or secret.
4. Confirm a **fixed version** or vendor mitigation, and check whether the image is affected at runtime (distinct from build-only tools).
5. Open a ticket binding **CVE + image digest + workload + owner + due date**; one CVE may affect many images, and one image may contain many CVEs.

### Step 2 — Mitigate Risk Before Patching if Needed

For actively exploited CVEs, reduce risk **immediately during triage**, such as restricting public ingress, tightening Security Groups/NetworkPolicies, disabling vulnerable features, blocking malicious input paths, reducing RAM/Pod privileges, or isolating suspect containers. Mitigation does **not** equal patched. If compromise is suspected, enter incident response: preserve evidence, rotate secrets, review access logs, and ensure a clean environment before rolling out.

Never patch libraries directly inside a running container via `kubectl exec`: changes vanish on Pod restart, are non-reproducible, drift from the tested digest, and miss other replicas.

### Step 3 — Fix at the Right Image Build Source

Common cases:

- **Outdated base image:** switch to a maintained image/vendor and newer patch release; pin the approved digest in the Dockerfile or build process.
- **JDK/JRE vulnerability:** upgrade to a newer Java LTS patch release and confirm the runtime actually packaged in the new image; do not merely update an unused `JAVA_VERSION` variable.
- **Java dependency:** update the version/BOM in `pom.xml`/`build.gradle`, inspect transitive dependencies, write compatibility tests, and avoid forcing versions that break ABI/API.
- **OS package:** update via a vendor-patched base image or package manager in the appropriate build stage; prefer distro patches over downloading unverified binaries from the Internet.
- **Dockerfile baseline:** switch to non-root, minimize build context, strip unnecessary runtime tools, tighten file permissions, and check TLS config.
- **Secret leaked in image:** remove it from both **source and image layers**, revoke/rotate the secret, and rebuild; `RUN rm secret` in a later layer **does not erase** secret contents committed to an earlier layer.
- **Malware or untrusted artifact:** do not merely delete the file and keep using the old image; investigate build/CI, package repo, or registry compromise, then rebuild from trusted sources.

### Step 4 — Rebuild from Controlled Sources

Sample **multi-stage** Java Dockerfile separating Maven build tools from the runtime image and running as a non-root user. Example assumes Maven outputs `target/orders-api.jar`:

```dockerfile
# Select and approve specific base images per internal policy.
# For production, pin a scanned/approved digest.
FROM maven:3.9-eclipse-temurin-21 AS builder
WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=builder --chown=10001:10001 \
    /src/target/orders-api.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Notes on the example:** tags `maven:3.9-eclipse-temurin-21` and `eclipse-temurin:21-jre` are illustrative; in real environments, pull trusted digests from an approved registry, verify signatures/provenance, and use supported versions. `-DskipTests` only illustrates skipping tests during the **image packaging** step because unit/integration tests must run separately and PASS beforehand; skipping tests must never become the CI norm. Maven must be configured to produce `orders-api.jar` and resolve dependencies from trusted repositories.

Additional hardening tips:

1. Use `.dockerignore` to exclude `.git`, `.env`, private keys, and stray outputs; configure selective `COPY`.
2. Never pass `ARG ACCESS_KEY_SECRET` or `ENV PASSWORD=...` for build credentials; for private Maven registries, use **BuildKit secret mounts** or CI secret injection without printing to logs.
3. Run the final image as **non-root** and keep Maven/compilers out of runtime.
4. When the base image receives OS patches, rebuild to pick them up; **do not trust mutable tags** without checking digest changes.
5. Never run `apt upgrade` automatically at container startup; updates belong in the build pipeline with tests and a new artifact.

### Step 5 — Test, Rescan, and Generate Evidence

Before release:

- **Unit/integration tests:** verify functionality, API contracts, RDS/PolarDB connectivity, ApsaraMQ, and error paths.
- **Smoke test:** verify the image boots on the ACK node architecture, passes readiness, accepts traffic, and shuts down cleanly.
- **Regression tests:** ensure Java/library updates do not break serialization, TLS handshakes, database migrations, or SLO latency.
- **Security scan:** scan the **final digest** in CI and ACR; enforce a policy blocking deployment if the scan is incomplete or failed.
- **SBOM:** store the dependency/package inventory (CycloneDX or SPDX) bound to the digest/build ID for before/after diffs.
- **Secret/malware/baseline scan:** do not scan CVEs alone; inspect image layers, config, and sensitive files.
- **Scan evidence:** export reports recording scanner/DB version, CVEs, fixed versions, timestamp, digest, and policy status.

Example **reference commands in an authorized build/lab environment**:

```bash
# Maven artifact has already been tested and verified.
docker build -t registry.example.invalid/team/orders-api:1.4.3 .

# Scan the final image with Trivy if installed in CI:
trivy image --scanners vuln,secret,misconfig \
  --severity HIGH,CRITICAL \
  registry.example.invalid/team/orders-api:1.4.3

# Example generating a CycloneDX SBOM of the image, if supported by CLI:
trivy image --format cyclonedx --output sbom.cdx.json \
  registry.example.invalid/team/orders-api:1.4.3

# Push to controlled ACR only after scan policy PASSES:
docker push registry.example.invalid/team/orders-api:1.4.3
```

`registry.example.invalid` is a **fictional placeholder hostname**. Trivy CLI flags and scanner plugins change across versions: check `trivy --help` for your pinned version and ensure the scan returns a **non-zero exit code** on policy breach (many CLIs print findings while exiting 0 by default). Do not assume CI scans cover everything ACR/Security Center checks; after pushing, wait for the ACR task to complete and reconcile by digest.

### Step 6 — Sign, Promote, and Enforce Deployment Controls

In eligible ACR Enterprise environments, you can use **image signing** integrated with **Key Management Service (KMS)** and ACK signature verification. ACR documentation specifies **Advanced Edition** for image signing, and signing rules apply **to images pushed after rule creation**, not retroactively to earlier images.

Recommended workflow:

1. Build reproducibly/traceably and scan the image digest.
2. Sign only artifacts **that passed gates**, or design policies binding signatures to explicit approval results.
3. Promote the **exact digest** from staging to production using private ACR repositories and least-privilege RAM roles.
4. Admission policies verify digest/signature/scan state per agreed rules; test deny policies on a non-production cluster first.
5. Never reuse old signatures for new image content; every patch produces a new digest requiring fresh scanning and signing.

Signing alone does not stop a vulnerable dependency from being signed if pipeline policies are weak. Conversely, scanning alone does not stop an image from being swapped between build and deploy if the pipeline uses mutable tags. **Both layers of assurance are required.**

### Step 7 — Rolling Update on ACK

Sample manifest referencing an **approved digest**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.invalid/team/orders-api@sha256:<approved-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
```

This is a **template**, not a copy-paste production manifest: substitute registry/digest and configure ServiceAccount, Security Groups, NetworkPolicy, resource requests/limits, writable paths, startup/liveness probes, PodDisruptionBudget, and rollout strategy. `imagePullPolicy: IfNotPresent` remains content-safe when **pinning by digest**, provided ACR private pull credentials are configured properly.

Post-deploy verification:

```bash
kubectl -n orders rollout status deployment/orders-api --timeout=5m
kubectl -n orders get pods -l app=orders-api -o wide

# Verify new Pods' imageID against the approved digest in ACR:
kubectl -n orders get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'

# If rollout fails, inspect events and logs:
kubectl -n orders describe deployment orders-api
kubectl -n orders get events --sort-by=.lastTimestamp
```

Monitor **p95/p99, 5xx, startup failures, CrashLoopBackOff/OOMKilled, RDS connection pools, MQ backlogs**, and image scan status. When rolling back due to functional regression, avoid blindly reverting to an actively exploited version; ship a clean hotfix from a clean branch or apply security-approved temporary isolation.

### Step 8 — Close Findings Based on Runtime, Not New Files

Mark a ticket `FIXED` only when:

- The new digest has a fresh passing scan, SBOM, and valid signature.
- Related Pods/Jobs/DaemonSets/sidecars are updated, and the old digest is no longer running anywhere in ticket scope.
- Functionality and SLOs show no degradation, and monitoring/alerts are nominal.
- Security Center scan/runtime results have refreshed and accurately reflect the assets.
- Links to commit, image digest, scan result, deployment change, approver, and verification timestamp are recorded.

Old images may remain in ACR for audit/rollback, but should be quarantined, pull-restricted, blocked from deployment, and cleaned up under controlled retention policies; never prematurely delete the sole artifact needed for an active incident investigation.

## 7. CI/CD Pipeline Image Quality Gates

### 7.1. Recommended Pipeline

```mermaid
flowchart LR
    PR["PR / commit"] --> UT["Unit tests + SCA + secrets scan"]
    UT --> BL["Build artifact + final image"]
    BL --> IS["Image scan + SBOM + policy"]
    IS -->|PASS| PU["Push ACR staging"]
    IS -->|FAIL| RF["Fail pipeline + ticket"]
    PU --> RS["Registry scan wait for completion"]
    RS -->|PASS| SG["Sign + promote approved digest"]
    RS -->|FAIL/UNKNOWN| RF
    SG --> AD["ACK admission verify"]
    AD --> CA["Canary/rolling update"]
    CA --> VD["Verify runtime digest + SLO"]
```

An image build pipeline must guard against **race conditions**:

- ACR scanning after push is asynchronous; **push success does not mean scan PASS**.
- Wait for the scan to return `Completed` bound to the **exact digest**, not just a matching display tag.
- If the scan fails, times out, has a stale DB, or cannot verify policy, **fail closed** for production, with bounded retries to fetch results.
- Never promote an image to production with open unassessed CVEs lacking valid exceptions.
- Separate **CI builder** and **production deployer** permissions: build jobs should not hold broad production cluster privileges.

### 7.2. Quality Gate Pseudocode

```text
on release_candidate:
  verify tests passed
  build OCI image
  determine immutable image digest
  create and archive SBOM for same digest
  trigger vulnerability + secret + malware + baseline scans
  wait scan completion with deadline
  if scanner failed or result missing:
      block release
  if active-exploited critical finding and no approved mitigation:
      block release
  if policy threshold exceeded and no time-bound exception:
      block release
  sign accepted digest
  promote exactly that digest
  deploy canary; inspect metrics and running imageIDs
  if health/SLO regression:
      stop rollout and apply safe rollback/containment procedure
  else:
      complete rollout and archive evidence
```

This pseudocode is a **design pattern**, not a claim that a single ACR CLI performs every step. Use APIs, delivery chains, or CI plugins supported in your edition/region, checking actual responses and permissions. Scan and build jobs must enforce timeouts and capacity limits so pipelines do not hang indefinitely.

### 7.3. Illustrative Production Policy

| Condition | Handling |
| --- | --- |
| Scan unrun, failed, or stale per policy | **BLOCK** or require rescan; never assume safe. |
| Known exploited / critical affecting production without mitigation | **BLOCK** and trigger emergency remediation. |
| High with fixed version and reachable asset | **BLOCK** or require formal exception approval. |
| Medium/low without fix, hard to exploit | Allow conditionally if triaged and tracked until due date. |
| Secret/token in layer or confirmed malware | **QUARANTINE**, handle incident, rebuild from clean source. |
| Image lacks approved signature/provenance | **BLOCK** when admission signature policy is active. |
| False positive identified | Document vendor advisory, scan evidence, approver, and review date. |

Blocking thresholds depend on organizational risk appetite; tightening policies too abruptly can block critical workloads from rolling out. Test in non-production first, run in warn/audit mode (if supported), review legitimate exceptions, then enforce. Never permanently exempt an entire production namespace just to bypass a few CVEs.

## 8. Image and Workload Hardening Baselines

### 8.1. Minimal, Least-Privilege Image Builds

- Use **multi-stage builds** so compilers, build tools, and caches never enter the final image.
- Choose maintained base images, monitoring security advisories and update cadences; outdated images may no longer receive patches.
- Run processes as a **non-root UID**; drop unnecessary capabilities and disable privilege escalation.
- Use a read-only root filesystem when supported; mount bounded writable volumes for temporary files.
- Copy only required runtime artifacts; never copy source secrets/credentials or run package managers at container startup.
- Maintain `.dockerignore`; secure build caches and private Maven credentials.
- Target Linux/amd64 and Linux/arm64 matching ACK nodes; scan each manifest/platform in multi-arch images if scanners default to one architecture.

### 8.2. Runtime Policies on ACK

Beyond image scanning, design:

- **Pod Security Standards**: `restricted` where feasible; `seccompProfile: RuntimeDefault`, `runAsNonRoot`, `allowPrivilegeEscalation: false`, avoiding `hostPath`/`privileged`.
- **ServiceAccount/RAM**: least privilege; never embed Alibaba Cloud AccessKeys in images.
- **NetworkPolicy/VPC**: restrict egress to required RDS/OSS/ApsaraMQ endpoints; use private endpoints and Security Groups.
- **Image pull**: private ACR repositories, credential-free or edition-appropriate auth integration; restrict push/retag permissions.
- **Node/ECS patching**: patch ACK node OS/kernel/container runtime via a separate process; patching an image **does not** patch the node kernel.
- **Runtime monitoring**: Security Center, logs/traces, anomaly detection, Pod restarts, image drift, and unauthorized access alerts.

When enforcing `readOnlyRootFilesystem: true`, remember Java/Spring Boot often writes to `/tmp`, logs, or agent files; configure writable mounts/caches before enforcement to prevent outages.

### 8.3. Signing and Admission Prevent Artifact Substitution

ACR Advanced Edition supports KMS-integrated image signing with witness/signing rules; ACK provides `kritis-validation-hook` to verify signatures. Enable enforcement only after signing all business images and accounting for platform-injected sidecars/agents; otherwise critical Pods can be blocked from creation.

A valid signature only answers **"was this artifact signed by a trusted entity and left unmodified?"** To answer **"is this artifact safe to run?"**, evaluate scan policy, provenance, SBOM, build attestations, and runtime security.

## 9. Handling Special Cases

### 9.1. No Fixed Version Available

When the vendor has not yet released a patch:

1. Verify the advisory, CVE source, and whether the package is truly affected.
2. Select temporary mitigations: disable the feature, reduce exposure, apply WAF/network controls, restrict process privileges, block malicious inputs.
3. Create a **time-bound exception**: owner, rationale, risk evidence, scope, review date, and update plan.
4. Track advisories and threat intel to patch as soon as a fixed version lands.

Never treat a WAF rule as a substitute for a real patch when the flaw can be reached through other paths or when compromise is suspected.

### 9.2. Scanner Flags a CVE That the Distro Backported

Some distributions preserve an older package version string while backporting security fixes. Check **vendor advisories**, package release/revision numbers, and distro proofs rather than comparing semantic version strings blindly. If confirmed as a false positive, document it with advisory links and a review deadline. Never ignore all findings for that package across all images with a broad wildcard.

### 9.3. CVE Exists Only in the Build Stage

With multi-stage Dockerfiles, the final image omits Maven tools and builder packages. However, a CVE in the builder can compromise **build integrity** or generated artifacts. Separate two scan scopes:

- **Runtime-image scan:** protects images deployed to ACK.
- **Build-environment scan:** protects CI workers, builder images, Maven plugins, artifact repositories, and the supply chain.

Never simply delete build-stage findings from the backlog; assign appropriate owners and risk levels.

### 9.4. Secret Committed into an Image

If an Alibaba Cloud AccessKey, DB token, KMS key material, or private key is found:

1. Restrict pulling/deploying the image and determine who accessed it.
2. Revoke/rotate the secret and audit usage/access logs per incident response.
3. Remove the secret from source, image layers, and build context; if already pushed, quarantine/delete old images under forensic-aware policy.
4. Rebuild cleanly using BuildKit secret mounts or **runtime** credential injection, rescan for secrets, and verify Pods run the clean digest.
5. Assess blast radius of leaked secrets; deleting the file or rotating after an incident without investigation is insufficient.

### 9.5. Image Fix Feature in ACR / Security Center

ACR with the Security Center scan engine can generate patched images for **certain system vulnerabilities**; the UI may allow overwriting or creating a suffixed tag. Do not rely on this feature to conclude that **Java dependencies, Dockerfile misconfigurations, secrets, or malware** are patched. In production, persist fixes in **Dockerfile/source/BOM and the pipeline** so subsequent builds do not reintroduce the CVE.

If using automated fixing, record the new digest, verify binary/application behavior, test, and rescan before deploying. Never overwrite a production tag actively used by workloads without change control.

## 10. Case Study: Image Patched Yet Production Still Vulnerable

Suppose ACR reports a `HIGH` flaw in a base OS package of `orders-api:1.8.0`:

1. The dev team upgrades the JRE base image, builds `orders-api:1.8.1`, and ACR scan returns PASS.
2. The security dashboard still reports 3 containers running the vulnerable digest.
3. Checking `kubectl get deployment` shows the manifest still specifies `orders-api:1.8.0`. One Pod restarted due to OOM and pulled the old digest again.
4. The team updates the Deployment to the **digest** of `1.8.1`, canaries one Pod, compares p95/p99 and error rates, and rolls out fully.
5. Checking `containerStatuses[*].imageID` across all 3 Ready Pods confirms the new digest; Security Center runtime inventory updates.
6. The ticket closes with scan results, fix commit, SBOM, digest, and rollout evidence.

**Takeaway:** "clean image in the registry" does not equal "production patched." The true goal is ensuring all relevant running workloads use the evaluated artifact.

## 11. Monitoring Patch Quality and Reporting

Build a security dashboard centered on **risk and coverage**, not raw CVE totals:

| KPI | Meaning |
| --- | --- |
| Percentage of image digests with valid in-policy scans | Tracks coverage and avoids blind spots. |
| Running digests with P0/P1 findings | Prioritizes actual production risk. |
| **Patch MTTR** by priority | Time from detection to verified runtime update. |
| On-time finding remediation rate | Evaluates compliance with internal SLAs. |
| Expiring exceptions count | Prevents indefinite CVE exemptions. |
| Unsigned artifacts or policy bypasses | Tracks supply chain integrity. |
| Daily scan failures / missing results | Detects fail-open pipelines or broken integrations. |
| Rollout failure rate after security patches | Measures change safety and test/canary gaps. |

Never use unnormalized "CVE count" to compare services: larger images with more packages generate more findings, while a smaller public-facing service with an actively exploited flaw can pose far greater risk.

Audit records for each security release should include: before/after image digests, CVE/advisory, owner, threat assessment, patch version, scan engine/DB timestamp, test results, signature, change approval, deployment timestamp, runtime inventory, and post-deploy checks. Avoid placing credentials, tokens, customer content, or sensitive details into public tickets.

### 11.1. Recommended Operating Cadence

- **Every PR/release:** SCA, secret scan, image scan, quality gate, SBOM/provenance before deploy.
- **Every new digest:** scan in ACR; release only after scan completed/PASS.
- **Periodic:** rescan running images because new CVEs emerge even when digests stay unchanged; tune frequency by risk/quota/edition and verify scanner behavior.
- **Emergency exploit notices:** trace impact via inventory/SBOM and open an incident/patch workstream instead of waiting for scheduled releases.
- **Regularly:** review exceptions, end-of-support base images/JDKs, registry permissions, and scan costs.

## 12. Hands-On Exercises

The exercises below use only **test repositories, ACR instances, and ACK namespaces** you are authorized to manage. Never use real malware or real credentials to test scanners; use **simulated scan findings** or approved safe demo images. Verify ACR/Security Center billing before running large scan batches.

### Exercise A — Inventory and Scan a Java Image

1. Build a Java 21 Spring Boot image with a multi-stage Dockerfile, tag it `orders-api:lab-1`, and push to a test ACR repository.
2. In ACR Enterprise Edition, run Image Scanning with the Trivy engine if supported. Record digest, scan timestamp, severity, and package/fixed versions.
3. If Security Center image scan is enabled, inspect the same digest across system/application/baseline/secrets; note differences from Trivy.
4. Build an inventory table containing owner, repository, digest, scan status, and target workload; explain why tags alone are insufficient.
5. Verify scanning prerequisites for ACR Personal/Enterprise and Security Center in your account; **do not** equate seeing a repository with successful scanning.

### Exercise B — Patch a Dependency or Base Image

1. Select a finding **with a fixed version that needs no real exploitation**, or use a simulated advisory in the exercise.
2. Identify whether it resides in OS/base image, JRE, or `pom.xml`; check the vendor and fixed version.
3. Update the Dockerfile or Maven dependency, run unit/integration tests, build a new final image, and diff before/after SBOMs.
4. Rescan the new image: explain which component and DB update timestamp caused findings to drop, stay flat, or rise.
5. Describe a scenario where a scanner flags a false positive on a distro-backported fix, how to prove it via advisory, and how to document the exception.

### Exercise C — Ensure ACK Runs the Patched Digest

1. Deploy `orders-api:lab-1` into an ACK test namespace; record the Pod's `imageID`.
2. Push the patched `orders-api:lab-2`, **without updating the Deployment**; verify Pods keep running the old digest.
3. Update the manifest to `@sha256:<approved-digest>`, roll out via rolling update/canary, and verify `imageID` on new Pods.
4. Run smoke tests, check error rate/latency, and confirm no secrets exist in the image. Archive evidence to close the ticket.
5. Drill a safe rollback: if a patched version introduces functional bugs, ship a clean hotfix rather than blindly reverting to an actively exploited digest without mitigation.

### Exercise D — Policy Design and Exception Handling

1. Draft a policy blocking known-exploited/critical findings affecting production; define when high/medium are permitted and exception rules.
2. Design a CI gate waiting for ACR scan completion with timeouts and digest matching; explain how to fail closed on missing results.
3. Design an exemption containing owner, rationale, CVE/digest scope, expiration date, reviewer, mitigation, and re-open trigger.
4. If your edition supports it, sign an image in ACR and test admission verification on ACK test; verify signed-but-vulnerable images still fail the security gate.
5. Estimate scan costs from new digests created and actual rescan cadence; never use a made-up flat rate for budgeting.

### Acceptance Checklist

- [ ] Distinguish image, tag, digest, layer, build stage, and runtime workload.
- [ ] Use ACR Image Scanning / Security Center appropriately for your edition and confirm scan task **Completed**.
- [ ] Maintain an inventory linking digests to owners, environments, Pods/Deployments, and scan timestamps.
- [ ] Triage CVEs by severity, KEV/EPSS, exposure, impact, and fixed version; never dismiss false positives without evidence.
- [ ] Apply patches in source/BOM/Dockerfile, rebuild, and test; never rely on `kubectl exec` container edits.
- [ ] New images carry matching digests, SBOMs, scan results, and signatures/policies without leaked secrets.
- [ ] Pipelines/admission never fail open when scanner results are missing or signatures are invalid.
- [ ] Runtime Pods run the approved digest and meet SLOs post-rollout.
- [ ] Owners, tickets, SLAs/expiring exceptions, audits, and periodic rescanning for new CVEs are established.

## 13. Self-Check Questions

1. An `orders-api:latest` image just passed scanning. Why can you not conclude all Pods running `latest` are safe?
2. How do remediation workflows typically differ between OS vulnerabilities and application dependency vulnerabilities?
3. How do ACR's Trivy Scan Engine and Security Center Scan Engine differ in scope and Fix support?
4. Security Center displays an ACR Personal Edition repository. Does that prove Security Center image scanning will scan images in it?
5. When a scanner detects a Critical CVE with no fixed version, what mitigations should be considered and what evidence recorded?
6. Why must a CVE with low EPSS still be triaged if it affects a critical public component?
7. A Dockerfile runs `COPY secret.txt /app/secret.txt` followed by `RUN rm /app/secret.txt`. Why can the secret still be extracted from image history/layers?
8. Does pushing a patched image to ACR automatically update the digest running in ACK containers?
9. Why does image signing not prove zero CVEs, and why does CVE scanning not prove the image was not tampered with?
10. After updating a Java dependency, what regressions should be tested before production rollout?
11. When CI cannot retrieve scan results after a push, which is safer for production: allowing deploy or failing closed with an exception workflow?
12. A scanner flags an old package as vulnerable, but the vendor states the patch was backported. How do you verify and document this?
13. Why might a security patch require updating both container images **and** ACK node OS/kernels?
14. During rollback, what differentiates rolling back a routine functional regression from rolling back to a digest with an actively exploited vulnerability?

## 14. References

The following resources should be cross-checked against your **edition, region, ACR/Security Center/ACK version, and deployment date**:

1. [Alibaba Cloud ACR — Container image security scanning](https://www.alibabacloud.com/help/en/acr/user-guide/scan-container-images) — tag scanning, scan engines, policies, and results.
2. [Alibaba Cloud Security Center — Container image scan overview](https://www.alibabacloud.com/help/en/security-center/user-guide/overview-8) — system/app/baseline/malware/secrets scope and limits.
3. [Alibaba Cloud Security Center — Add image repositories](https://www.alibabacloud.com/help/en/security-center/add-image-repositories-to-security-center) — ACR Personal/Enterprise and scan prerequisites.
4. [Alibaba Cloud Security Center — View and handle image risks](https://www.alibabacloud.com/help/en/security-center/user-guide/view-image-scan-results) — verifying findings, fix guidance, and rescanning.
5. [Alibaba Cloud Security Center — Enable container image scan](https://www.alibabacloud.com/help/en/security-center/user-guide/enable-container-image-scan) — editions, scan quotas, and billing.
6. [Alibaba Cloud ACK — Software supply chain security](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/supply-chain-security) — build/registry/deploy/runtime controls, image scanning, and signing.
7. [Alibaba Cloud ACR — Use container image signing](https://www.alibabacloud.com/help/en/acr/user-guide/use-container-image-to-sign) — KMS, Advanced Edition, signing rules, and ACK verification.
8. [Alibaba Cloud Security Center — Fix vulnerabilities](https://www.alibabacloud.com/help/en/security-center/use-cases/fix-vulnerabilities) — severity/urgency scoring and remediation guidance.
9. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet) — build secrets, minimal images, non-root, and runtime protection.
10. [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — actively exploited CVEs for risk-based prioritization.
11. [FIRST — Exploit Prediction Scoring System (EPSS)](https://www.first.org/epss/) — 30-day exploitation probability estimation.
12. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, pull policies, and digests.
13. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — restricted baseline, non-root, capabilities, and seccomp.
14. [CycloneDX — SBOM Standard](https://cyclonedx.org/specification/overview/) — software component inventory standard.
15. [SPDX — Software Package Data Exchange](https://spdx.dev/) — component/licensing/supply chain standard.

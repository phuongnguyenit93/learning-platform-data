# Assessing Vulnerabilities in Real-World Deployment Context

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Security Validation  
> **Lesson:** Assessing Vulnerabilities in Real-World Deployment Context  
> **Scope:** Applications, images and dependencies, OCI/SBOM, Linux nodes, Docker/Kubernetes, identities, network paths, data, exploitability, validating mitigations, remediation, and post-deployment verification.
>
> **Key Thesis:** A CVE present in a package does not by itself prove that a production workload is exploitable. Conversely, a non-high CVSS score does not mean low risk when the real attack path is already open, identity is overly broad, or the vulnerability is actively exploited. Accurate assessment must connect **finding → running artifact → exploitation preconditions → exposure surface → assets and blast radius → decision → post-fix verification evidence**.

## 1. Learning Objectives, Starting Scenarios, and Safety Principles

### 1.1. Context of This Lesson

In the **Security Validation** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, learners connect knowledge of image design, SBOMs, vulnerability scanning, registries and image signing, Linux capabilities/seccomp, Pod Security, Kubernetes RBAC/NetworkPolicy, runtime monitoring, and incident response to **assess risk levels in a real deployed environment**. This is not merely a guide to running a scanner; the goal is to build a decision record that Security, Platform, Developers, and service owners can jointly verify.

A scanner returns a list of CVEs for an artifact. The assessor must determine whether that artifact is actually used, resides in a **build stage** or runtime, whether the package/binary is invoked, whether the version/distro/architecture matches, how an attacker reaches the vulnerable code path, what permissions the Pod holds, and to what extent assets are impacted.

### 1.2. After This Lesson, You Can

1. Distinguish **vulnerability**, **exposure**, **exploitability**, **impact**, **risk**, **compromise evidence**, and **scanner finding**.
2. Accurately identify the running OCI image digest, platform-specific image, SBOM/package, workload controller/Pod, node, and release.
3. Read CVSS v3.1/v4.0 along with score limitations; combine EPSS, CISA KEV, advisories, VEX, and dated threat intelligence.
4. Investigate reachability of a vulnerable component across **network reachability, authorization, configuration, runtime paths, inputs, and process identity**.
5. Evaluate the impact of Pod securityContext, capabilities, hostPath, rootless, seccomp, AppArmor/SELinux, NetworkPolicy, ServiceAccounts, and cloud IAM.
6. Understand why containers sharing the host kernel, multi-arch image index/child manifests, node versions, and guest VMs alter the threat boundary.
7. Build a **risk register** and triage priority with consistent criteria, clear evidence, and explicit uncertainty.
8. Distinguish an actual fix, a distribution backport version, temporary mitigation, time-bounded risk acceptance, and a false positive.
9. Verify remediation along the chain **source → build → scan → sign/attest → registry → deploy digest → runtime state**.
10. Practice eight safe labs: inventory, prioritization, exploit path, Kubernetes boundary, network, VEX, remediation, and end-to-end tabletop.
11. Prove that negative tests still block the attack path and positive tests still preserve business functionality.
12. Write reproducible reports without exposing Secrets, PII, or disseminating exploits.

### 1.3. Three Scenarios Following Throughout This Lesson

| Scenario | Finding | Assumed Deployment | Question to Answer |
|---|---|---|---|
| **A — Web API** | Parser library with high-severity CVE | Internet-facing Deployment, receives direct input, runs non-root | Does attacker-controlled payload reach the vulnerable parser? |
| **B — Report worker** | Package with critical-severity CVE | Image contains package, but Job runs offline, receives no external input | Is the package in runtime or only build stage? Is there an execution path? |
| **C — Cluster agent** | Kernel/privileged-access weakness | DaemonSet has node privileges and host mounts for monitoring | How are host/node/other Pods affected, and at which layer must it be patched? |

A CVE ID or CVSS score alone is not enough to choose remediation priority among A, B, and C. You need the complete deployment picture.

### 1.4. Safe Practice Boundaries

By default, the labs use **synthetic artifacts, non-deployable manifests, simulated vulnerability intelligence tables, and read-only metadata commands in an approved sandbox**. Do not:

- Download or run exploits, offensive proof-of-concepts, RCE payloads, malware, or crypto miners.
- Attempt privilege escalation/kernel escape on production nodes/Pods.
- Attempt port scanning, SSRF to metadata services, or access to other namespaces/tenants.
- Apply privileged Pods, hostPath, `hostNetwork`, or `kubectl debug node` to "verify the vulnerability."
- Dump Secrets, tokens, private keys, environment variables, or customer data.
- Modify production image tags, delete Pods, alter admission/security policies, or disable scanners.
- Use `--dry-run=client` as proof that the API server's admission policy is enforced.

Addresses at `example.invalid` and TEST-NET ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`) in examples are for documentation only. `<PLACEHOLDER>` markers must be replaced with organization-approved values before deploying in a real lab.

## 2. Concept: A Finding Does Not Equal Real-World Risk

### 2.1. Six Layers to Separate

| Concept | Meaning | Example |
|---|---|---|
| **Weakness / CWE** | A design/implementation flaw class that can create vulnerabilities | Missing input validation, unsafe deserialization |
| **Vulnerability / CVE** | A specific described/identified flaw | A CVE associated with a package/version/config |
| **Finding** | Output of a tool/method at an observation point | Scanner reports package version has a CVE |
| **Exposure** | An attacker has an access path to the relevant conditions | Public API accepts data routed to a parser |
| **Exploitability in context** | Whether practical conditions for exploitation are satisfied | Code path enabled, auth bypassable, vulnerable feature active |
| **Impact / risk** | Consequence and likelihood for organizational assets | Reading customer data, taking over a node, halting a service |

**Evidence of active exploitation** is a different tier of information: logs/timelines/processes/audits showing suspicious activity or confirmed compromise. It does not automatically exist simply because a scanner found a CVE.

### 2.2. Example: Same CVE, Different Risk Levels

The same package `parser-lib` could be installed:

- In a public API with a code path processing uploaded files controlled by outsiders; impact is severe if RCE occurs.
- In an internal worker that only consumes signed messages from a private queue; the attack path is harder, though not zero.
- In a build-stage image absent from the final runtime image; a scanner checking the source repository or builder may report a finding that does not directly affect the runtime Pod.
- In a final image where it is installed but unused; reachability evidence is required rather than unconditionally declaring it "unaffected."

A package unused at runtime can still pose risk in **build-time CI**, for example if a build script or package manager executes code with push/sign privileges; do not dismiss a finding across all environments solely because it is absent from the final image.

### 2.3. Conceptual Formula, Not Exact Probability

```text
Risk in deployment context ≈
  Threat activity and attacker access
  × Preconditions and exploitability
  × Asset impact and blast radius
  × Control effectiveness and uncertainty
```

This is a **mental framework**, not a quantitative formula where you can multiply CVSS × EPSS × Pod count directly. For engineering prioritization, use explicit gates and evidence; if an organization builds a custom risk score, it must publish its calibration, weights, version, validation, and limitations.

### 2.4. Overview Diagram

```mermaid
flowchart TD
    F["Scanner reports finding"] --> I["Verify component, version, OS, architecture, digest"]
    I --> R{"Artifact actually deployed/used?"}
    R -->|"Unknown"| G["Inventory and telemetry gap; assign owner"]
    R -->|"No in runtime"| B["Evaluate build-time and other environments separately"]
    R -->|"Yes"| E["Threat activity + reachability + preconditions"]
    E --> A["Authorization, network, feature flags, execution paths"]
    A --> P["Pod/node/IAM permissions and blast radius"]
    P --> C["Controls, KEV/EPSS/CVSS, data impact and uncertainty"]
    C --> D["Patch, mitigate, accept with expiry, or investigate"]
    D --> V["Rebuild, redeploy, read back actual digest and retest"]
```

## 3. Start from the Running System, Not Just the Scanner List

### 3.1. Minimum Asset Map

An assessment should know:

- **Service:** name, owner, environment, SLO, business criticality, and data classification.
- **Artifact:** OCI repository, exact image index/manifest digest, platform, source commit, signed build provenance.
- **Runtime:** Deployment/StatefulSet/DaemonSet/Job/CronJob/Pod, namespace, Pod UID, container ID, and node.
- **Software:** OS/distro and package manager, libraries, language dependencies, binaries, kernel/driver.
- **Security context:** UID/GID, capabilities, seccomp, AppArmor/SELinux, `privileged`, host namespaces/mounts.
- **Identity:** ServiceAccount/RBAC/cloud role, Secrets/KMS, credential scopes.
- **Networking:** ingress/service/port, NetworkPolicy, mesh/egress, cloud firewall, API auth.
- **Data:** volumes, databases, object storage, queues, external APIs.
- **Controls:** WAF/validation, feature flags, rate limits, logging, admission, and runtime EDR.
- **Dates:** scan DB version/time, image build/deploy time, CVE disclosure/update, exception expiry.

### 3.2. Asset Graph

```mermaid
flowchart LR
    SRC["Source commit + CI builder"] --> IMG["OCI image digest"]
    IMG --> SBOM["SBOM + scan + attestations"]
    IMG --> DEP["Kubernetes Deployment"]
    DEP --> POD["Pod UID/container ID"]
    POD --> NODE["Linux node / CRI / host kernel"]
    POD --> SA["ServiceAccount + cloud principal"]
    POD --> NET["Ingress / east-west / egress paths"]
    POD --> DATA["Secrets, PVC, database, object storage"]
    NET --> ATT["Potential attacker entry"]
    ATT --> IMPACT["Exploit preconditions + blast radius"]
    SA --> IMPACT
    DATA --> IMPACT
    NODE --> IMPACT
```

**Important:** never assume every image in a registry is running, every container in a Deployment is Ready, or every Pod uses the same image solely because of a tag. Exact digests and runtime evidence are required.

### 3.3. Snapshot Point-in-Time

"Which version is running?" depends on when you ask. A ReplicaSet may be rolling out; old and new Pods coexist, nodes have different architectures, and init/ephemeral containers have their own images. Capture the UTC timestamp of the snapshot along with workload readiness/rollout state. A merged remediation PR is not production remediation.

## 4. Identifying Vulnerability Sources and Data Quality

### 4.1. Source Types

- **Vendor advisory:** affected/fixed version ranges, configuration conditions, backports.
- **NVD/CVE records:** ID, descriptions, references, CVSS vector by source.
- **OS/distro security trackers:** package release epoch/revision, backport patches, platform scope.
- **Language ecosystem advisories:** npm, PyPI, Maven, Go, Rust, NuGet, GitHub/OSV records.
- **SBOM/scan results:** mapping component/package/version to a vulnerability DB.
- **CISA Known Exploited Vulnerabilities (KEV):** catalog of vulnerabilities known to be actively exploited, with date metadata.
- **FIRST EPSS:** estimated probability of exploitation over the forecast window and percentile, requiring a score date.
- **VEX:** statements regarding the affected status of a **specific artifact**, requiring trust/justification.
- **SOC/internal telemetry:** incidents, observed attempts, target attractiveness, exploit availability.
- **Cloud/runtime vendor advisories:** node kernel, CRI, VMM, managed control plane, and hardware.

### 4.2. Checking Multiple Scoring Sources for the Same ID

A single CVE can have multiple CVSS scores/vectors from vendors or NVD, be updated over time, and have changing affected-version descriptions. Record the **source, retrieval date, vector/score version, affected range, and confidence**, not just a single "Critical" cell.

### 4.3. False Positives from Version Matching

A scanner may compare an upstream version against a distro package that already backported the fix while keeping the old upstream version number. For example, an `openssl` package whose distro revision includes the upstream patch, or packages in Alpine/Debian/RHEL with differing advisory statuses. When assessing:

1. Read the distro ID/version and package manager metadata.
2. Compare the **full package version including epoch/release/revision**, not just `libssl 3.x`.
3. Look up the vendor advisory fixed revision for the exact distro release/arch.
4. Check the installed package and actual binary.
5. Record the scanner DB version and known detection limitations.
6. Mark fixed/not_affected only with valid evidence.

### 4.4. A CVE May Not Belong to the Running Product Layer

A host OS kernel CVE is **not** resolved merely by rebuilding the application container; conversely, a userland library CVE inside a container is not automatically fixed by upgrading the host kernel. Assign the remediation owner at the right layer.

## 5. SBOM, Digest, and Confirming the Package Actually Exists

### 5.1. What Does an SBOM Do?

A Software Bill of Materials lists components/packages and relationships in an artifact, depending on format (SPDX, CycloneDX) and tooling. It does not by itself prove that every component is exploitable, that the artifact was deployed, that the package source is trustworthy, or that all vulnerabilities have been detected.

### 5.2. Match by Actual Identity

Record:

```text
Artifact:
  registry.example.invalid/apps/payments@sha256:<APPROVED_DIGEST>
  OCI index digest vs child manifest digest:
  platform: linux/amd64 or linux/arm64
  source commit: <COMMIT_SHA>
  release approval: <RELEASE_ID>

Component:
  package URL (purl) / distro package ID:
  name/version/epoch/release:
  OS/distro and architecture:
  direct/transitive and build/runtime scope:
  evidence: SBOM file or installed package inventory

Vulnerability:
  ID and advisory source:
  affected range:
  fixed revision:
  scanned_at / DB version:
  matching confidence:
```

### 5.3. Build-Time, Final-Image, and Runtime Differ

| Scenario | Conclusion to Draw |
|---|---|
| Dependency only in intermediate build stage | Does not directly affect final runtime; assess CI/build context separately |
| Dependency installed in final image but unused | Present; requires reachability/attack surface analysis |
| Dependency loaded when process handles input | Present + reachable condition requiring verification |
| Final image has scan result, but runtime uses another digest | Mismatch; production remediation not proven |
| Scanner lacks distro metadata | Accuracy gap; do not auto-label FALSE POSITIVE |
| App downloads executables at runtime | Build-time SBOM may miss them; needs runtime inventory/update policy |
| Multi-stage container image copies dynamic binary | Scanner needs to detect dependencies/libraries inside the binary |
| Init/sidecar has its own image | Scan/assess each image; main image PASS does not cover everything |

### 5.4. Do Not Trust Mutable Tags

`repo:release` can change. If a tag is scanned at 09:00 and deployed at 10:00, the resolved manifest may differ. Use the exact approved digest, verify the destination digest after promotion, and cross-check runtime `imageID`/platform.

### 5.5. SBOM Blind Spots

- Statically linked/vendored libraries not fully identified.
- Binaries downloaded from the Internet at startup.
- Dynamic plugins, `pip install`, or `npm install` at runtime.
- Firmware/GPU drivers, host kernel, CRI/CNI, and cloud-managed components.
- Transitive/optional dependencies and unpacked assets.
- An SBOM may lack source/subject provenance or be stale.

A "no CVEs found" conclusion is only meaningful when **coverage and scope** are explicitly documented.

## 6. CVSS: Describes Technical Severity, Does Not Replace Deployment Risk

### 6.1. CVSS v3.1 — Metric Groups

CVSS v3.1 Base uses factors such as Attack Vector, Attack Complexity, Privileges Required, User Interaction, Scope, and Confidentiality, Integrity, and Availability impacts. Temporal/Environmental metrics can add contextual and maturity/remediation/report-confidence information. The score represents **severity of the vulnerability per its vector**, not the exact probability that a specific workload will be compromised.

### 6.2. CVSS v4.0 — Updated Modeling

CVSS v4.0 distinguishes Base, Threat, and Environmental, with metrics such as Attack Requirements and impacts on vulnerable/subsequent systems, plus supplemental metrics depending on the case. Do not directly compare v3.1 and v4.0 scores as if they share the same scale/algorithm while ignoring vector/version. When recording scores, store the full `CVSS:4.0/...` or `CVSS:3.1/...` string and source.

### 6.3. Base Severity Differs from Environmental Context

For example, a vulnerability with a vector requiring a network attack where the service:
- Is exposed publicly via Ingress, without authentication, receiving attacker-controlled input.
- Runs only as an internal Job with no ingress, reading signed artifacts.
- Has a `NetworkPolicy` denying ingress, but the ServiceAccount has permission to read Secrets via the API.
- Has a feature flag disabling the vulnerable path, though the flag can be turned back on.

These scenarios carry different risks despite having the same Base CVSS. Even so, blocking ingress does not automatically reduce risk to zero; egress, credential compromise, developer/admin access, and tainted inputs from queues/storage still remain.

### 6.4. What Not to Do

- Do not use "CVSS >= 9.0" as the sole patching rule.
- Do not interpret CVSS 9.8 as a 98% probability of exploitation.
- Do not assume CVSS v4.0 8.0 is more severe than v3.1 7.5 by naive numerical comparison.
- Do not "lower the score" without verifying that compensating controls are actually enforced.
- Do not ignore data/tenant impact if an attacker has a low-privileged entry but cloud IAM is overly broad.
- Do not lump multiple CVEs in the same package into one threat if their preconditions differ.

### 6.5. Table for Reading a Vulnerability

| Field | Question |
|---|---|
| CVSS source/version/vector | Who scored it and which version was used? |
| AV/PR/UI/requirements | What initial capability does the attacker need? |
| Affected package version | Does the distro revision have a backport? |
| Vulnerable component location | Build stage, final image, host, or runtime download? |
| Exploitable feature | Is the feature/code path enabled? |
| Environment impact | Which services/data/tenants/hosts are affected? |
| Threat activity | Are there KEV, EPSS, or recent reports/observations? |
| Compensating controls | What enforcement evidence and negative tests exist? |
| Residual uncertainty | What additional telemetry/tests/advisories are needed? |

## 7. EPSS, KEV, and Exploit Intelligence: Supplements, Not Replacements for CVSS

### 7.1. What Is EPSS?

FIRST EPSS provides a modeled probability of vulnerability exploitation within the EPSS forecast window (commonly described as 30 days) based on observed data/features. EPSS scores/percentiles change daily, do not measure consequence severity, and do not guarantee your environment is targeted. When using it, record the **date, score, percentile, and data version** if available.

### 7.2. What Is KEV?

CISA KEV lists CVEs with evidence of active exploitation under the catalog's criteria. If a vulnerability is in KEV, it is a critical signal for prioritization/threat activity, especially if the affected package is deployed and preconditions can be satisfied. However, **absence from KEV** does not prove a vulnerability has never been exploited, and a KEV listing does not prove a specific workload has already been attacked.

### 7.3. Exploit Maturity and Public PoCs

A public advisory or PoC can increase exploitation likelihood, though quality varies and a PoC may not match your architecture/configuration. In this lesson, only **read metadata and advisories defensively**—do not download or run exploits to verify.

### 7.4. Triage Signal Matrix

| CVE scenario | CVSS | EPSS/KEV | Context | Guiding Action |
|---|---|---|---|---|
| CVE-A | High | KEV listed | Internet-facing feature reachable | Urgent priority; review exploit/IR evidence |
| CVE-B | Very High | Low EPSS, not KEV | Package only in build stage | Check CI pipeline; do not call it runtime exposed |
| CVE-C | Medium | High EPSS | Pod has broad cloud role, input path reachable | May rank higher priority than B |
| CVE-D | High | Unknown | Time-bounded VEX not_affected with evidence | Verify VEX/expiry/config; monitor |
| CVE-E | Low | KEV listed | Privileged node service involved | Escalate per affected product & access path |

CVE-A…E and the intelligence values are **simulated**; do not infer real scores or KEV status for any actual CVE.

### 7.5. Threat Intelligence Is Time-Sensitive

- Read the advisory updated date, not just the published date.
- Save the EPSS snapshot timestamp and KEV catalog snapshot date.
- Check whether the CVE has been rejected/modified/merged.
- Check whether a patch is actually available for the distro/version in use.
- Check which products/configs an exploit campaign targets rather than overstating applicability.
- Re-evaluate when internet exposure or attack preconditions change.

## 8. Reachability and Preconditions: Decision Tree for Real-World Exploitation

### 8.1. "Reachable" Has Multiple Layers

1. **Artifact reachability:** is the binary/package in the running image?
2. **Code reachability:** can the vulnerable function be executed?
3. **Input reachability:** can an attacker feed data into that function?
4. **Network reachability:** does an attacker have a route to the service/API?
5. **Authorization reachability:** does an identity have permission to call the endpoint?
6. **Configuration reachability:** is the vulnerable feature/flag enabled?
7. **Runtime reachability:** do process/OS/arch/permissions satisfy the conditions?
8. **Impact reachability:** from the compromised process, can data/host/other tenants be reached?

### 8.2. Do Not Confuse "Unproven Reachable" with "Unreachable"

A static call graph or SBOM showing no direct call to a function may miss dynamic dispatch, plugins, reflection, optional features, and runtime code loading. Dynamic tracing in a test suite does not cover all request paths. A `not_affected` declaration requires appropriate rationale and evidence; if missing, record `under_investigation`.

### 8.3. Decision Tree

```mermaid
flowchart TD
    CVE["CVE in scan"] --> PACKAGE{"Affected component and revision match?"}
    PACKAGE -->|"No, proven"| FP["Not affected for this artifact; document proof"]
    PACKAGE -->|"Unknown"| INVEST["Investigate package/distro/arch"]
    PACKAGE -->|"Yes"| DEP{"Deployed final artifact or impacted build host?"}
    DEP -->|"No"| TRACK["Record non-runtime scope; verify CI exposure"]
    DEP -->|"Yes"| PATH{"Vulnerable code + attacker inputs reachable?"}
    PATH -->|"Unknown"| INVEST
    PATH -->|"No, verified"| VEX["Document precise not_affected basis + expiry"]
    PATH -->|"Yes or credible"| ACCESS["Network/auth/config preconditions"]
    ACCESS --> IMPACT["Process, Pod, node, IAM/data blast radius"]
    IMPACT --> THREAT["CVSS + EPSS + KEV + observed attempts"]
    THREAT --> DECIDE["Patch/mitigate/contain with owner and SLA"]
    DECIDE --> VERIFY["Redeploy exact digest and regression tests"]
```

### 8.4. API Parser Preconditions Example

Suppose a simulated CVE affects `example-parser 2.4.x` **when feature `enableLegacyDecode=true` processes untrusted input**.

- Having the package in the image: **insufficient**.
- App actually invokes the parser and enables the legacy feature: increases likelihood.
- Upload requests from the Internet enter the parser via an unauthenticated endpoint: clearer attack path.
- NetworkPolicy denies ingress, yet Ingress/Gateway still routes via a proxy: must verify the end-to-end path, not just Pod IP.
- Parser runs in a non-root container with `capabilities.drop: ["ALL"]`: reduces post-exploitation privileges, but does not eliminate RCE.
- Pod ServiceAccount has `get secrets` permission and a cloud role reading many buckets: large blast radius.
- Feature flag is off in production, confirmed via config and negative test: may reduce exposure; must still patch per risk policy.
- App has no parser in the final image, verified by artifact digest/platform: finding may be a runtime mismatch/false positive, but still inspect the build stage.

### 8.5. Do Not Test with Exploit Payloads

To verify a feature path, run unit/integration tests with **benign inputs** to prove the call path/config, request routing, and authorization. Do not craft payloads reproducing RCE/SSRF/kernel memory corruption or run PoCs in production. If vendor-specific remediation verification is required, prefer vendor-approved regression tests in an isolated sandbox.

## 9. Code Call Path Analysis: Static, Dynamic, and VEX

### 9.1. Signals of Package Presence

An SBOM showing `libxyz` in the final image provides **inventory evidence** if the SBOM is valid, but does not state whether the running process currently loads the library. In language runtimes, a package can be:
- Bundled but unused.
- Imported/loaded conditionally via a feature flag.
- Executed only in an optional CLI subcommand.
- Invoked via plugins/reflection/dynamic imports.
- Invoked when the app consumes a queue message rather than over HTTP.
- Located in an init, migration, or maintenance command.
- Invoked by a child process separate from the main app.

Thus, reachability is not merely whether an HTTP endpoint is open.

### 9.2. Tiers of Reachability Evidence

| Evidence | What It Supports | What It Does Not Prove |
|---|---|---|
| Package inventory/purl/SBOM | Component exists in artifact | Code path executed |
| Dependency import/call graph | Some call paths can reach the vulnerable function | Dynamic paths/complete coverage |
| Runtime loaded module/process event | Binary/library loaded at a point in time | Attacker controls function input |
| Safe integration test | A path can trigger relevant code in test | All production paths behave identically |
| Feature flag/config review | Vulnerable feature enabled/disabled per config | Runtime config has not drifted |
| Ingress/Auth/NetworkPolicy review | Attacker path per policy | Actual network enforcement |
| Service/data audit | An identity performed a real action | Payload exploited the CVE |
| Signed VEX statement | Producer asserts status and rationale | Valid if subject/version/config mismatch |

### 9.3. Four Common VEX Statuses

In many VEX workflows (such as CycloneDX or CSAF VEX), statuses correspond to:
- `affected` — artifact is affected.
- `not_affected` — justified as unaffected, with justification.
- `fixed` — version/artifact has been fixed.
- `under_investigation` — under verification, inconclusive so far.

Exact syntax, taxonomy, and justifications vary by format/version and must map properly to the schema. `not_affected` should never be a one-line "do not use library" lacking proof, subject digest, or configuration assumptions.

### 9.4. VEX Is a Provenance-Backed Claim

Each VEX entry needs:
1. Exact CVE/identifier and advisory source.
2. Exact artifact/PURL/image digest or product/version scope.
3. Trust identity of the VEX author/publisher and signature if policy requires it.
4. Status/justification/detail.
5. Evidence links (source code/config/runtime test).
6. Published/updated timestamps, review date/expiry.
7. Conditions that invalidate the claim (feature enabled, code upgrade, image rebuild).

If a VEX belongs to digest A, do not automatically apply it to digest B (even with the same tag). If the source author is untrusted, treat the VEX as reference only, not an automatic waiver.

### 9.5. When Reachability Cannot Be Verified

Explicitly record "affected package present, runtime reachability unknown," assign an owner, and prioritize by exposure/KEV/impact. Never downgrade severity or defer indefinitely just because tooling could not build a call graph.

## 10. Vulnerabilities at the Image, OS Package, and Host Kernel Layers

### 10.1. Mandatory Remediation Axis

| Vulnerable Layer | Where Code Runs | Typical Fix | Must Verify |
|---|---|---|---|
| App/library in final image | User-space container | Update dependency/rebuild image | PURL/version + runtime digest |
| OS userland package | User-space container | Update base/distro revision or remove package | Distro advisory + package release |
| Build tool/dependency | CI builder, build stage | Harden/update build pipeline, ephemeral builder | CI provenance/permissions |
| Host Linux kernel | Shared host/node kernel | Node OS/kernel patch/reboot per change | Node kernel version, workloads rescheduled |
| Container runtime/CRI | Node daemon/runtime | Patch containerd/CRI-O/runc per vendor | Runtime version and node maintenance |
| CNI/CSI agent | Node/cluster privileged components | Update node agent/controller image/config | DaemonSet + policy + node coverage |
| Kubernetes API/control plane | Managed/self-hosted control plane | Platform/vendor fix/upgrade | Control-plane version, provider advisory |
| VM guest kernel | Guest VM/microVM | Update guest OS/kernel/image | Guest version, actual VM deployed |
| VMM/hypervisor/firmware | Host/provider plane | Vendor/provider patch | Host/firmware assurance, maintenance evidence |
| Registry/GitOps/CI tooling | Delivery/control plane | Patch service and restrict credentials | Audit/rollout, provenance and policy |

### 10.2. App Image Rebuilds Do Not Patch the Host Kernel

A vulnerability requiring host kernel capability/namespace exposure can impact multiple Pods even when userland images are CVE-clean. Conversely, reimaging/rebooting a node does not automatically update a vulnerable Java/Python/Go package inside an application image. The assessment must pinpoint the exact **owner and deployment artifact** of the patch.

### 10.3. Distroless/Scratch Are Not Immune

Minimal images reduce package inventory and certain attack surfaces, yet the application binary, statically linked libraries, TLS/crypto code, and the inherited host kernel can still contain vulnerabilities. Scanners may miss vendored/static components; combine with build SBOM/source dependency scanning.

### 10.4. Host Kernel Preconditions

A kernel CVE may depend on a configured/enabled/disabled subsystem, capabilities, unprivileged user namespaces, kernel config, syscalls, eBPF, overlayfs, or specific hardware drivers. You do not need to "try exploiting it" to check; use kernel version, distro patch status, config baseline, available modules/features, and vendor advisories. When unknown, opt for patching or mitigating restrictions based on risk.

### 10.5. Rootless/User Namespaces and Effective Privileges

User namespaces/rootless can map UID 0 inside a container to an unprivileged host UID; this reduces some impacts, but does not eliminate kernel vulnerabilities. `privileged`, host mounts, broad capabilities, runtime sockets, or host networking alter the threat boundary. Always record **effective** privileges, not just YAML intent.

## 11. OCI Images, Multi-Stage, and Multi-Architecture

### 11.1. A Single Tag May Point to an Image Index

An OCI image index can contain separate child manifests for `linux/amd64`, `linux/arm64`, or variants. Child layers/packages differ, so:
- A CVE may affect platform A but not B.
- Distro packages and fixed revisions may differ by architecture.
- Scanning an index requires proving **per-platform coverage**.
- An index signature/attestation does not automatically prove every child was scanned equivalently.
- A Kubernetes node selects the matching platform; actual runtime image identity may be the child manifest/config/image index depending on the CRI.

### 11.2. Data Example

```text
Requested OCI reference:
  registry.example.invalid/apps/checkout@sha256:<INDEX_DIGEST>

Index:
  linux/amd64 -> manifest <AMD64_DIGEST>
  linux/arm64 -> manifest <ARM64_DIGEST>

Scanner:
  amd64: libfoo 2.5.1, CVE-X affected
  arm64: libfoo 2.5.4-r1, distro advisory fixed

Actual Pods:
  Pod P1 on amd64 node => affected candidate
  Pod P2 on arm64 node => verify fixed revision
```

A single scan result for `"checkout:stable"` is insufficient. Scan and store results by digest/platform/DB time, and verify node architecture and exact runtime artifact.

### 11.3. Multi-Stage Dockerfile

```dockerfile
# Review-only: example.invalid image references are placeholders.
FROM registry.example.invalid/build/toolchain@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY . .
RUN ./scripts/build-approved-artifact.sh

FROM registry.example.invalid/runtime/base@sha256:<RUNTIME_DIGEST>
COPY --from=build /src/dist/app /usr/local/bin/app
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

Builder packages are not automatically present in the final image, but the builder may hold registry credentials and CI secrets; assess build-time risk separately. `COPY --from=build` can carry linked binary libraries or embedded packages into the final image. Manifest snippets are illustrative only—never build directly with placeholders.

### 11.4. Required Checks

- Source commit and builder provenance.
- Build platform/architecture and final manifest digest.
- SBOM of final images; builder SBOM/scan per CI threat model.
- Runtime effective package inventory.
- Attestations with the exact matching digest as subject.
- Registry promotion does not rewrite unreviewed artifacts.
- Runtime process/file inventory if the app performs dynamic downloads.
- Images of init, sidecar, and ephemeral containers, not just the main app.

## 12. Real Kubernetes Workloads: PodSpec May Differ from Template

### 12.1. Deployment Layers

A chart or Kustomize template is not yet the live configuration:
1. Git manifest/source template.
2. Rendered chart/Kustomize/CI artifact.
3. API-server mutating/validating admission decisions.
4. Controller-created ReplicaSet/Pod.
5. Live PodSpec and Node scheduling.
6. Runtime CRI/imageID/process state.
7. External cloud IAM/network/storage enforcement.

A vulnerability is only assessed in deployment context once critical layers have been reconciled.

### 12.2. Pod Fields to Inspect

| Field | Risk Impact |
|---|---|
| `spec.containers[].image` | Main artifact/version/digest |
| `spec.initContainers[].image` | Init and native sidecar executable exposure |
| `spec.ephemeralContainers[].image` | Debug image added via subresource UPDATE |
| `securityContext.runAsNonRoot`/UID | User-space privilege |
| `allowPrivilegeEscalation` | NoNewPrivs behavior/exec privilege |
| `capabilities.add/drop` | Kernel operation privileges |
| `seccompProfile` | Syscall attack surface |
| `privileged`/hostPID/hostNetwork/hostIPC | Host boundary sharing |
| `volumes.hostPath`/volumeMounts | Host filesystem and credentials exposure |
| `serviceAccountName`/automount token | Kubernetes API authority |
| `imagePullSecrets` | Registry pull access, not artifact approval |
| `nodeName`/RuntimeClass | Node/kernel/sandbox placement |
| `resources`/limits | Availability/blast-radius |
| `env/valueFrom` | Config/secret exposures; values must not be dumped |

### 12.3. Illustrative Pod Hardening for Review

```yaml
# Review-only, not deployable with placeholder digest.
apiVersion: v1
kind: Pod
metadata:
  name: checkout-review
  namespace: security-lab
spec:
  serviceAccountName: checkout-runtime
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/apps/checkout@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 100m, memory: 128Mi}
        limits: {cpu: 500m, memory: 512Mi}
```

`automountServiceAccountToken:false` is only appropriate if the application does not need a Kubernetes API token; if the app needs the API, use a dedicated SA with minimal permissions and token controls. `seccompProfile: RuntimeDefault` depends on runtime/node support; verify enforcement.

### 12.4. Admission and Defaults Can Alter Outcomes

Admission webhooks can inject sidecars, modify images, set defaults, or reject security fields. Pod Security Admission (PSA) Baseline/Restricted checks Pod security controls, yet **does not automatically verify** scanners/CVEs/image provenance. Image signing/admission and runtime policies are separate controls.

### 12.5. Basic Read-Only Commands

```bash
# Run ONLY in authorized sandbox context/namespace.
kubectl config current-context
kubectl -n security-lab get deploy checkout -o wide
kubectl -n security-lab get pods -l app=checkout -o wide
kubectl -n security-lab get pod <POD_NAME> -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'
kubectl -n security-lab get pod <POD_NAME> -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl -n security-lab get pod <POD_NAME> -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
```

Do not call `kubectl get secret -o yaml` to extract credentials; do not run `kubectl exec`/`debug` or modify workloads without authorization and a forensic plan. Without a lab cluster, perform a tabletop using synthetic Pod manifests.

## 13. Privileges, Isolation, and Blast Radius of a Vulnerability

### 13.1. After RCE, What Does an Attacker Gain?

A hypothetical app-level RCE allows code to execute with the container process's privileges—**it does not automatically mean host root or cluster-admin**. Consequences depend on:
- UID/GID, Linux capabilities, seccomp/LSM.
- Writable filesystems/volumes, hostPath, and runtime sockets.
- Mounted/granted ServiceAccount/cloud credentials.
- Network/egress routes, metadata services.
- Secret env/volumes, KMS access, external storage.
- NetworkPolicy/mesh authorization and data service permissions.
- Cgroup limits, node co-residency, and kernel vulnerabilities.

### 13.2. Three Configurations, Same App CVE, Different Blast Radius

| Case | Runtime controls | Potential Consequences |
|---|---|---|
| C1 Hardened | Non-root, drop ALL, RuntimeDefault, read-only rootfs, SA token disabled, default-deny egress | RCE can still manipulate accessible app inputs/data; blast radius is constrained |
| C2 Broad identity | Non-root, but SA `list secrets`/broad cloud role, open egress | RCE can abuse API permissions even without host privileges |
| C3 Privileged node agent | `privileged`, host mounts/runtime socket, broad node cloud role | RCE can touch host/node and co-resident Pods; priority typically escalates sharply |

This is **potential impact**, not a claim that an attacker has achieved every step. Host escape may not even be needed if a cloud role allows reading another tenant's data.

### 13.3. Do Not Compare Containers to VMs by Slogan

Standard containers share the host kernel. VM-backed sandboxes (e.g., Kata) add a guest kernel/hypervisor boundary; user-space syscall sandboxes (e.g., gVisor) reduce exposure via a different mechanism. Risk reduction depends on the actual deployed runtime, interface support, patch state, IAM/network, devices, and anti-downgrade admission. Do not treat `runtimeClassName` in PodSpec as proof that a VM guest was actually created.

### 13.4. When Escalation Must Be Host-Level

If a finding affects the kernel/CRI/privileged agent, a vulnerable Pod may be an **entry point** affecting the node. Still, do not declare "node compromised" from a scanner finding alone. Check node version, kernel patch/advisory, agent privileges, and telemetry; if actual indicators of compromise appear, hand off to IR.

## 14. Network Exposure and Routing: Check Both Ingress and Egress Paths

### 14.1. Real Attack Surface Is Not Just Service Type

A Pod can be reachable via:
- External LoadBalancer/Ingress/Gateway/API gateway.
- Internal ClusterIP Service.
- Service mesh traffic and peer workloads.
- NodePort/hostNetwork or platform-managed proxies.
- Job queues, object storage inputs, or webhooks.
- CI/admin tools, port-forward/exec privileges.
- Cloud public endpoint proxies or sidecars.
- Egress callbacks to an attacker-controlled service via outbound requests.

Having no `Ingress` does not mean a workload receives no untrusted input; a queue or object store can hold attacker-uploaded data.

### 14.2. Map the Vulnerable Code Path to the Actual Route

```text
External user
  -> CDN/WAF
  -> Ingress/Gateway
  -> Service -> Pod
  -> auth/middleware
  -> vulnerable parser call
  -> ServiceAccount / DB / cloud IAM
```

For each edge, ask:
1. Does the route exist in production at scan time?
2. Which source principals are allowed to call it?
3. What controls exist at each layer (network, TLS, auth, input validation)?
4. Is the control **actually enforced** or merely configured?
5. Are there alternate routes: admin API, direct Service, queue, cloud API?
6. If the route is blocked, does the workload pull attacker-controlled data internally?
7. Have positive/negative tests using benign data confirmed the result?

### 14.3. NetworkPolicy Is Not Application Authorization

NetworkPolicy (when supported by the CNI) filters Pod traffic by selectors and ports/protocols, but does not replace mTLS/app auth and does not guarantee blocking all traffic/node paths/sidecar-localhost in the way people often expect. An **absent policy** usually does not default to default-deny. Inspect both ingress and egress, namespace selectors, CNI status, cloud SGs, and egress proxies.

### 14.4. Reduced Network Paths Do Not Equal Zero Risk

If a vulnerability is only exploitable via an external HTTP request and ingress is demonstrably blocked, exposure may be reduced. However, if an attacker has a compromised internal Pod, ServiceAccount, or queue producer, another path may still exist. Document threat actor assumptions and unknowns.

## 15. Identity, Secrets, RBAC, and Cloud IAM in Vulnerability Assessment

### 15.1. A Bug Can Become Cross-Tenant Risk Through Permissions

| Capability After App RCE | What to Check |
|---|---|
| Pod ServiceAccount token | Mounted? audience/expiry? RBAC verbs? |
| Kubernetes API access | `get/list secrets`, `create pods`, `exec`, rolebindings? |
| Cloud workload identity | Object storage/KMS/compute/network write permissions? |
| Registry credentials | Pull-only or push/sign/prod promotion? |
| CI/CD credentials | Can job runner deploy/modify manifests? |
| Database credentials | Scope/table/tenant data and row-level security? |
| Queue/object store | Can it read/write data from other teams? |
| Secrets volumes/env | Can process RCE read values even without host root? |
| Egress routes | Can it call metadata endpoints/external APIs? |

### 15.2. `kubectl auth can-i`: Useful, With Limitations

```bash
# Read-only authorization query for CURRENT actor only.
kubectl config current-context
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i list secrets
kubectl -n security-lab auth can-i create pods
kubectl -n security-lab auth can-i patch rolebindings
```

This checks the permissions of the **current identity**, not automatically the workload's ServiceAccount. To verify the real SA's permissions, perform an authorization review/impersonation under platform authority and official RBAC sources; do not self-run `--as=system:serviceaccount:...` unless authorized.

### 15.3. "Secrets Not Visible in Image" Does Not Mean RCE Cannot Read Them

Runtime Secret mounted files/env or remote Secret managers may be accessible to the app process. Read-only access to Vault/KMS/object storage can still cause major confidentiality impact. Specify exact data classification and identity scope; do not print values to prove permissions.

### 15.4. Application-Level Controls

Authenticated endpoints, mTLS, validated inputs, row-level authorization, least-privileged DB users, and rate limits can reduce preconditions/impact. Still, tests and config evidence are required. Do not assume a WAF blocks every deserialization/injection issue; WAFs have bypasses and are suited to limiting specific attack classes.

## 16. Attack Path / Blast-Radius Graph: From Finding to Consequence

### 16.1. Think in Edges Rather Than Single Scores

An attack path is a chain of conditions an attacker must traverse. For example:

```mermaid
flowchart LR
    INTERNET["Unauthenticated external user"] --> GW["Internet-facing Gateway"]
    GW --> API["Vulnerable API parser"]
    API --> PROC["App process UID 10001"]
    PROC --> SA["Pod SA token accessible?"]
    PROC --> DB["DB credentials available?"]
    SA --> K8S["Kubernetes API permissions"]
    DB --> DATA["Sensitive customer data"]
    K8S --> PODS["Other Pods/Secrets if RBAC allows"]
    PROC --> NET["Egress/NetworkPolicy controls"]
    NET --> EXT["Potential external destination"]
```

Every arrow demands evidence. If `automountServiceAccountToken:false` and no alternate API credentials exist, the path through the Pod SA is cut. However, the path to the DB may still be open if the app holds data read permissions. Evaluate edge by edge rather than dismissing the entire vulnerability.

### 16.2. Example Edge Evidence Table

| Edge | Evidence | Status |
|---|---|---|
| Internet → Gateway | Production routing config + synthetic request test | Verified |
| Gateway → vulnerable handler | Route table/call graph/unit test | Verified/Unknown |
| Handler → vulnerable function | Code/config review | Verified/Unknown |
| Process → Kubernetes API | SA token/RBAC/network | Denied/Allowed/Unknown |
| Process → customer DB | DB user permissions and query audit | Allowed limited/Unknown |
| Process → Internet egress | CNI/mesh/cloud policy test | Denied/Allowed/Unknown |
| Process → host kernel | Kernel syscalls/caps/seccomp/namespace | Shared kernel, effective risk context |
| Process → other tenant | RBAC/network/data IAM | Denied/Allowed/Unknown |

"Unknown" must have an owner and due date; never default to "denied" just because an architecture diagram says so.

### 16.3. Prioritize Attack Paths with Strongest Evidence

A high-CVSS finding with no route for the target attacker may be triaged differently from a lower-CVSS finding with a verified attack path and highly sensitive assets. However, findings under active exploitation, affecting nodes/control planes, or triggering hard policy gates must be escalated immediately per organizational standards even when some edges remain unknown.

### 16.4. Excluding an Attack Path Requires a Negative Test

Seeing `NetworkPolicy` in Git is not enough. Check the live policy and CNI enforcement, using an allowed dummy endpoint as a positive control and a forbidden dummy endpoint as a negative control in an approved sandbox; inspect responses/auth without testing exploit payloads.

## 17. Prioritization Model: Hard Gates First, Scoring Second

### 17.1. Why Not Use `CVSS × EPSS × exposure`?

CVSS is vector-based severity; EPSS is a predictive model estimate; asset impact and exposure are often qualitative with high uncertainty. Multiplying these numbers directly produces "false precision." A KEV CVE on a public service may require immediate action even if a formula yields a small number, and a host-kernel finding may carry special priority due to node blast radius.

### 17.2. Hard Gates Requiring Escalation

Organizations must define their own gates. Examples:

- CVE is in KEV or has evidence of exploitation in the wild **and** the affected component is deployed with a credible attack path.
- Vulnerability affects an Internet-facing unauthenticated endpoint with severe impact and reachable preconditions.
- Vulnerability affects the Kubernetes API, node kernel, privileged agent, registry signer, or cloud control plane with high blast radius.
- Vulnerability has evidence of exploitation on an organizational asset (incident), regardless of CVSS.
- Exposed Secrets/credentials or RCE reaching an identity with cross-tenant/cloud-admin rights.
- Regulatory/customer notification/policy deadline triggered.
- Finding lacks telemetry/reachability evidence in a high-criticality asset alongside active threat intel.

A hard gate triggers **rapid triage/escalation**, not an assertion of confirmed exploitation; the remediation path must fit the impact and update feasibility.

### 17.3. Guiding Matrix After Hard Gates

| Context | Exposure | Threat intel | Blast radius | Suggested Priority |
|---|---|---|---|---|
| Public unauthed input reaches vulnerable path | Verified | KEV or active attempts | Customer data / admin | Emergency/critical |
| Internal queue has untrusted producer | Plausible | Exploit publicly discussed | Service data | High |
| Library present but path unknown | Unknown | High EPSS | Sensitive DB | High investigate; do not silently waive |
| Package in build-only stage | Not in runtime, CI still exposed | No known active exploitation | Signing credentials in builder | Separate CI risk review |
| Host kernel affected, broad shared-node tenancy | Host boundary | Known active exploitation | All Pods/node | Emergency node patch/mitigation |
| Distro backport confirmed fixed | Scanner version false positive | Advisory documents fix | No affected code | Close with evidence |
| Vulnerable feature disabled, signed VEX and verified config | Path blocked with evidence | Low active activity | Medium | Timeboxed mitigation + monitor |
| Unsupported legacy runtime exposed publicly | Verified | Unknown | High | High/critical, modernization owner |

Do not assume every case fits the table blindly: record evidence/source/timestamp, operator owner, and organizational policy.

### 17.4. Risk Decision Object

```yaml
# Illustrative internal schema; NOT a Kubernetes API object.
finding_id: CVE-EXAMPLE
artifact_digest: "sha256:<FULL_DIGEST>"
affected_platform: "linux/amd64"
component_purl: "pkg:generic/example@1.0.0"
workload:
  cluster: "prod-example"
  namespace: "payments"
  controller: "Deployment/payments-api"
  owner: "payments-team"
  data_classification: "restricted"
evidence:
  scanner_db_at_utc: "2026-12-14T00:00:00Z"
  advisory_version: "vendor-2026-12"
  reachable_code_path: "under_investigation"
  network_exposure: "external_verified"
  runtime_privileges: "nonroot-no-new-privileges"
  kev_status: "unknown_at_snapshot_time"
  epss_score: "unknown_at_snapshot_time"
decision:
  priority: "high_investigate"
  action: "confirm_reachability_and_patch"
  owner: "payments-security"
  due_utc: "2026-12-18T00:00:00Z"
  exception: null
```

`CVE-EXAMPLE` and the dates in this YAML are simulated. In production, do not store raw scanner output containing credentials or sensitive payloads.

## 18. Analyzing Asset Impact, Lateral Movement, and Availability

### 18.1. Asset Criticality

The same bug can affect:
- A public marketing site with minimal data.
- A payment service handling PII and payment capabilities.
- A registry signing service authorized to sign all images.
- A Kubernetes cluster-admin controller.
- A CI runner serving multiple projects.
- A GPU node shared across tenant workloads.
- A backup controller or key management service.

Evaluate **data classification, number of affected tenants, privilege delegation, lateral access, and availability SLO** rather than merely counting replicas.

### 18.2. What Happens If the Process Is Compromised?

Establish the "maximum plausible privilege" under constraints:
- Which Secret volumes/env can it read?
- How long are API tokens valid?
- Which verbs on which resources do RoleBindings grant?
- Does the cloud role contain resource wildcards?
- Are there HTTP/TCP routes to DBs/other teams?
- Are there shared PVCs, node filesystem mounts, or runtime sockets?
- Does it hold push/retag/sign image permissions?
- Can it create Pods/Jobs/privileged workloads?
- Do resource limits and node placement constrain DoS?
- Does audit/EDR exist to detect and revoke rapidly?

### 18.3. Namespace Is Not a Hard Security Boundary

Kubernetes Namespaces scope API objects, but do not create separate kernels or default-deny all pod-to-pod communication. Tenant isolation requires additional RBAC, NetworkPolicy/CNI, secrets/storage/IAM isolation, node placement, and admission. When a vulnerability can lead to process execution, these controls are critical inputs to the impact assessment.

### 18.4. Blast-Radius Sample

```text
Finding F-11: unauthenticated parser issue in API

Pod app process:
  UID 10001
  ServiceAccount token automount disabled
  No hostPath, capabilities dropped, seccomp RuntimeDefault
  DB credential read-only to specific tenant dataset
  NetworkPolicy allows only DB, approved DNS and partner API
  5 replicas on shared Kubernetes node pool

Residual:
  Attacker may access app process memory and DB records within role
  Host kernel still shared; no confirmed host exploit path
  Partner API egress could be abused according to app permissions
  Other tenant data scope needs DB row-level authorization evidence

Decision:
  Patch priority remains high due to public input path + sensitive data
  Least privilege reduces blast radius but is not a reason to waive CVE
```

### 18.5. Availability Risk of Remediation

Patching can also cause SLO impact: incompatible library APIs, image growth, restart storms, control-plane upgrades, kernel reboots. Do not use availability to delay indefinitely; establish canaries, redundancy, maintenance windows, or emergency mitigation/rollout plans.

## 19. Practical Case A: High Score, Unproven Exploit Path

### 19.1. Scenario

A scanner reports a simulated CVE in `image-builder-tool` with a high Base CVSS. The tool is used in an intermediate builder and is not copied into the final runtime image. The production Pod contains only a statically built binary, with no shell or package manager. However, the CI builder is allowed to push to the staging registry.

### 19.2. Proper Classification

- **Runtime container finding:** no evidence the affected component exists in the deployed image.
- **CI/build-time risk:** can be serious if the builder processes untrusted code/downloads or holds credentials.
- **Scanner accuracy:** verify full package PURL/distro, SBOM scope, and final manifest digest.
- **Priority:** based on build pipeline exposure and signing/push privileges; do not close the entire finding as a "false positive" while the build-stage attack path remains open.

### 19.3. Evidence Checklist

- Multi-stage build recipe and signed provenance.
- Final image package/filesystem/SBOM inventory.
- CI worker/runtime version and builder isolation.
- Scope of token/push/signing credentials.
- Input sources/third-party dependencies.
- Affected version/advisory.
- Owner/approved remediation path for the builder.
- Post-fix CI job logs and artifact digest.

### 19.4. Common Mistake

"The package is not in the final image, so the entire system is safe" is wrong. A builder compromise can taint artifacts delivered to many services. Conversely, "every runtime Pod is critical because the builder scan is critical" is also a scope error. **Record two distinct risk records** if needed.

## 20. Practical Case B: Moderate Score, Easy Attack Path to Assets

### 20.1. Scenario

A simulated CVE has Medium Base severity in an upload parser. The application is Internet-facing, the upload endpoint is unauthenticated, and the parser path is enabled. The process is non-root, yet the DB role has very broad read access across records, and Internet egress is unrestricted.

### 20.2. Evidence Raising Priority

1. Public ingress route verified.
2. Vulnerable code path verified via source/call graph and safe integration test.
3. User-controlled input reaches the parser.
4. Compensating controls not verified as enforced.
5. Broad ServiceAccount/DB role enlarges impact.
6. Threat intelligence indicates rising exploit activity, if applicable.
7. Runtime telemetry shows flow/process anomalies post-release, if applicable.

### 20.3. Decision

This may be prioritized as emergency/high ahead of a Base-critical CVE confined to a build stage, based on **exposure and asset impact**, not because a medium score is inherently more severe. Reduce the attack path using WAF/request limits/feature disablement or network scoping while patching, ensuring mitigations are tested and have an owner/expiry.

### 20.4. Post-Patch Verification

- Final image no longer contains the affected version per vendor advisory (including distro backports).
- Vulnerable parser behavior is fixed without reproducing an exploit.
- Business positive upload tests PASS.
- Auth/route/size/type validation and negative policy tests PASS.
- Actual production Pods' imageID/digest match the approved patched release.
- Runtime alerts and WAF/flow metrics are monitored after rollout.

## 21. Practical Case C: Kernel/CRI Risk in a Node Pool

### 21.1. Scenario

An advisory affects a kernel component under a specific configuration. The node pool hosts many Pods from multiple teams; a DaemonSet is granted host privileges for observability. The main app image scanner does not report this CVE, yet the node kernel may fall within the affected range.

### 21.2. Questions to Answer

- What are the node OS/kernel distro and full patched revision?
- Is the relevant kernel configuration/module feature enabled?
- Has the vendor backported the fix?
- Can capability/syscall/namespace preconditions be reached from a tenant Pod?
- Does the node run untrusted workloads or privileged Pods?
- How do workloads use rootless/seccomp/LSM/PSA/hard runtime boundaries?
- Is there node IAM/metadata access and sensitive secrets?
- Is there active exploit evidence or a KEV listing for the corresponding product?
- How is node maintenance/reboot scheduled?
- Is there HA/quorum/disruption-budget capacity to patch safely?

### 21.3. Remediation Measures

- Patch/upgrade node kernel/CRI/agent per vendor and reboot/replace nodes as needed.
- Isolate high-risk untrusted workloads from the affected node pool if the threat model requires it.
- Restrict capabilities/syscalls/host mounts per approved policy.
- Upgrade privileged agents verified to be affected.
- Monitor node/kernel/runtime signals while mitigations are active.
- Cordon/drain plans are executed by platform operators, never tested by learners on production.

### 21.4. Verification

A new Pod image does not prove the node kernel was patched. Node inventory, updated kernel release/vendor status, and actual reboot/replacement and workload rescheduling evidence are required. For provider-managed kernels/control planes, use provider patch evidence and cluster/node version context.

## 22. Temporary Mitigations: Must Be Verifiable and Have an Expiration Date

### 22.1. Mitigation Differs from Remediation

- **Remediation:** removing the vulnerability/affected component or updating to a vendor-fixed release.
- **Mitigation:** reducing exploitation preconditions/impact when rapid removal is not yet feasible.
- **Detection:** increasing observability/alerting when exploitation attempts occur.
- **Risk acceptance:** an authorized owner accepts residual risk within stated bounds and timeframe.
- **False positive:** a finding proven inapplicable within a specific scope.
- **VEX not_affected:** a product-specific status backed by evidence, not a blanket suppression.

### 22.2. Selecting Controls by Attack Path

| Exploit Prerequisite | Mitigation Candidate | Verification |
|---|---|---|
| Public reachable endpoint | Restrict route/auth/allowlist, validated input, temporary feature disable | Safe positive/negative HTTP request tests |
| Untrusted queue messages | Producer auth/signature, schema validation, tenant isolation | Good/bad dummy message flow |
| Overly broad Pod SA | Split RBAC/disable token mount if unused | RBAC review and authorized tests |
| Unrestricted egress | Scoped NetworkPolicy/egress proxy/cloud SG | Allowed/denied dummy destination tests |
| Privileged/hostPath Pod | Remove unnecessary privileges, dedicated platform node pool | Live PodSpec and admission negative tests |
| Vulnerable library unused feature | Disable feature with config governance and monitoring | Effective config + safe regression |
| Vulnerable host kernel | Patch or restrict affected interface per vendor, isolate workloads | Node config/version and policy checks |
| Exploitable third-party integration | Disable integration or restrict inbound source temporarily | Contract/owner approval and feature tests |
| High resource abuse risk | Quotas, rate limits, workload limits, and capacity alerts | Non-destructive load/capacity tests |

### 22.3. Do Not Promise WAFs/Network Controls Always Solve CVEs

A WAF can help reduce a class of payloads/endpoint requests, but does not fully protect internal queues, authenticated APIs, chained attacks, or alternate routes. Never lower priority solely because "there is a WAF" without control-specific tests. Similarly, a NetworkPolicy does not prevent a process from reading Secrets already mounted inside the Pod.

### 22.4. Time-Bounded Exception Template

```yaml
# Risk exception record; not a Kubernetes resource.
exception_id: "EXC-SEC-2026-042"
finding_id: "CVE-EXAMPLE"
scope:
  cluster: "prod-example"
  namespace: "reporting"
  workload: "Job/nightly-report"
  image_digest: "sha256:<CURRENT_DIGEST>"
reason: "Vendor fixed build not yet compatible with required library"
mitigations:
  - "Feature disabled and verified by safe integration test"
  - "Egress denied to external hosts"
  - "Restricted ServiceAccount"
risk_owner: "reporting-business-owner"
security_reviewer: "platform-security"
approved_at_utc: "2026-12-14T00:00:00Z"
expires_at_utc: "2026-12-21T00:00:00Z"
remediation_ticket: "SEC-1234"
residual_risk: "Unknown alternate parser path; monitored"
```

Do not issue a single waiver for `namespace=*` or for all future digests merely because one old version had a finding. When features, runtime, or threat intel change, revalidate the exception and support early revocation.

## 23. Remediation: Fix the Right Source, Rebuild, and Deploy the Exact Digest

### 23.1. Workflow from Source to Production

```mermaid
flowchart TD
    TRIAGE["Verified affected component + context"] --> FIX["Vendor fixed revision / source fix"]
    FIX --> BUILD["Reproducible CI build from protected commit"]
    BUILD --> SBOM["Generate SBOM + SCA + distro scan"]
    SBOM --> TEST["Unit/integration/security regression tests"]
    TEST --> SIGN["Sign exact OCI image digest + attest provenance"]
    SIGN --> PROMOTE["Approved registry promotion, verify digest"]
    PROMOTE --> CANARY["Deploy digest to sandbox/canary"]
    CANARY --> CHECK["Positive/negative tests + monitoring"]
    CHECK --> PROD["Production rollout by digest"]
    PROD --> LIVE["Read actual Pod UID/imageID/platform"]
    LIVE --> CLOSE["Close finding with evidence + future monitoring"]
```

### 23.2. Dependency Updates Can Introduce Incompatibility

- SemVer does not guarantee ABI/API compatibility.
- Base image upgrades can change libc, CA certificates, timezone, packages, and UID/filesystem layout.
- Framework upgrades can alter default security behavior.
- Distro backport fixed revisions may not increment the upstream major/minor version.
- Removing OS packages can break runtime dynamic library requirements.
- Multi-arch package fixes may differ between amd64 and arm64.
- Build/test pipelines reusing stale layers/caches can reintroduce the vulnerability.
- A canary on only one architecture may not represent the entire cluster.

### 23.3. Lock Identity from Scan to Deploy

```text
Scan result subject:
  repository + exact index/child digest + platform

CI attestation subject:
  same exact digest

Registry promotion:
  destination manifest digest matches approved artifact
  if digest changed due to rewrite, rescan/reapprove as policy requires

Kubernetes manifest:
  image: registry.example.invalid/apps/payments@sha256:<APPROVED_DIGEST>

Runtime verification:
  PodSpec reference + CRI imageID/platform mapping
  owner + environment + timestamp

Close criteria:
  no affected package version per correct vendor advisory
  approved positive/negative tests
  required security controls still enforced
```

### 23.4. "PR Merged" Is Not "Patched"

Do not close a finding based only on a commit or successful pipeline. You must verify:
- The production controller updated to the new release.
- All affected replicas/nodes/platforms redeployed (excluding approved exceptions).
- Old image digests no longer run in active workloads (or remain under a controlled rollback policy).
- Runtime inventory/scan reflects the fixed package.
- New image signer/attestation is valid.
- Monitoring and incident checks show no regressions.

### 23.5. Rollbacks Require Security Assessment

If rolled back to an older digest containing a KEV CVE, remediation can be undone. Release catalogs must track approved/revoked/rollback digests, blast radius, and business emergencies. Never roll back via a mutable `previous` tag without knowing the exact digest.

## 24. Post-Fix Verification: Policy Enforcement and Evidence

### 24.1. Multi-Layer Verification

| Layer | Positive Test | Negative Test |
|---|---|---|
| CI source/dependency | Fixed dependency builds/tests | Affected version rejected by release gate |
| SBOM/scan | Correct version/revision and subject | Wrong digest/architecture rejected |
| Signature/provenance | Approved signer/identity verified | Untrusted signer or mismatched subject rejected |
| Admission | Approved image/securityContext allowed | Tag-only/privileged/unapproved digest denied |
| Network | Approved service path works | Unauthorized dummy destination blocked |
| RBAC/cloud IAM | Required API operation works | Excess permission denied |
| App functionality | Benign input/regression tests pass | Unsafe feature disabled / input rejected safely |
| Runtime | Actual new digest/imageID running | Old revoked digest not running or flagged |
| Monitoring | Expected events visible | Sensor outage triggers gap alert |

### 24.2. Policy-as-Code Tests Do Not Replace Deployed Control Proof

A passing OPA/Kyverno/CEL fixture test proves rule logic against that input, yet you still need:
- Correct policy object/binding/namespace scope.
- Actual admission action set to Deny/enforce, not merely Warn/Audit.
- Verification that mutating webhooks do not introduce bypass paths.
- Coverage of relevant subresources (such as ephemeral containers UPDATE).
- Assurance that node selectors/labels/RuntimeClass cannot be bypassed by tenants.
- Reviewed failure policy, webhook HA, and timeouts.
- Verification of actual runtime imageID/privilege enforcement after admission.

### 24.3. Client vs. Server Dry-Run

`kubectl apply --dry-run=client` only checks local client-side processing/schema, not live admission. `--dry-run=server` can invoke the API server/admission and some webhooks, but requires sandbox scope approval, `sideEffects` policy review, and cannot substitute for integration/runtime validation. Never test deny cases by creating real privileged Pods in production.

### 24.4. Verifying Build-Stage vs. Runtime Remediation

Re-scan the **actual artifact** after rebuilding, recording DB version and exact distro/arch; verify live Pods. If the fix was only in the builder, assess CI risk and runner versions separately. If fixing the kernel, verify node patch/reboot/upgrade; never try to prove it using a container image scanner.

### 24.5. Minimum Evidence Bundle

```text
Finding ID / advisory source / captured at UTC:
Affected package PURL + distro revision:
Original image digest / platform / workload:
Actual exposure and attack-path assessment:
CVSS source/vector + EPSS/KEV snapshots:
Fix commit / signed CI provenance:
New image digest + SBOM/scan result:
Admission/policy test results:
App functionality test results:
Runtime Pod UID/imageID/node verification:
Compensating control evidence:
Residual risk and exception status:
Owner/reviewer/closure time UTC:
```

Protect the evidence bundle with RBAC/retention, containing no raw Secrets or sensitive customer payloads.

## 25. Runtime Monitoring: From "Has CVE" to Signs of Exploit Attempt

### 25.1. Vulnerability Assessment and Incident Detection Are Parallel Tracks

Vulnerability assessment asks "what **could** this attack path affect?"; runtime monitoring asks "are there **signs** an actor traversed that path?". Their outputs do not substitute for one another:
- Scanner reports affected: does not prove exploited.
- Anomalous runtime event: does not prove a specific CVE is the root cause.
- No alerts: may be due to a detection gap.
- Continuous app 500 logs: could be a functional bug or malicious input.
- Denied network flow: could just be misconfiguration, not successful lateral movement.

### 25.2. Evidence Sources Mapped to the Attack Path

| Point in Attack Path | Detection Signal | Evidence to Correlate |
|---|---|---|
| External request to vulnerable endpoint | Ingress/WAF/API gateway logs | Request time, route, auth status, synthetic vs. real |
| App spawns unexpected child process | Runtime process exec event | Pod UID, container ID, parent/executable, image digest |
| Unexpected egress | CNI/DNS/proxy/mesh flow | Destinations, verdict, bytes, process/SA |
| Sensitive API operations | Kubernetes audit | User, verb, resource/subresource, response |
| Cloud data access | IAM/object/KMS audit | Principal, action, target, result |
| Privilege/context drift | Container security events/LSM denials | Actual privileges, node, runtime class |
| Potential persistence | Pod/Job/RoleBinding changes | Actor/change ticket/admission |
| Resource abuse | CPU/GPU/network metrics | Workload baseline, job schedule, process context |

### 25.3. Conclusions by Evidence Level

```text
FINDING:
  CVE present in affected package/version (verified by advisory)

EXPOSURE:
  vulnerable code reachable from attacker-controlled input (verified/unknown)

SUSPICION:
  process/network/API anomalies consistent with attempted exploitation

CONFIRMED:
  incident evidence directly shows unauthorized action or asset access

NOT PROVEN:
  no evidence that the specific CVE caused observed behavior yet
```

Responding to an incident does not necessarily require identifying the exact CVE before containment. However, in a postmortem, never assign `CVE-XXXX` as the root cause solely because a suspicious process and an affected package coexisted.

### 25.4. When to Escalate from Vulnerability Triage to Incident Response

- Evidence of successful exploitation attempts or unauthorized activity exists.
- A signed production image was altered or the registry/signing trust root was compromised.
- Anomalous sensitive data access/logs coincide with an exposed vulnerable path.
- A Pod/Node/ServiceAccount shows process/API activity outside its business function.
- KEV/active campaign shows credible targeting evidence against a critical asset.
- Credentials were exposed or used without authorization.
- Signs of host/kernel/CRI compromise or telemetry tampering appear.

Hand off clearly with incident ID, UTC timeline, affected assets/identities, and outstanding uncertainty; never attempt to test exploits on production "to be sure."

## 26. Continuous Vulnerability Triage Lifecycle

### 26.1. Eight Recommended Internal States

1. **DISCOVERED:** scanner/advisory reports a finding.
2. **IDENTITY_VERIFIED:** exact package/distro/revision/digest/platform confirmed.
3. **DEPLOYMENT_MAPPED:** affected Pods, nodes, builders, control plane, or other environments identified.
4. **CONTEXT_ASSESSED:** preconditions, reachability, privileges, data, and threat intelligence evaluated.
5. **DECIDED:** patch, mitigate, investigate, not_affected, or accepted-with-expiry.
6. **FIX_IN_PROGRESS:** owner/PR/change, build/test/rollout underway.
7. **VERIFIED:** fix evidence and actual deployment readback, positive/negative tests complete.
8. **CLOSED_OR_MONITORED:** closure approved or timeboxed acceptance with scheduled recheck.

These states are a **workflow model**, not mandatory standard states of Kubernetes or any specific scanner product.

### 26.2. Intake Flow

```mermaid
flowchart TD
    INTEL["Scanner, vendor advisory, KEV/EPSS, SOC"] --> DEDUP["Normalize CVE + purl + digest + distro + platform"]
    DEDUP --> MATCH["Map to CI artifacts, registry and deployed Pods/nodes"]
    MATCH --> VALID{"Correct match and affected revision?"}
    VALID -->|"No with proof"| FP["Close scoped false positive + evidence"]
    VALID -->|"Unknown"| INVEST["Vendor/release/owner investigation"]
    VALID -->|"Yes"| CONTEXT["Preconditions, reachability, IAM, network, asset impact"]
    CONTEXT --> PRIOR["Hard gates + risk priority + SLA"]
    PRIOR --> FIX["Patch or mitigation/exception"]
    FIX --> TEST["Rebuild, scan, attest, deploy, verify"]
    TEST --> CLOSE["Evidence, review, continuous re-evaluation"]
    INVEST --> CONTEXT
```

### 26.3. Deduplicate Without Conflating Scope

A single CVE can generate hundreds of findings across the same digest/namespace. Deduplication keys should consider CVE/advisory, exact artifact digest/platform/package revision, and affected context. Yet one digest running across 10 services with different ingress/RBAC/data must receive **deployment-specific risk assessments** or child records—never merge all services into a generic "CVE-XXXX medium."

### 26.4. Integration with Change Management

Vulnerability fixes must connect:
- Ticket owner, PR/commit, and review approvals.
- CI scan/provenance/signature results.
- Image registry promotion release ID.
- Canary/staging tests and SLO dashboards.
- Production rollout timestamp/workload UID.
- Exception/waiver lifecycle and business risk approver.
- Runtime drift/scanner rechecks.

If a new deployment reuses a revoked digest, alert and block via admission policy where configured rather than just reopening a monthly spreadsheet.

### 26.5. Events Triggering Re-Evaluation

- New CVE or updated advisory/affected range.
- EPSS/KEV/exploit campaign update.
- Container/app release changing packages or feature flags.
- Ingress/public exposure or network policy change.
- ServiceAccount/cloud IAM permissions expansion.
- Node/CRI/kernel version change.
- Tenant/data classification change.
- VEX assertion/mitigation expiration.
- Runtime alert/incident.
- Registry image re-tag/repack/promotion altering the digest.

## 27. SLAs and Ownership: Clear Risk Tiers Without Fabricating Standards

### 27.1. Sample SLAs for Discussion

These are illustrative internal policy examples, **not legal deadlines or CVSS/CISA mandates**:

| Priority | Example Conditions | Triage | Patch or Mitigation |
|---|---|---|---|
| Emergency | KEV/active exploit reachable in critical public workload; confirmed compromise | Immediately per on-call | Emergency change per IR/BCP |
| High | Credible RCE path, important data, broad identity; host privileged boundary | Within business day | Within days per SLO/complexity |
| Medium | Affected package with constrained exposure, limited blast radius | Within short triage cycle | Per sprint/release window |
| Low | Low exposure, low impact, fixed schedule available | In reviewed backlog | Per maintenance cadence |
| Investigate | Package/version/path/scanner uncertain | Clear owner and deadline | Must not remain "unknown" indefinitely |

Organizations must set their own policies based on risk, customers, vendors, and regulatory obligations. Do not conflate "triage SLA" with "full remediation SLA" when protecting availability.

### 27.2. Example RACI

| Task | Developer | AppSec/DevSecOps | Platform/SRE | Business Owner | IR/SOC |
|---|---|---|---|---|---|
| Component/code reachability | Responsible | Consulted | Informed | Informed | Consulted |
| CVE/advisory intel | Consulted | Responsible | Consulted | Informed | Consulted |
| Pod/node/CRI evidence | Consulted | Consulted | Responsible | Informed | Informed |
| Priority/risk acceptance | Consulted | Recommends | Consulted | Accountable | Consulted |
| Dependency patch + tests | Responsible | Review | Supports | Informed | Informed |
| Node/kernel/control-plane patch | Informed | Review | Responsible | Informed | Consulted |
| Emergency containment | Consulted | Consulted | Responsible scope | Accountable per policy | Leads incident |
| Close finding with evidence | Provides | Reviews | Confirms runtime | Informed | Informed |

Actual responsibilities vary by org chart; a "RACI" does not grant Kubernetes permissions or bypass change control.

### 27.3. Overdue Findings Require Escalation

If a due date passes unpatched:
1. Confirm current exposure and exploit intel.
2. Check whether mitigations are enforced.
3. Escalate to the owner and business risk lead.
4. Require a revised date with justification and approver.
5. Constrain exceptions with TTLs/controls.
6. Track repeated overdues with metrics.
7. Never manually downgrade CVSS/severity just to close a KPI.

### 27.4. High-Impact Findings That Cannot Be Patched Immediately

May require:
- Temporarily disabling a feature/endpoint.
- Adding replicas/HA before node reboots.
- Moving the workflow to isolated processing or a trusted sandbox.
- Reducing IAM scopes/disabling unused SA tokens.
- Temporarily denying exact external egress/ingress per dependency map.
- Increasing monitoring/incident readiness.
- Business continuity/DR runbooks.
- Written timeboxed risk acceptance.

**Note:** "Cannot patch" requires technical evidence, not just "team is busy" or "afraid to deploy."

## 28. Reproducibility: Evidence Must Be Bound to a Versioned Snapshot

### 28.1. Minimum Snapshot Contents

```text
Assessment record ID:
UTC assessed_at:
Scanner name/version and vulnerability DB timestamp:
Advisory source/version and fetched_at:
CVSS version/vector/source:
EPSS score/percentile/date (if available):
KEV catalog status/as-of date (if available):
SBOM format/version/subject digest and signature:
Registry/repository/index digest/child digest/platform:
Kubernetes cluster/version, namespace, controller:
Pod UIDs, container IDs, node/CRI/kernel version:
Deployment and ingress/NetworkPolicy evidence:
Effective Pod privileges and SA/cloud IAM roles:
Reachability source/test and limitations:
Data criticality and potential blast radius:
Compensating controls with enforcement tests:
Decision/owner/approver/due date:
Fix commit, image digest and test result:
Closure readback and residual risk:
```

### 28.2. Do Not Overcollect Secrets

Log RBAC permissions, Secret **names**/resource references, Pod SA identity, and audit results; do not dump Secret values, env vars, or Kubernetes ServiceAccount tokens. If packet captures/memory dumps must be retained during an incident, apply separate IR/legal storage controls, encryption, access approvals, chain of custody, and retention.

### 28.3. Source Trust and Integrity

- Scanner outputs have digests/checksums and timestamps.
- SBOMs/signatures/attestations are verified against trusted signer/provenance policies.
- VEX author identity and subject are trusted.
- Advisory/KEV/EPSS snapshots store source and date.
- Live container manifest/controller state is extracted at the exact time.
- Evidence links are access-controlled, never placed in public buckets.
- If screenshots or JSON exports contain sensitive metadata, sanitize before sharing.
- Changes to assessment records have audited actors/reviewers.

### 28.4. "Not Found" Is a Tool Limitation, Not a Default Safe State

A scanner lacking language/architecture support or failing on distroless images does not prove the image is vulnerability-free. Document unsupported packages/platforms and supplement with SBOM/source scanning or vendor advisory reviews.

## 29. Communicating Findings to Developers, SREs, and Leadership

### 29.1. Technical Report per Finding

```text
Title: [CVE-ID] affected component in [service/environment]
Priority: High (deployment-specific assessment, not only CVSS)
Owner:
Affected exact artifact digest/platform:
Affected package PURL, distro version and vendor advisory:
Current deployment: cluster / namespace / controller / Pod UIDs:
Public/internal/input reachability and evidence:
Required attacker preconditions:
Effective Pod privileges, SA/cloud IAM and network reach:
CVSS vector/source, EPSS/KEV snapshot as of UTC:
Expected confidentiality/integrity/availability impact:
Uncertainty / telemetry or reachability gaps:
Immediate mitigation with positive/negative tests:
Permanent fix and compatibility risks:
Patch/rollout owner, deadline and approval:
Evidence for closure and residual risk:
```

### 29.2. Executive Summary Without Stuffing CVE Counts

A brief message to leadership should state:
- How many **affected production workloads** exist on critical assets, not just scanner CVE rows.
- Verified/credible attack paths and data/service impacts.
- Whether KEV/active exploitation or incident evidence exists.
- Actions underway, deadlines, owners, and business impact.
- Largest unknowns (node/kernel, identity, scan coverage).
- Actually enforced mitigations and residual risks.
- Whether business continuity/customer communication/legal escalation is required.

### 29.3. Two Ways to Write It

Avoid:
> "We have 120 critical CVEs; the entire cluster could be hacked."

Prefer:
> "The scanner reported 120 high-severity findings, and we have currently confirmed 8 affected production workload digests; 2 have public ingress to vulnerable paths, and 1 involves a privileged node agent. Sandbox-verified mitigations are applied and patches are scheduled with owners; 3 findings still lack reachability evidence, so exploitability is not yet concluded."

These numbers are **synthetic examples**, not reflective of any real environment.

### 29.4. Do Not Disclose Exploit Paths When Reporting Broadly

Share CVE/advisory IDs, high-level affected scope, test results, and permissions/controls on a need-to-know basis. Do not post raw exploit commands, internal IPs + secret paths, token values, or payloads in broadly accessible tickets.

## 30. Distinguishing Vulnerability Remediation from Incident Response

### 30.1. When Exploitation Signs Appear

A finding becomes an incident candidate when there is:
- Unauthorized API/data access.
- Unexpected process/executable/network activity consistent with the vulnerability path.
- Compromised cloud/ServiceAccount/registry credentials.
- Node/runtime agent tampering.
- Anomalous sensitive data access.
- An actor leveraging an exposed endpoint with real business impact.
- Image signer/provenance/registry manipulation.

**Exploit reproduction is not required** to initiate containment when operational evidence suffices.

### 30.2. Triage Diagram

```mermaid
flowchart TD
    FIND["Vulnerability finding + deployment context"] --> BEH{"Signs of active unauthorized behavior?"}
    BEH -->|"No/unknown"| RISK["Prioritize patch and mitigate; monitor"]
    BEH -->|"Yes"| INCIDENT["Open incident, preserve UTC evidence"]
    INCIDENT --> SCOPE["Pods, node, SA, IAM, data and other tenants"]
    SCOPE --> TYPE{"Which boundary potentially affected?"}
    TYPE -->|"App process/Pod"| POD["Scoped Pod/identity/network containment"]
    TYPE -->|"Node/kernel/CRI"| NODE["Platform-led node containment and forensic"]
    TYPE -->|"Cloud/CI/registry"| CLOUD["Revoke scoped principals and artifacts"]
    POD --> REC["Rebuild, rotate, recover and regression-test"]
    NODE --> REC
    CLOUD --> REC
    RISK --> REC
    REC --> CLOSE["Verify digest/runtime and re-evaluate risk"]
```

### 30.3. Proper Scoping Rules

- Preserve Pod UID, imageID/digest, node identity, event timeline, and process/cloud audits.
- Revoke relevant credentials under IR authority; do not blindly rotate an entire account.
- Quarantine Pod/namespace/node based on evidence and blast radius; avoid destroying evidence.
- Verify whether API requests succeeded or were denied.
- Never assume compromised Pod = compromised host kernel.
- Never assume registry signature PASS = safe artifact.
- If host/control-plane compromise is credible, expand investigation scope with the owner.
- Patch the underlying root cause and verify runtime/identity/network state post-recovery.

### 30.4. Post-Incident Feedback into the Vulnerability Program

Update:
- Asset threat models and data classifications.
- Exploitability/reachability evidence and severity calibration.
- Scanner rules, false positives, and VEX statuses.
- Network/RBAC/admission guardrails.
- Runtime detection rules and sensor coverage.
- Patch SLAs/escalation and exception policies.
- CI provenance, signing, registry, and release processes.
- Regression tests and documentation runbooks.

### 30.5. Do Not Use Labs as Production Penetration Tests

The following eight labs use synthetic findings and config readbacks—do **not** attempt exploits, port scans, privilege escalation, or disabling policies. Evaluating evidence and negative-testing controls in an authorized sandbox is sufficient to practice the decision-making workflow.

## 31. Lab 1 — Verifying Scanner Findings Against the Exact Running Artifact and Pod

### 31.1. Objective

From a simulated finding, accurately identify the package/version/distro, image digest/platform, and scope of deployed workloads. **Never** treat a tag scan result as production proof. This lab runs offline; optional commands are read-only inside an authorized sandbox namespace.

### 31.2. Synthetic Dataset

```yaml
# Input fixture, not a Kubernetes manifest.
scanner:
  tool: "example-scanner"
  database_snapshot_utc: "2026-12-14T00:00:00Z"
  target: "registry.example.invalid/apps/catalog:stable"
  advisory: "CVE-LAB-001"
  package: "example-compression-lib"
  detected_version: "1.4.2"
  distro: "debian-example"
  severity_label: "HIGH"
release_catalog:
  release_A:
    index_digest: "sha256:<INDEX_A>"
    amd64_child: "sha256:<AMD64_A>"
    arm64_child: "sha256:<ARM64_A>"
    approved: true
  release_B:
    index_digest: "sha256:<INDEX_B>"
    amd64_child: "sha256:<AMD64_B>"
    arm64_child: "sha256:<ARM64_B>"
    approved: false
workloads:
  - pod_uid: "P-101"
    platform: "linux/amd64"
    requested_index: "sha256:<INDEX_A>"
    actual_child: "sha256:<AMD64_A>"
  - pod_uid: "P-102"
    platform: "linux/arm64"
    requested_index: "sha256:<INDEX_A>"
    actual_child: "sha256:<ARM64_A>"
  - pod_uid: "P-103"
    platform: "linux/amd64"
    requested_index: "sha256:<INDEX_B>"
    actual_child: "sha256:<AMD64_B>"
```

Note: `CVE-LAB-001` and all digests in this fixture are **not real CVEs or digests**.

### 31.3. Solution Steps

1. Identify that the scanner scanned a tag, not an exact digest. Record an **identity gap**.
2. Request scan metadata for `INDEX_A` and both architecture child manifests.
3. Reconcile package PURL/full distro revision rather than just name/version.
4. Identify that Pods P-101 and P-102 run approved release A on different platforms.
5. Identify that P-103 runs unapproved release B; open an independent **release compliance finding**.
6. Check whether advisory affected ranges differ between amd64 and arm64.
7. Do not conclude P-101/P-102 are affected until per-platform scans or SBOMs exist.
8. Create an evidence request to the release catalog/registry and scanner owners.

### 31.4. Optional Read-Only Checks in an Authorized Sandbox

```bash
kubectl config current-context
kubectl -n security-lab get pods -o wide
kubectl -n security-lab get pod <POD_NAME> \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'
kubectl -n security-lab get pod <POD_NAME> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
```

If permissions are unavailable, use the fixture. Do not run `kubectl exec` or read Secrets to obtain package inventory. CRI `imageID` may represent config/manifest/child identities differently; mapping requires runtime/platform documentation rather than blind string comparison.

### 31.5. Expected Decision

| Pod | Artifact Evidence | Vulnerability Status |
|---|---|---|
| P-101 | Release A amd64 child | **Under investigation:** needs matched advisory/package scan |
| P-102 | Release A arm64 child | **Under investigation:** verify platform separately |
| P-103 | Unapproved B | **Release compliance FAIL**; vulnerability status still inconclusive |
| Scan tag stable | Mutable identity | **Insufficient proof** of affected production |

### 31.6. Submission

```text
Input scanner finding and UTC:
Exact repo/index/child digests:
Platforms and Pod UIDs:
SBOM source/package PURL/distro revision:
Matching advisory/fixed revision:
Known evidence:
Unknown evidence:
Affected production scope:
Related release compliance finding:
Owner and next action:
```

**Passing criteria:** distinguish tag scans from digests, indexes from children, and vulnerability assessment from release compliance; never close or escalate solely by severity label before matching the artifact.

## 32. Lab 2 — CVSS, EPSS, KEV, and Asset Impact: Justified Prioritization

### 32.1. Simulated Dataset

All IDs, EPSS/KEV values, exposure, scores, and details below are **synthetic for practicing methodology**, and do not represent real CVE data.

| Finding | CVSS Base (fake) | EPSS (fake) | KEV (fake) | Deployment | Impact |
|---|---:|---:|---|---|---|
| F-A | 9.8 (v3.1) | 0.05 | No | Build-only compiler in isolated CI, scoped push token | Medium |
| F-B | 7.5 (v3.1) | 0.88 | Yes | Public API, unauthenticated path to library | High customer data |
| F-C | 8.1 (v3.1) | 0.12 | No | Internal worker, egress denied, unknown dynamic plugin path | Medium/unknown |
| F-D | 6.5 (v3.1) | 0.69 | Yes | Privileged node agent on shared nodes | Very high node |
| F-E | 9.0 (v4.0) | 0.03 | No | Distro-fixed revision verified, scanner matched upstream version | Not affected by vendor proof |
| F-F | Unknown | Unknown | Unknown | Controller with cluster-admin, package confirmed affected | Critical potential |

### 32.2. Tasks

1. Do not rank F-A highest solely for Base CVSS 9.8; evaluate CI attack paths/credentials.
2. F-B has a reachable hard gate + KEV + customer impact: **Emergency triage**.
3. F-D has KEV + privileged agent/node blast radius: **Emergency/high** per policy.
4. F-C has an unknown dynamic plugin path: **Investigate high/medium** with owner and deadline.
5. F-E has an exact vendor-fixed revision: **Close scoped false positive** with proof; update scanner DB.
6. F-F has high control-plane authority: **Urgent context assessment** immediately despite missing scores.
7. Compare F-B v3.1 with F-E v4.0 by version/vector rather than subtracting `9.0 - 7.5` as risk math.
8. Record the as-of date for KEV and EPSS; even if live sources differ from the fixture, **the fixture remains the exercise**—do not look up and alter the synthetic data.

### 32.3. Expected Ordering

There is no "single universal numerical order" for every policy. A sound working order:
- **Immediate escalation:** F-B, F-D, F-F (for different reasons).
- **Bounded investigation:** F-C.
- **CI-scope review:** F-A.
- **Scoped closure:** F-E after evidence.

Providing **rationale and owner** is the primary criterion; do not conflate accepted risk with a scanner false positive.

### 32.4. Risk Decision Record

```text
Finding:
Affected product/digest/platform:
Deployment reachability:
Threat intel sources/as-of:
CVSS version and vector:
Asset/data impact:
Pod/node/IAM blast radius:
Hard gate triggered?:
Priority:
Immediate mitigation:
Patch owner and due date:
Unknowns:
Reviewer:
```

### 32.5. Passing Criteria

Every finding has an evidence-based disposition, the hard-gate cases are escalated, F-E is closed only with backport proof, and CVSS×EPSS is never used as a probability calculation.

## 33. Lab 3 — Mapping an Attack Path for an Upload Parser Without Exploits

### 33.1. Objective

Turn a parser library finding into a **conditional attack path**, distinguishing feature reachability from blast radius. Send no exploit payloads; rely on source/config review and benign requests.

### 33.2. Synthetic Architecture

```text
External user
  → HTTPS Gateway
  → Service catalog-api:8080
  → POST /v1/upload
  → auth middleware
  → parseUpload()
  → example-parser 2.4.x (CVE-LAB-002, imaginary)

Deployment:
  image pinned by digest
  Pod runs UID 10001, drop ALL capabilities
  ServiceAccount token automount false
  DB credential read-only to catalog data
  Egress policy allows only DB and approved telemetry

Config:
  enableLegacyDecode = true (staging)
  enableLegacyDecode = false (production; evidence unknown)
```

### 33.3. Edge Evidence Table

| Edge | Required Evidence | PASS/FAIL/UNKNOWN |
|---|---|---|
| Internet → Gateway → Service | Live Ingress/Gateway/Service config | |
| User → upload endpoint | Auth requirements and benign HTTP route test | |
| Endpoint → parser function | Source/call graph and safe unit test | |
| Parser → legacy feature | Effective config/feature flag | |
| Process → Kubernetes API | Token mount/RBAC/alternate creds | |
| Process → DB | DB role grants and data classification | |
| Process → Internet | NetworkPolicy/CNI/egress route | |
| Process → host | Capabilities/seccomp/kernel/node patch status | |

### 33.4. Tasks

1. Point out that staging vs. production config can differ.
2. Do not treat `enableLegacyDecode=false` in Git as proof if live config is unverified.
3. If auth is required, the attacker model must consider credentialed threats and compromised users.
4. If token automount is false, check whether the Pod still has alternate credentials/cloud IAM.
5. If egress denies the Internet, check whether an attacker can still read/modify the DB via app credentials.
6. If the parser is present but no active path is proven, record `under_investigation`, not `not_affected`.
7. Identify which controls reduce exploitability (feature off, auth, route block) and which reduce impact (RBAC, DB least privilege).
8. Write positive/negative tests with **benign inputs** to prove routing/feature/authorization.
9. Record unknowns and owners when runtime evidence is absent.
10. Schedule a timeboxed patch/mitigation even when the production feature is disabled, per policy.

### 33.5. Safe Test Fixtures

```yaml
tests:
  - name: "known valid file upload through approved authenticated endpoint"
    input: "benign small document from lab"
    expected: "200 or documented success"
  - name: "anonymous upload blocked by auth"
    input: "same benign small document without login"
    expected: "401/403 according to app"
  - name: "legacy mode disabled in production config"
    input: "configuration snapshot / approved read-only flag"
    expected: "false with provenance"
  - name: "unapproved network destination blocked"
    input: "pre-recorded CNI policy test using harmless dummy target"
    expected: "DENY with positive control to approved endpoint"
```

Do not send inputs reproducing the CVE, and do not turn the lab into a penetration test. Auth 401/403 in the fixture is illustrative, while real implementations may return different codes; tests must follow the API contract.

### 33.6. Passing Criteria

The attack graph captures conditions, proof, and unknowns; distinguishes process compromise from host compromise; and includes at least two positive/negative control pairs.

## 34. Lab 4 — Evaluating the Same CVE Under Three Pod Security Contexts

### 34.1. Objective

Demonstrate that the same hypothetical library RCE has **different consequences** depending on securityContext, ServiceAccount, host exposure, and runtime/node. This exercise only reviews YAML snippets; do not create real privileged Pods.

### 34.2. Pod A: Restricted Context

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-review-a
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/api@sha256:<DIGEST_A>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 100m, memory: 128Mi}
        limits: {cpu: 500m, memory: 512Mi}
```

### 34.3. Pod B: Broad Identity (Review Only)

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: risk-review-b
  namespace: security-lab
spec:
  serviceAccountName: broad-service-account
  containers:
    - name: app
      image: registry.example.invalid/lab/api@sha256:<DIGEST_B>
```

Kubernetes defaults and actual RBAC/SA permissions are unconfirmed, so do not claim Pod B is cluster-admin from the ServiceAccount name alone. Add a simulated permission table: `broad-service-account` has `list/get secrets` in two namespaces and cloud object write access.

### 34.4. Pod C: Privileged Host Exposure (Do Not Deploy)

```yaml
# DANGEROUS CONFIG — tabletop only. NEVER apply to a shared lab/prod cluster.
apiVersion: v1
kind: Pod
metadata:
  name: prohibited-review-c
  namespace: security-lab
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.example.invalid/lab/api@sha256:<DIGEST_C>
      securityContext:
        privileged: true
      volumeMounts:
        - name: host
          mountPath: /host
  volumes:
    - name: host
      hostPath:
        path: /
```

### 34.5. Expected Risk Comparison

| Factor | Pod A | Pod B | Pod C |
|---|---|---|---|
| Shared host kernel | Yes | Yes | Yes |
| App process non-root | Explicit | Unknown | Privileged |
| SA token | Not auto-mounted | May be mounted | Default behavior unless overridden |
| RBAC blast radius | Low only if no alternate identities | High by fixture assumption | Depends on SA, but host access severe |
| Host filesystem access | No hostPath | Unknown | Very high |
| Capabilities | Drop all | Defaults vary | Privileged bypasses many guards |
| Priority for same app RCE | High if public/input | Higher if broad IAM/data | Highest host/node potential |

### 34.6. Tasks

1. Separate **likelihood to exploit vulnerable function** from **impact after exploitation**.
2. Establish that A is not guaranteed "safe" if a public reachable parser/data path exists.
3. Identify that B has a cloud/API attack path without needing kernel escape.
4. Identify that C has severe host exposure; never create this Pod for testing.
5. For a node kernel CVE, list the node version/patch/pool evidence to check.
6. Propose patching, removing privileges/hostPath, splitting SAs, NetworkPolicy, and admission protections.
7. Document unknown fields in B instead of inferring from the ServiceAccount name.
8. Write 3 negative fixtures for PSA/admission to reject C/downgrades (offline unit tests).
9. Propose process/egress/K8s audit monitoring after mitigation.
10. State business impact/rollback plans when replacing the agent or image.

### 34.7. Passing Criteria

Distinguish vulnerability presence from exploit impact, compare all three contexts accurately, and recognize that Pod security controls only reduce blast radius rather than replacing patches.

## 35. Lab 5 — NetworkPolicy and IAM: Proving Mitigation, Not Just Reading YAML

### 35.1. Objective

Verify that a specific network/API attack path is blocked without sending exploit payloads or accessing real resources. Use offline fixtures/policy-as-code tests; on a sandbox cluster, perform read-only checks only if authorized.

### 35.2. Simulated Architecture

```text
namespace: security-lab
Pod: checkout-api, ServiceAccount checkout-runtime
Allowed:
  checkout-api -> checkout-db:5432
  checkout-api -> approved cluster DNS
Denied:
  checkout-api -> namespace finance-admin services
  checkout-api -> arbitrary external endpoint
  checkout-runtime -> list Secrets in other namespaces
  checkout-runtime -> create privileged Jobs

Candidate vulnerability:
  app parser RCE may allow code execution as checkout process.
Goal:
  reduce post-exploitation network and API blast radius.
```

### 35.3. NetworkPolicy Review Fixture

```yaml
# REVIEW-ONLY; validate with platform CNI and service labels before any apply.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-egress-allow-approved
  namespace: security-lab
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes: ["Egress"]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: checkout-db
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Critical limitations:** This policy is illustrative only. DNS labels/namespaces/node-local DNS may differ; many CNIs/platforms have specific DNS IPs/routing. A `podSelector` in an egress peer without `namespaceSelector` selects **Pods in the same namespace**; in the DNS peer, `namespaceSelector` and `podSelector` inside the same array item are **ANDed** per Kubernetes API semantics. NetworkPolicies are **additive allow rules**: another policy permitting broad egress can invalidate an assumed deny. NetworkPolicy does not block traffic between containers in the same Pod over localhost, nor does it replace network/service authentication or cloud IAM.

### 35.4. Policy/Test Matrix

| Test | Expected | Evidence |
|---|---|---|
| checkout Pod → approved DB Pod | ALLOW | Selector/service inventory and positive dummy connectivity |
| checkout Pod → approved DNS | ALLOW | Resolver identity + harmless lookup in sandbox |
| checkout Pod → finance-admin Pod | DENY if no other allow rule exists | Effective policies/CNI negative fixture |
| checkout Pod → arbitrary external dummy | DENY if egress properly isolated | CNI decision logs/authorized test |
| checkout-runtime → `get` permitted ConfigMap | ALLOW if required | RBAC policy review |
| checkout-runtime → `list secrets` | DENY | RBAC policy test |
| checkout-runtime → create privileged Pod | DENY | RBAC + PSA/admission |
| Same Pod sidecar → localhost app | Usually reachable in shared Pod netns | Do not claim NetworkPolicy denies this |
| Node-local service path | Platform-specific | Requires CNI/cloud/host validation |

### 35.5. Read-Only Commands Depending on Sandbox Permissions

```bash
kubectl config current-context
kubectl -n security-lab get networkpolicies
kubectl -n security-lab get service checkout-db -o wide
kubectl -n security-lab get pods -l app=checkout-api -o wide
kubectl -n security-lab auth can-i list secrets
kubectl -n security-lab auth can-i create pods
```

`auth can-i` uses the current user identity and does **not** automatically verify the `checkout-runtime` SA; ask the platform owner to verify effective RBAC. Never use `kubectl run`/`exec` to "probe" other tenants, and never hit real forbidden destinations.

### 35.6. Evidence and Conclusion

If a network policy manifest exists but you do not know whether the CNI enforces it or whether broader policies exist, conclude **mitigation configured, enforcement UNKNOWN**, and do not lower priority. Once the owner provides effective policies plus positive/negative tests on dummy services and identity scope, record **verified mitigation for exact path** with an expiry/retest after changes.

### 35.7. Passing Criteria

Accurately explain NetworkPolicy additive semantics, DNS specifics, SA vs. current identity, and at least one path network deny does not protect (mounted secrets/local Pod/alternate cloud API).

## 36. Lab 6 — Distro Backports, VEX, and Scope-Aware False Positives

### 36.1. Objective

Distinguish a vulnerable upstream version, a distro package with a backported fix, a package in the builder, a VEX claim, and actual runtime impact. Do not download unknown packages or run exploits.

### 36.2. Synthetic Data

```text
Advisory: CVE-LAB-003 (fictional)
Upstream project "libproto":
  affected: 1.8.0 through 1.8.7
  fixed upstream: 1.8.8

Distro ExampleOS 12:
  package 1.8.5-2+ex12u1: affected
  package 1.8.5-2+ex12u4: vendor backported fix
  both report upstream 1.8.5

Images:
  Image A: libproto 1.8.5-2+ex12u1, amd64, runtime
  Image B: libproto 1.8.5-2+ex12u4, amd64, runtime
  Image C: libproto 1.8.5-2+ex12u1 in builder only
  Image D: custom static binary, package scanner sees no libproto
  Image E: library present but optional feature disabled

VEX claims:
  VEX-1: "Image B fixed", signed by trusted vendor, subject B digest
  VEX-2: "Image E not_affected", no evidence of effective feature flag
  VEX-3: "Image A not_affected", unsigned, no justification
```

This is entirely synthetic data; do not infer advisories for any real-world distro.

### 36.3. Classification

| Item | Assessment | Next Evidence |
|---|---|---|
| Image A | Affected runtime package per fixture | Patch/update/rebuild/verify |
| Image B | Fixed by distro backport per vendor fixture | Full release revision + trusted advisory |
| Image C | Build-time affected; separate runtime scope | CI builder threat review |
| Image D | Unknown: scanner found no package | Binary SBOM/source/static linking inventory |
| Image E | Present, reachability unknown | Feature/config/runtime evidence |
| VEX-1 | Potentially trusted fixed statement | Verify signature, subject digest, advisory |
| VEX-2 | Insufficient to waive | Request evidence and TTL |
| VEX-3 | Untrusted unsupported assertion | Do not suppress finding |

### 36.4. Questions to Answer

1. Why is upstream `1.8.5` insufficient to conclude Image B is vulnerable?
2. Why does a fixed distro revision require the exact OS release and architecture?
3. Can you copy a VEX from digest B to digest A?
4. When VEX E states the feature is disabled but the production flag is unverified, what is the status? `under_investigation`.
5. When a scanner finds no package in a static binary, can you declare it CVE-clean?
6. If builder image C holds production signing privileges, what priority does a build-only CVE carry?
7. If the source advisory updates its fixed range, what must be rechecked for exceptions/closures?
8. If Image B is rebuilt into digest B2 with the same revision, which evidence must be regenerated?
9. If an image tag moves from A to B while a Deployment Pod still runs digest A, is production patched?
10. Can VEX completely replace a patching policy? No; it depends on scope/trust/expiry.

### 36.5. VEX Review Record

```text
VEX format/version:
Trusted author/signature:
CVE/advisory source:
Exact artifact subject digest/platform:
Component PURL/full release:
Status:
Justification/evidence links:
Feature/runtime assumptions:
As-of date and expiry/review trigger:
Reviewer and disposition:
```

### 36.6. Passing Criteria

Correctly classify A–E and VEX-1..3, understand distro backports/full revisions, and never waive a finding using an unsigned claim or one missing an artifact subject.

## 37. Lab 7 — Patch/Rebuild/Canary and Proving Production Is Fixed

### 37.1. Objective

Build an evidence chain from the fix commit to the **actual runtime digest**, without marking work complete solely because a PR merged or CI PASSED. This is a tabletop or sandbox read-only exercise; do not apply changes to production.

### 37.2. Synthetic Release Sequence

```text
09:00 Scan image A@sha256:<OLD_DIGEST>, detects CVE-LAB-004.
09:15 Developer updates dependency to vendor-fixed revision.
09:45 CI builds image B@sha256:<NEW_DIGEST>.
10:00 SBOM and distro-aware scan B PASS.
10:05 Signature/provenance issued for exact B digest.
10:10 B promoted to destination registry and destination digest verified.
10:20 Canary Deployment requests B digest in sandbox.
10:25 Safe unit/integration/NetworkPolicy/RBAC tests PASS.
11:00 Production controller manifest updated to B digest.
11:05 8 Pods on amd64 use B child manifest.
11:10 2 Pods on arm64 still use OLD release A.
11:15 Dashboard says "rollout complete" due to incorrect label selector.
```

### 37.3. Tasks

1. Does fixing the CVE in source at 09:15 mean production is fixed? No.
2. Is the CI scan PASS at 10:00 sufficient? Not yet; runtime deployment proof is required.
3. Can digest B change during promotion due to manifest rewriting? Yes; verify the exact destination subject.
4. What are canary positive tests? API functionality, dependencies, schema/backward compatibility.
5. What are canary negative tests? Unapproved images, excessive RBAC, forbidden dummy egress, disabled vulnerable path.
6. At 11:15, can the finding be closed? **No**, two arm64 Pods still run A.
7. Which evidence is rendered untrustworthy by a dashboard reporting rollout complete due to a bad label selector? The dashboard summary; per-Pod inventory is required.
8. If B was only scanned for amd64, is arm64 proven fixed? No.
9. If Image B is properly signed while a node kernel CVE remains, does B resolve the kernel issue? No.
10. If the patch raises error rates, is rolling back to A (which contains a KEV) appropriate? Requires an emergency risk decision and alternative mitigations; never roll back by tag by default.

### 37.4. Optional Read-Only Sandbox Checks

```bash
kubectl config current-context
kubectl -n security-lab get deploy catalog-api -o wide
kubectl -n security-lab get replicaset -l app=catalog-api
kubectl -n security-lab get pods -l app=catalog-api -o wide
kubectl -n security-lab get pod <POD_NAME> \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
```

If CI/digest tools are unavailable, use the release catalog fixtures. Never create workloads just to run scanners or debug.

### 37.5. Expected Decision Matrix

| Gate | Expected |
|---|---|
| Vendor fixed revision verified | PASS |
| New image SBOM/scan per-platform | PASS if full coverage exists |
| Signature/provenance subject matches new digest | PASS |
| Destination registry digest verified | PASS |
| Canary safe functionality and policy tests | PASS |
| Live amd64 Pods B | PASS |
| Live arm64 Pods A | **FAIL** |
| Incident/rollout dashboard agrees with actual state | **FAIL** |
| Production vulnerability closure | **BLOCKED** |
| Next action | Remediate arm64, re-evaluate results, rerun full readback |

### 37.6. Passing Criteria

Never close a finding while a subset of production Pods still runs an affected digest; reconcile multi-arch index/child manifests with actual Pod state, and assign a remediation owner for arm64.

## 38. Lab 8 — End-to-End Tabletop: KEV Signal, Runtime Anomaly, and Response Path

### 38.1. Simulated Scenario

```text
Day 1, 08:00Z:
  Scanner reports CVE-LAB-005 on external image API.

Day 1, 08:10Z:
  Simulated KEV snapshot includes CVE-LAB-005.
  EPSS rises in the synthetic training feed.

Day 1, 08:15Z:
  Asset owner confirms public endpoint reaches vulnerable path.
  Deployment uses shared ServiceAccount with read access to business data.

Day 1, 08:22Z:
  Runtime sensor reports unexpected child process in one Pod.
  CNI flow log shows new outbound destination.
  No proof yet that CVE caused these events.

Day 1, 08:30Z:
  SOC confirms unauthorized use of ServiceAccount token
  in Kubernetes API audit from same Pod identity.

Day 1, 08:40Z:
  Incident commander approves scoped containment.
  Service owner requires API availability during remediation.

Day 1, 09:00Z:
  Patched image B available; canary passes.
  Production still contains some Pods with image A.
```

All IDs, intelligence, and events are synthetic; **do not run PoCs** or recreate anomalous processes on a real cluster.

### 38.2. Classification Tasks

1. At 08:00, there is a vulnerability finding, but no confirmed exploit yet.
2. At 08:10, an active exploitation signal from KEV (in the fixture) increases priority; it does not prove the asset was attacked.
3. At 08:15, public reachability + broad SA create a large blast radius; hard-gate escalation.
4. At 08:22, runtime anomalies justify opening an incident investigation; do not yet assign the CVE as root cause.
5. At 08:30, API audit confirmed unauthorized token use; scope identity compromise per evidence.
6. At 08:40, what containment is narrow? Revoke scoped SA credentials/deny exact routes/limit the affected Pod per IR plan while checking business impact.
7. At 09:00, production is not yet fully fixed while A still runs.
8. Scan affected node kernels/CRI or host? Only if advisories/indicators relate; do not assume host compromise automatically.
9. Which logs/Pod UID/imageID/cloud IAM audits must be preserved before any destructive rollout?
10. When can the incident and finding be closed? When recovery evidence, corrected grants, full deployment readback, and no remaining unauthorized access are verified per IR policy.

### 38.3. Threat Chain

```mermaid
flowchart TD
    SCAN["CVE finding on digest A"] --> KEV["Threat intel priority increases"]
    KEV --> REACH["Public vulnerable route + broad SA"]
    REACH --> ALERT["Runtime process/egress anomaly"]
    ALERT --> AUDIT{"Unauthorized API action confirmed?"}
    AUDIT -->|"Not yet"| INVEST["Preserve evidence, investigate, monitor"]
    AUDIT -->|"Yes"| IR["Open incident + scoped containment"]
    INVEST --> IR
    IR --> FIX["Patch library, restrict SA/egress"]
    FIX --> ROLL["Canary and phased production rollout by digest B"]
    ROLL --> CHECK{"Every Pod/node/platform verified?"}
    CHECK -->|"No"| MORE["Continue remediation, no premature closure"]
    CHECK -->|"Yes"| CLOSE["Review/close with tests and residual risks"]
    MORE --> CHECK
```

The diagram shows a branch escalating from investigation to IR based on risk; in practice, if evidence is insufficient and impact is low, triage may continue—not every anomaly produces a confirmed incident.

### 38.4. Joint Incident/Vulnerability Report

```text
Assessment/incident IDs:
UTC timeline and intelligence as-of dates:
CVE/advisory/affected component + image digest:
CVSS vector/source, EPSS/KEV snapshot:
Public route/code/input reachability evidence:
Actual Pod UIDs, node, ServiceAccount and cloud identity:
Confirmed actions vs suspected behaviors vs unknowns:
Data/tenant/control-plane blast radius:
Evidence preservation and privacy controls:
Scoped containment, approver, impact, rollback:
Fix commit, new signed digest and per-platform scan:
Canary positive/negative tests:
Production all-replica/imageID readback:
SA/RBAC/network remediation evidence:
Open risk items, owners and due dates:
Closure approver:
```

### 38.5. Grading Matrix

| Check | Expected |
|---|---|
| Does not equate KEV listing with confirmed compromise | PASS |
| Sufficient evidence for public route/code path | PASS |
| Identifies SA permissions affecting blast radius | PASS |
| Does not automatically assign CVE as root cause of runtime event | PASS |
| Unauthorized action in audit recorded as confirmed | PASS |
| Containment is scoped and preserves evidence | PASS |
| Canary passed does not equal production patched | PASS |
| Finding not CLOSED while old digest remains on any Pod | PASS |
| Includes both positive and negative control tests | PASS |
| Protects Secrets/customer data in reports | PASS |

### 38.6. Passing Criteria

The report integrates vulnerability assessment and incident response without speculation; establishes an evidence chain from CVE → runtime context → IAM impact → remediation and production readback; and lists at least three unknowns with assigned owners.

## 39. Deployment-Context Vulnerability Assessment Checklist

### 39.1. Identification and Scope

- [ ] Finding includes CVE/advisory ID, source, updated date, and scanner DB version.
- [ ] Checked for rejected/modified CVEs and vendor affected/fixed ranges.
- [ ] Component has PURL/full distro epoch-release-revision, OS, and architecture.
- [ ] Distinguished upstream version from distro version with backported fix.
- [ ] Distinguished build-stage, final image, host/kernel, control plane, and runtime downloads.
- [ ] SBOM/scan bound to exact digest, not just a mutable tag.
- [ ] OCI image index and child manifests verified per platform.
- [ ] Inventory exists for static/vendored dependencies where scanners have limitations.
- [ ] App, init, sidecar, and ephemeral images scanned if in scope.
- [ ] Node OS/CRI/CNI/CSI/VMM/managed control-plane findings classified separately.
- [ ] Source commit, CI provenance, image signer, and release approval verified.
- [ ] Registry promotion reconciled against destination digest after copy/rewrite.
- [ ] Mapped registry → controller → Pod UID → imageID → node with UTC snapshot.
- [ ] Never treated current tag as proof all running Pods are patched.

### 39.2. Reachability and Exploit Preconditions

- [ ] Is the vulnerable function loaded/called in the workload?
- [ ] Reviewed dynamic imports/plugins/reflection/optional tools and maintenance commands.
- [ ] Can untrusted input reach the vulnerable path via HTTP, queue, file, API, or webhook?
- [ ] Is there proof of the **effective** feature/config flag in production?
- [ ] Reconciled live Ingress/Gateway/Service routes and auth.
- [ ] Confirmed enforcement proof for NetworkPolicy/CNI/cloud SG/mesh/egress.
- [ ] Checked for alternate routes via internal identities, node-local services, or queue producers.
- [ ] Source/static/dynamic reachability records version, coverage, and limitations.
- [ ] Never marked `not_affected` solely because a call graph/test missed the function.
- [ ] VEX status has exact subject digest, trusted author, justification, and expiry.
- [ ] Positive/negative tests use benign inputs, never PoCs in production.
- [ ] Unknown preconditions have an owner, due date, and appropriate risk mitigation.

### 39.3. Privileges, Data, and Blast Radius

- [ ] Checked effective UID/GID, capabilities, `allowPrivilegeEscalation`, seccomp, and LSM.
- [ ] Checked `privileged`, hostPID/Network/IPC, hostPath, and runtime sockets.
- [ ] Distinguished container RCE from host kernel/CRI/node compromise.
- [ ] Checked node/kernel/VMM versions and distro security patch status when relevant.
- [ ] ServiceAccount tokens, Kubernetes RBAC, and cloud workload IAM have narrow scope.
- [ ] Assessed Secrets, database roles, object storage, and KMS grants.
- [ ] Network egress/lateral paths have positive and negative control tests.
- [ ] Identified co-resident tenants, clusters, and data classification.
- [ ] Resource quotas/limits and availability impacts have evidence.
- [ ] Never treated a Kubernetes Namespace as automatic kernel/network/data isolation.
- [ ] Never treated a rootless/non-root container as a guest-kernel VM.
- [ ] Unknown privileges/identities explicitly recorded, never assumed denied.

### 39.4. Threat Intelligence and Prioritization

- [ ] Clear CVSS source/version/vector, not just severity label.
- [ ] EPSS score/percentile includes snapshot date; never treated as probability of host compromise.
- [ ] KEV membership/as-of date checked without fabricating CVE status.
- [ ] Exploit activity reports checked for vendor/config applicability and trusted sources.
- [ ] Hard gates exist for active exploitation, public reachability, and high blast radius.
- [ ] Asset/data criticality, business SLO, owners, and attacker preconditions confirmed.
- [ ] Never multiplied CVSS×EPSS×exposure into an "exact probability."
- [ ] Every risk priority has evidence, uncertainty, and business impact explanation.
- [ ] CI/build-stage vulnerabilities have separate builder/token risk assessments.
- [ ] Ticket has triage/remediation SLA, reviewer, owner, and due UTC.
- [ ] Overdue risks escalated, never downgraded in severity to meet KPIs.
- [ ] Incident indicators trigger IR handoff and evidence preservation.

### 39.5. Mitigation, VEX, and Exceptions

- [ ] Mitigation binds to a specific attack-path edge or privilege.
- [ ] WAF/auth/NetworkPolicy/feature flag has actual enforcement evidence.
- [ ] Positive controls preserve valid functionality and negative controls block unauthorized paths.
- [ ] Risk acceptance has business approver, security reviewer, scope, and expiry.
- [ ] Exception applies only to exact workload/namespace/digest/platform, never fleet-wide wildcards.
- [ ] VEX fixed/not_affected has trusted author, artifact subject, justification, and evidence.
- [ ] Never used scanner unsupported/missing data to grant waivers.
- [ ] Never disabled telemetry/admission or deployed privileged Pods to verify a CVE.
- [ ] Availability/DR and rollback risks of the mitigation reviewed.
- [ ] Exceptions re-evaluated when CVE intel, routes, IAM, or runtime change.

### 39.6. Fix, Deploy, and Proof of Completion

- [ ] Fixed at the right layer: app library, OS package, CI builder, node/kernel/CRI, or control plane.
- [ ] Vendor fixed revision including distro/architecture confirmed.
- [ ] CI build source protected; attestations and image digest recorded.
- [ ] SBOM/SCA/source scans re-run on final artifact/platforms.
- [ ] Signature/provenance with exact matching digest approved.
- [ ] Registry promotion preserved artifact evidence; destination digest verified.
- [ ] Canary app functionality, safe security regression, and policy checks PASS.
- [ ] Admission/RBAC/NetworkPolicy negative tests still DENY.
- [ ] Live production Pods, ReplicaSets, node platforms, and imageIDs read back.
- [ ] No affected image digests remain in approved scope, including init/sidecar/ephemeral.
- [ ] Node kernel patch has version/reboot/maintenance evidence, not substituted by an app scanner.
- [ ] Never closed a finding solely because a PR merged, CI PASSED, or a dashboard showed "rollout complete."
- [ ] Rollback to older digests carries CVE/KEV/revocation assessment.
- [ ] Telemetry remains healthy, and business SLO and incident evidence remain preserved.
- [ ] Closure records owner/reviewer/UTC/test references/residual risks.

### 39.7. Safety Rules for Labs and Reporting

- [ ] Never run PoCs/exploits, unauthorized scanners, crypto miners, or kernel escapes.
- [ ] Never create privileged/hostPath/debug Pods solely to prove exploitability.
- [ ] Optional commands are read-only inside the exact authorized cluster/namespace.
- [ ] `kubectl auth can-i` checks the current actor, not automatically the app ServiceAccount.
- [ ] `--dry-run=client` does not prove server admission.
- [ ] Never dump Secret values, ServiceAccount tokens, environment variables, or customer data.
- [ ] Evidence is sanitized, access-controlled, encrypted, and retained per policy.
- [ ] Sensor/permission gaps are recorded as UNKNOWN; never request cluster-admin just to finish a lab.
- [ ] All threat intel/scores include specific sources and as-of dates.
- [ ] Only declare fixed once the actual deployed artifact/runtime and tests are verified.

## 40. Common Misconceptions That Skew Vulnerability Assessment

| Misconception | Correct Understanding |
|---|---|
| "Scanner sees a CVE, so production is definitely exploitable." | A finding requires matching artifact/affected revision and real preconditions/attack paths. |
| "A CVE is proof an attacker is inside the system." | A vulnerability identifier is not incident evidence. |
| "CVSS 9.8 means 98% chance of being hacked." | CVSS is vector-based severity, not attack probability. |
| "EPSS 0.9 means 90% chance this Pod will be compromised." | EPSS models exploitation likelihood at the vulnerability/data level, not a specific Pod's probability. |
| "Not in KEV means no exploit exists." | KEV is a criteria-based catalog; absence does not prove non-exploitation. |
| "CVE in KEV proves my cluster was already attacked." | It is a threat activity signal; asset evidence must be investigated. |
| "CVSS v4.0 8.0 can be numerically compared directly with v3.1 7.9." | Versions/vectors/metric definitions differ; do not compare as the same measurement. |
| "Only CVSS score is needed to prioritize the backlog." | Exposure, reachable paths, IAM/data impact, KEV/EPSS, and active evidence are needed. |
| "Multiplying CVSS × EPSS gives real probability." | The two metrics mean different things; naive multiplication creates false precision. |
| "Package is installed, so the vulnerable function is definitely called." | Inventory ≠ code/input reachability. |
| "Tool found no call graph, so it is not_affected." | Dynamic imports, reflection, plugins, and coverage may be missing. |
| "App has no Ingress, so attackers cannot send input." | Queues, object stores, internal APIs, webhooks, or compromised producers can still carry input. |
| "NetworkPolicy in Git definitely blocks traffic." | Requires live policies, CNI enforcement, policy interactions, and tests. |
| "A TCP timeout proves NetworkPolicy denied it." | Target may be down; positive/negative controls with dummy targets are needed. |
| "Kubernetes Namespace automatically blocks cross-namespace networking." | Namespaces scope API objects; data-plane controls are separate. |
| "Non-root Pod cannot suffer RCE." | RCE can execute with non-root privileges and access granted data/credentials. |
| "Dropping ALL capabilities guarantees no kernel exploit." | It reduces privileges, yet processes still invoke permitted syscalls/shared kernel. |
| "Seccomp RuntimeDefault is a VM." | Seccomp filters syscalls; it does not create a guest kernel. |
| "Pod is sandboxed, so a ServiceAccount with cloud-admin is safe." | IAM/API access is a separate boundary; a VM does not block granted permissions. |
| "App image scanner can verify the host kernel is patched." | Kernel/CRI/VMM require separate node/host/vendor evidence. |
| "Node OS patch fixes library CVEs inside app images." | In-container libraries require image rebuild/redeploy or owner-specific fixes. |
| "Distroless images have no CVEs." | App binaries, linked libraries, and host kernel can still be vulnerable. |
| "A complete SBOM means the image has no vulnerabilities." | SBOM is inventory; it does not replace advisory matching/scans/exploitability analysis. |
| "Build-stage SBOM equals final runtime SBOM." | Multi-stage builds can alter packages; assess CI and runtime separately. |
| "Build-only CVEs are never risky." | CI builders can consume untrusted inputs and hold artifact push/sign rights. |
| "Scanning tag stable at build time suffices for deploying days later." | Tags are mutable; scan/approve the exact deployed digest. |
| "Scan linux/amd64 PASS means linux/arm64 PASS." | Platform packages/manifests differ; require per-platform scans and runtime mapping. |
| "OCI index digest and child digest always have the same value." | An index holds child descriptors; each manifest has its own digest. |
| "Returned imageID must strictly equal the PodSpec digest string." | CRI/config/child/index semantics may differ; map by platform/implementation. |
| "Container CPE did not match, so scanner must be wrong." | Require PURL/distro/package evidence; matching has limitations on both sides. |
| "Upstream version is lower than fixed, so distro must be affected." | Distributions may backport fixes in release revisions. |
| "Identical upstream version text means identical patch level." | Distro epoch/revision and vendor advisories determine fixed status. |
| "VEX not_affected is a permanent waiver." | VEX has scope, signer, justification, config assumptions, and expiry/review. |
| "VEX for image A applies to every image with the same tag." | VEX subject must match the exact artifact/product scope. |
| "Scanner unsupported means no vulnerabilities." | Scanner coverage gap requires supplemental source/SBOM/vendor review. |
| "No CVEs in image means no node kernel risk." | Shared host/kernel/runtime components sit outside the app image. |
| "Same CVE means all services share the same priority." | Exposure, data, IAM, and business impact vary by deployment. |
| "High CVSS Base must always be patched before lower-scoring findings." | KEV/exploit paths and blast radius can make lower-Base findings higher priority. |
| "A ServiceAccount name tells you how many permissions it has." | Must inspect Roles/RoleBindings, automount, cloud IAM, and API audits. |
| "`kubectl auth can-i` checks the Pod ServiceAccount's permissions automatically." | By default it checks the logged-in actor, not the app SA. |
| "Mounted token means the token was used." | Capability differs from behavior; requires audit and process evidence. |
| "WAF is a patch for a deserialization CVE." | WAF can be a limited mitigation; patching is still needed where appropriate. |
| "Closing public routes eliminates all untrusted input." | Queues, internal APIs, and object stores can still carry external-origin input. |
| "RCE in Pod automatically means node root is compromised." | App execution ≠ confirmed host/kernel compromise. |
| "A privileged node DaemonSet carries the same risk as a normal stateless API." | Host/kernel/tenant blast radius can be dramatically larger. |
| "Having RuntimeClassName Kata guarantees a VM guest exists." | Manifest is intent; requires CRI/VMM runtime evidence. |
| "A signed image is a CVE-free image." | Signatures verify signer/subject, not component safety. |
| "Image scanner PASS means code has no logic flaws." | Scanner coverage typically targets known vulnerabilities/dependencies. |
| "Fixing source code and merging PR means production is patched." | Must build/sign/deploy and reconcile actual Pods/digests. |
| "CI scan of new image PASS means all Pods run the new image." | Rollout may still have old replicas/architectures. |
| "Rollout complete dashboard guarantees imageID is right." | Dashboards/selectors can be wrong; verify per-Pod runtime state. |
| "Promoting to another registry never changes the digest." | Manifest/index rewriting can alter exact subjects and attestations. |
| "Testing one CPU architecture is enough." | Multi-arch images have differing OS packages and fixes. |
| "Canary function PASS proves security mitigation PASS." | Negative security tests and runtime state evidence are required. |
| "Negative test timing out means policy DENIED." | Timeout could also mean target down; positive controls are required. |
| "Client-side dry-run proves live Kubernetes admission." | No; server-side/authorized policy tests and live enforcement are required. |
| "PSA Restricted automatically checks signatures/SBOM/CVEs." | PSA checks Pod security fields; supply-chain admission is a separate control. |
| "NetworkPolicy denying external egress stops Pods from reading mounted Secrets." | Network filtering does not restrict local filesystem/env credentials. |
| "Without running a PoC you cannot assess exploitability." | Vendor advisories, code/config, benign reachability, and enforcement tests suffice for many triage decisions. |
| "An exception for image A applies to all new digests." | Scoped by subject/release with expiry/reapproval. |
| "Risk acceptance means the vulnerability is fixed." | The finding persists; only timeboxed residual risk is accepted. |
| "Disabling a feature via Git config guarantees production has it off." | Must check effective runtime config, mutations, and change governance. |
| "No runtime alert means no exploitation." | Sensor gaps/retention/missing detections create uncertainty. |
| "An API request returning 403 proves the attacker read data." | Audit-denied proves the request was rejected at that layer. |
| "Pod running an odd process proves a specific CVE was exploited." | Forensic root-cause evidence is required; never guess a CVE. |
| "Broader containment is always safer." | Can break SLOs/evidence; scope by impact/IR authority. |
| "Deleting the Pod immediately closes the vulnerability." | Controllers may recreate the old vulnerable image and destroy evidence. |
| "Rolling back to tag `previous` is always safe." | Tags are mutable and old digests may contain KEVs; requires assessment. |
| "Emergency SLA means deploying patches without testing." | Emergency changes still require risk-based compatibility/canary/negative tests. |
| "A vulnerability without a fix leaves nothing to do." | Can disable features, restrict access/IAM, isolate, monitor, and issue timeboxed exceptions. |
| "Missing info allows leaving `under_investigation` indefinitely." | Unknowns need owners, due dates, re-evaluation, and mitigations where needed. |
| "Non-production build servers do not need hardening." | CI/registry/signing compromise can taint every production release. |
| "Higher CVE counts make reports more accurate." | Prioritize affected production workloads, attack paths, and outcomes. |
| "A CLOSED finding needs no runtime evidence." | Fixed digests/node patches and test results must trace to live deployments. |
| "Same score means identical remediation SLA in all environments." | SLAs depend on policy, business impact, threats, and statutory/contractual terms. |
| "Fixed today means never needing re-evaluation." | New CVEs, KEV/EPSS, topologies, permissions, and feature flags continually evolve. |

## 41. Review Questions and Guiding Answers

### 41.1. Artifacts, SBOMs, and Vulnerability Intelligence

1. **How does a vulnerability differ from a scanner finding?** A vulnerability is a specific flaw; a finding is a detection result at a given time, tool, and scope.
2. **Does a CVE prove a vulnerability was exploited?** No; separate runtime/incident evidence is required.
3. **What does CWE describe?** A weakness class/cause pattern, not necessarily a specific vulnerability instance.
4. **Why must scanner DB version/timestamp be recorded?** Affected ranges/severity/metadata can update and change scan outcomes.
5. **Does an SBOM prove an artifact has no CVEs?** No; an SBOM is an inventory whose coverage varies by tool.
6. **How does PURL help when mapping CVEs?** It identifies package ecosystem/name/version and qualifiers to reduce mismatches.
7. **Why does the full distro revision matter?** Vendors can backport security fixes without changing upstream version strings.
8. **Does a package only in the build stage affect runtime Pods?** Not automatically; builder/CI risk must be assessed separately.
9. **Can scanners miss statically linked libraries?** Yes, depending on SBOM/source/binary analysis coverage.
10. **Is a `stable` tag an immutable artifact identity?** No, an exact OCI digest is required.
11. **How does an image index differ from a child manifest?** An index references platform manifests with distinct digests.
12. **Does an amd64 scan PASS imply arm64 PASS?** No, package/build differences require per-platform verification.
13. **Does runtime imageID always match the PodSpec digest string?** No, CRI identity semantics may use config/manifest/child digests.
14. **Does CVSS Base measure exploitation probability for your Pod?** No, it expresses severity per its metric vector.
15. **Can CVSS v3.1 and v4.0 scores be compared directly as raw numbers?** No, versions/metrics/algorithms differ.
16. **What does EPSS describe?** Modeled likelihood of exploitation within a horizon (typically 30 days), not impact.
17. **What does a KEV listing prove?** Evidence of exploitation per catalog criteria—not that your own system was attacked.
18. **Does absence from KEV prove no exploitation?** No.
19. **Why record EPSS/KEV as-of dates?** Threat intelligence evolves and affects prioritization/exceptions.
20. **What does a VEX `not_affected` statement require?** Artifact-specific subject, trusted author, justification/evidence, conditions, and review lifecycle.

### 41.2. Reachability, Kubernetes, and Deployment Risk

21. **Does component presence equal code reachability?** No; functions may be uncalled or gated behind optional features.
22. **Is a static call graph missing a function enough to mark `not_affected`?** No, due to dynamic imports/plugins/reflection and coverage limits.
23. **What is input reachability?** Attacker-controlled data can reach the vulnerable function via routes/queues/storage.
24. **Does lacking a public Ingress mean no external-origin input exists?** No, queues, storage, partners, or internal principals can still carry input.
25. **Is a NetworkPolicy in Git enough to conclude traffic is denied?** No; live config/CNI/additive policies and tests must be checked.
26. **Why must a positive control accompany a negative network test?** A timeout could mean the target is down; the allowed path must be proven working.
27. **Whose permissions does `kubectl auth can-i` check by default?** The currently logged-in actor, not automatically the Pod's ServiceAccount.
28. **Can a broad ServiceAccount increase impact without kernel escape?** Yes, via Kubernetes/cloud APIs.
29. **Can a non-root Pod suffer RCE?** Yes, RCE runs with the app process's privileges and can access data/credentials.
30. **Does seccomp `RuntimeDefault` patch a vulnerable library?** No, it only narrows the syscall attack surface.
31. **Does Pod RCE mean the host kernel is compromised?** Not yet; separate evidence of a boundary breach is required.
32. **How do hostPath or runtime sockets change blast radius?** They can expose host files/daemon privileges and co-resident workloads.
33. **Is a Kubernetes Namespace a physical or kernel security boundary?** No.
34. **Does PSA Restricted check CVEs/SBOMs/image signatures?** No, those are separate controls.
35. **Must init/native sidecar/ephemeral container images be scanned separately?** Yes, each executable image has its own artifact identity.
36. **Is priority for the same CVE always equal across a public API and an internal offline worker?** No, exposure/inputs/impact differ.
37. **Why check the effective feature flag in production?** Git defaults can be overridden/mutated or drift at runtime.
38. **Does network deny make mounted application Secrets disappear?** No, processes can still read Secrets via file/env permissions.
39. **How are Linux host kernel vulnerabilities handled?** Node/kernel/vendor updates and mitigations, not merely rebuilding the app image.
40. **Is a node reboot sufficient to fix an app binary vulnerability?** No, the affected artifact must be patched/rebuilt/redeployed.

### 41.3. Prioritization, Mitigation, Remediation, and Evidence

41. **What role do hard gates play?** Escalate based on active exploitation/public reachability/critical impact before arbitrary scoring.
42. **Why not multiply CVSS×EPSS into a single risk probability?** The metrics have different meanings and are uncalibrated for specific assets.
43. **Why can a CVE in a privileged node agent be more dangerous than in a normal app?** Greater host/kernel/tenant blast radius and capabilities.
44. **Is a waiver a patch?** No, it is a timeboxed risk acceptance with residual risk.
45. **What must a mitigation verify?** Control enforcement, positive/negative tests, scope, owner, expiry, and bypass paths.
46. **Does a WAF guarantee blocking every parser exploit?** No, it can only reduce a subset of paths/inputs.
47. **What evidence does a vendor-backported fix require?** Distro advisory, full package release/architecture, and affected/fixed mapping.
48. **Does a signed VEX automatically apply to a new digest?** No, it must match subject/scope and conditions.
49. **Does merging a PR mean production is fixed?** No; requires build, scan, attestation, deployment, and runtime readback.
50. **Does a new image scan PASS mean all replicas are patched?** No, old Pods/architectures may still be running.
51. **How do canary positive tests differ from negative security tests?** Positive preserves valid functionality; negative proves unauthorized paths are blocked.
52. **Does client dry-run prove Kubernetes admission?** No, a client-only check is not live server enforcement.
53. **If a rollout leaves two arm64 Pods on the old digest, can the finding be closed?** No, while the affected scope includes those Pods.
54. **Is rolling back to tag `previous` safe by default?** No, tags are mutable and old digests may be revoked/have CVEs.
55. **Why must evidence include UTC and source versions?** To reproduce assessments and detect intelligence/triage changes.
56. **Can a scanner lacking static dependency support be marked clean?** No, that is a coverage gap.
57. **When should you transition from vulnerability triage to IR?** When credible incident indicators/unauthorized actions or policy-defined risk gates trigger.
58. **Does an API audit 403 prove unauthorized access succeeded?** No, it proves the request was denied at that layer.
59. **What must a closure report contain?** Affected scope, fixed digest/revision, actual runtime proof, positive/negative tests, owner, and residual risk.
60. **What is the core principle of context-aware assessment?** Prove the chain from CVE/component to running artifact, preconditions/attacker access, impact, and actual fix—never rely on scores or scanner counts alone.

## 42. References, Synthesis Diagram, and Conclusion

### 42.1. Vulnerability Identifiers, Severity, and Threat Intelligence

The links below are for checking definitions, vectors/schemas, and source methodologies. When applying in a real environment, retrieve **current data**, record as-of timestamps, and check vendor advisories for the exact product.

- [CVE Program](https://www.cve.org/) — CVE IDs, records, and lifecycle.
- [CWE — Common Weakness Enumeration](https://cwe.mitre.org/) — taxonomy of weakness types.
- [NIST National Vulnerability Database (NVD)](https://nvd.nist.gov/) — CVE metadata, CVSS, and references; data/scores may update.
- [FIRST CVSS](https://www.first.org/cvss/) — scoring principles and versions.
- [FIRST CVSS v3.1 Specification](https://www.first.org/cvss/v3.1/specification-document) — Base/Temporal/Environmental metrics.
- [FIRST CVSS v4.0 Specification](https://www.first.org/cvss/v4.0/specification-document) — Base/Threat/Environmental/Supplemental framework.
- [FIRST EPSS](https://www.first.org/epss/) — exploit-prediction scores, data access, and methodology.
- [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — authoritative KEV catalog; check publication/added dates and product scope.
- [OSV — Open Source Vulnerabilities](https://osv.dev/) — ecosystem advisories and vulnerability API.
- [GitHub Advisory Database](https://github.com/advisories) — package ecosystem advisories; cross-check with trusted vendor data.

**Usage guidance:** Do not use a CVSS Base label to replace exploit context. A finding may have scores from multiple sources; record source/vector/version. Daily EPSS and KEV membership are evaluated at the same point in time, and are not standalone incident evidence.

### 42.2. SBOM, VEX, Image Identity, and Supply-Chain Integrity

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifests, image indexes, descriptors, digests, and platform selection.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry manifests/artifact distribution.
- [SPDX](https://spdx.dev/) — SBOM/license/security component inventory ecosystem.
- [CycloneDX](https://cyclonedx.org/) — SBOM/BOM and related capabilities.
- [CycloneDX VEX](https://cyclonedx.org/capabilities/vex/) — vulnerability exploitability exchange.
- [OpenVEX Specification](https://github.com/openvex/spec) — machine-readable VEX statements and subject applicability.
- [CISA — SBOM](https://www.cisa.gov/sbom) — SBOM concepts, guidance, and ecosystem.
- [SLSA Specification](https://slsa.dev/spec/) — build provenance and supply-chain assurance.
- [Sigstore Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/) — verifying signed OCI subjects/keys/identities/issuers and attestations.

**Usage guidance:** Bind SBOMs/VEX/signatures to the **exact product/image digest**, platform, and trusted author. A `fixed` or `not_affected` claim for another version does not automatically apply to live Pods.

### 42.3. Kubernetes Security Context and Policy

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tags/digests/imagePullPolicy and image behavior.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod scope and containers.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — runAs, capabilities, seccomp, LSM, and privilege controls.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted fields and policy boundaries.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/warn/audit behavior.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API privileges and scope.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI-dependent ingress/egress policies and semantics.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL, bindings, and admission actions.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — mutating/validating webhooks, failure behavior, and subresources.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit for actor/verb/resource/result and timelines.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — debug container image/subresource.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — runtime handler, scheduling, and overhead.

**Usage guidance:** Pod/Policy manifests are intent. To verify mitigations/runtime, inspect live API objects, policy scopes/bindings, Node/CRI enforcement, and cloud IAM/NetworkPolicy—not just `helm template` or Git source.

### 42.4. Host/Node, Container Isolation, and Incident Response

- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI process/capabilities/namespaces/seccomp configuration.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — Linux privilege model.
- [Linux namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) — namespaces and shared kernel constraints.
- [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — syscall filtering.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — container image, registry, orchestrator, runtime, and host risks.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response integrated with risk management.
- [MITRE ATT&CK — Containers](https://attack.mitre.org/matrices/enterprise/containers/) — technique taxonomy for threat modeling/detection, not proof that activity occurred.
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — Govern, Identify, Protect, Detect, Respond, and Recover processes.

For distro security trackers (Debian, Ubuntu, Red Hat, Alpine, SUSE...), look up the exact distro/release/full package revision and vendor errata; do not use upstream version tables to deny backports. For managed Kubernetes/cloud, check provider security bulletins and actual upgrade schedules.

### 42.5. Synthesis Decision Map

```mermaid
flowchart TD
    DISC["Finding/advisory + as-of metadata"] --> ID["Verify purl, distro revision, OS/arch, OCI digest"]
    ID --> MAP["Map exact image to real Pods, node, CI builder"]
    MAP --> REACH{"Can relevant attacker reach affected code/feature?"}
    REACH -->|"Unknown"| INVEST["Owner investigation + timeboxed risk mitigation"]
    REACH -->|"No, verified"| VEX["Scoped VEX/not affected or reduced exposure evidence"]
    REACH -->|"Yes/credible"| IMPACT["Pod privileges, SA/cloud IAM, data, host, tenant blast radius"]
    IMPACT --> INTEL["CVSS version + EPSS/KEV as-of + runtime evidence"]
    INTEL --> PRIOR["Hard gates + policy priority and owner"]
    PRIOR --> FIX["Correct layer patch or controlled mitigation"]
    FIX --> BUILD["Build/SBOM/scan/sign/promote exact digest"]
    BUILD --> CAN["Canary positive/negative security tests"]
    CAN --> LIVE["All platforms/Pod UIDs/imageIDs/node versions readback"]
    LIVE --> CLOSE["Close with reviewer, evidence, residual risks and recheck"]
    INVEST --> PRIOR
    VEX --> CLOSE
    CLOSE --> WATCH["Monitor new threat intel and deployment changes"]
    WATCH --> DISC
```

The diagram depicts a **decision sequence**, not an off-the-shelf tool suite. "UNKNOWN" fields require an owner and deadline; preserve evidence before closing a finding.

### 42.6. Seven Principles to Remember

**One — Start from the real artifact, not scanner labels.** Verify the full package/distro release, SBOM, OCI digest, architecture, and currently running Pods/Nodes. A registry tag, a builder scan, or a CI dashboard is insufficient to conclude production is affected or fixed.

**Two — Severity differs from exploitability and business risk.** CVSS provides vector severity; EPSS/KEV/threat intel signal exploitation activity; reachability/identity/data/controls determine deployment-specific urgency. All such data requires an as-of timestamp.

**Three — Build a conditional attack path, not just a CVE row.** Code paths, attacker inputs, network/auth, feature flags, runtime privileges, ServiceAccount/cloud IAM, and asset impact must be documented alongside evidence and unknowns.

**Four — Address vulnerabilities at the right layer.** App dependencies are fixed in the artifact; host kernel/CRI in the node/provider; builder vulnerabilities in CI. Multi-stage/multi-arch builds and init/sidecars complicate scope.

**Five — Mitigations require proof, expiry, and an owner.** WAFs/NetworkPolicies/disabled features only reduce risk when genuinely enforced. VEX/exceptions are claims with subjects, trust, and review lifecycles—not erasing CVEs from existence.

**Six — A patch is only complete when actually running.** Source to signed image, registry promotion, canary, live Pod `imageID`, and per-platform checks must all connect. PR/CI PASS does not replace production readback; rolling back to older artifacts also requires risk approval.

**Seven — When unauthorized behavior appears, transition cleanly to IR.** A scanner finding is not a compromise; a runtime anomaly does not automatically prove a CVE root cause; confirmed unauthorized actions require scoped containment, evidence preservation, credential scope remediation, and post-incident review.

### 42.7. Conclusion

**Assessing vulnerabilities in real-world deployment context is an evidence-based reasoning process from package to affected asset, not counting high-scoring CVEs.** A credible report must answer: which exact package/version/distro the vulnerability actually affects; which image, platform, Pod, or node runs it; what entry paths and preconditions an attacker needs; which runtime privileges amplify impact; what KEV/EPSS or exploitation indicators exist; and which controls have been verified rather than merely configured.

In **DEVSECOPS_CONTAINER_SECURITY**, the validation chain should be maintained continuously: **inventory/signed SBOM → vendor advisory/CVSS/EPSS/KEV → exact OCI digest + runtime mapping → reachability and attack path → privilege/IAM/data blast radius → policy-based priority → owner-backed patch/mitigation → build-scan-sign-promote-deploy → all-Pod/platform/node readback → regression testing and threat re-evaluation**.

**Closing question:** *"Not just what score does this CVE have, but which version is running where, which code can an attacker reach, which assets could be impacted, and what evidence proves the fix actually reached every workload in scope?"*

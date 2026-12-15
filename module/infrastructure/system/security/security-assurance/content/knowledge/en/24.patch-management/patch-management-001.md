# What Is a Patch? Concepts, Lifecycle, and Evidence of Security Risk Remediation

## 1. Learning Objectives

After this lesson, learners can:

1. Define a **patch** and explain what problems a patch resolves in a software/infrastructure system.
2. Distinguish a patch from an **update, upgrade, hotfix, security fix, mitigation, workaround, configuration change**, and **virtual patching**.
3. Classify patches for operating systems, applications, libraries/dependencies, Java runtimes, container images, firmware, network devices, and cloud services.
4. Understand why risk is not determined solely by a CVE ID or CVSS score, but also by **affected assets, exposure, exploitability, business impact, and existing controls**.
5. Describe the **discover → assess → decide → test → deploy → verify → monitor → close** cycle and the accountable roles.
6. Explain the concepts of **affected version, fixed version, backport, patch level, reboot, restart, immutable replacement, rollback**, and **residual risk**.
7. Design requirements/acceptance criteria to ensure a patch is **deployed to the right asset, right version, and right environment** and resolves the vulnerable condition.
8. Assess patching risks: downtime, backward compatibility, schema changes, dependency conflicts, performance, data protection, and rollback feasibility.
9. Build a **risk–control–evidence mapping** to distinguish "patch downloaded", "installed", "activated", "verified", and "finding closed".
10. Apply these concepts to a multi-tenant Java/Spring Boot system with Gradle, JDK, container images, Kubernetes, PostgreSQL, and library dependencies.
11. Propose positive, negative, regression, and failure tests for patch deployment scenarios.
12. Use checklists, scenarios, and metrics to support a **patch management and continuous security assurance** program.

This lesson is in the **Patch management** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module focuses on **evidence-based evaluation** that a system meets security objectives, from risk analysis, requirements, and security controls to testing, auditing, finding remediation, and continuous improvement in development/operations. For the topic "What Is a Patch", we not only learn how to define a patch, but also how to answer:

> **Does a provided patch actually apply to the running asset, resolve the relevant risk, and have trustworthy verification evidence?**

## 2. What Is a Patch?

A **patch** is a change released or applied to fix one or more defects or improve specific behavior of software, firmware, or a system component. Patches typically address:

- **Security vulnerabilities:** conditions allowing unauthorized access, unintended execution, data disclosure, privilege escalation, or denial of service.
- **Functional defects:** miscalculations, crashes, hangs, data errors, or incorrect business processing.
- **Stability/compatibility issues:** memory leaks, race conditions, or issues with protocol versions, drivers, or operating systems.
- **Performance/operational issues:** abnormal resource consumption, improper retries, or failure to release connections or resources.
- **Support/compliance adjustments:** trust store updates, secure default changes, or fixes for failing to meet a defined requirement.

A patch can take the form of a few lines of code, a library release, an OS update package, a new container image version, new firmware, or a change deployed directly by a provider in a managed service.

### 2.1. What Is a Security Patch?

A **security patch** is a patch aimed at remediating one or more identified security risks. Hypothetical examples:

- An HTTP processing library does not limit the size of a request type, allowing excessive memory consumption; the new version adds a limit or safe handling.
- An upload function can traverse outside the allowed directory; the patch adds canonicalization and path constraints.
- An authorization method lacks a tenant check; the patch adds a server-side policy check and tenant-scoped query.
- A signature verification component accepts disallowed algorithms; the patch rejects non-compliant options.

**A patch does not necessarily mean only a `.patch` file or commit.** In modern development, many patches are distributed as **a new release version containing the fixed changes**, which is then integrated via a dependency update and rebuilt/redeployed.

### 2.2. Does a Patch Solve Everything?

No. A security patch can only reduce/eliminate risk **within the scope of the defect condition it fixes**, provided it is applied correctly. A system may still contain:

- Other undiscovered vulnerabilities.
- Misconfigurations unrelated to the patch.
- Already exposed credentials or compromised accounts.
- Backdoors/persistence if an attacker exploited the vulnerability before patching.
- Data already disclosed prior to remediation.
- An unpatched old copy on another node, region, image, or deployment.
- A legacy path or transitive dependency that still contains the vulnerable version.

Therefore, **patching + verification + incident/risk assessment when relevant** is required, rather than assuming "once updated, it is completely secure".

## 3. Familiar Example: Library Patch in a Java Application

A Java/Spring Boot API uses a parsing library at version A. The security team receives an advisory that a malicious request type can cause the parser to consume excessive CPU. The vendor releases version B containing a fix.

A sound workflow is:

1. Find which applications actually use the library, including transitive dependencies.
2. Check affected versions/conditions, which may include feature configuration.
3. Determine whether the API is exposed to untrusted data.
4. Check which version provides the fix and whether it is compatible.
5. Update the dependency declaration; rebuild the application and produce a new artifact.
6. Run security/regression tests, checking input points and exploitability.
7. Release the artifact to staging, then production according to an approved rollout.
8. Verify that the library version **inside the running artifact** is the fixed version, not just in the source repository.
9. Monitor errors, system load, incidents, and any remaining old versions.
10. Close the finding with evidence, noting residual risks and exceptions if any.

Key point: **changing a version in Gradle does not mean production servers are already running the patched version**.

## 4. Distinguishing Patch, Update, Upgrade, Hotfix, and Mitigation

| Concept | Common Meaning | Example | Limitations to Note |
| --- | --- | --- | --- |
| **Patch** | A change fixing a specific defect/issue | Fixing a permission check in an API | Does not guarantee other bugs are gone |
| **Security patch** | A patch targeting a security vulnerability/risk | A library release fixing a parsing issue | Must determine affected scope |
| **Update** | Version/content update; may contain multiple patches | `1.4.1 → 1.4.2` | Not every update is a security fix |
| **Upgrade** | Moving to a branch/version with larger changes | Runtime/JDK or major library upgrade | May cause breaking changes |
| **Hotfix** | Urgent fix for a specific bug, often outside normal cycles | Patching an actively exploited API | Requires minimal testing, post-verification, and evidence |
| **Maintenance release** | A maintenance release bundling fixes | Patch release per vendor policy | Must read notes/affected scope |
| **Backport** | Bringing a fix back to an older supported version branch | Vendor fixes a bug on an LTS branch | A lower version number may still be fixed |
| **Mitigation** | Reducing likelihood/impact before the root fix | Disabling a feature, blocking a route, restricting egress | Risk usually remains |
| **Workaround** | Operational way to avoid triggering the bug | Changing a workflow that causes a crash | May not resolve the root cause |
| **Virtual patching** | Additional rule/control blocking exploit patterns at a boundary | Temporary WAF/IPS rule | Can be bypassed; does not fix binary/source |
| **Configuration change** | Changing parameters/config instead of installing a new build | Disabling a debug endpoint | Can be remediation, but not necessarily a patch |
| **Replacement** | Replacing a component with another product/version | Removing an EOL library | May require migration and risk review |

### 4.1. Release Names Do Not Fully Convey Their Nature

A vendor may call `1.2.3` a "maintenance update" even though it contains a security fix. A vulnerability can be **backported** to an LTS branch, so version numbers do not compare linearly across branches. Rely on **security advisories, release notes, package-specific affected ranges, distro backport status, and runtime evidence**.

### 4.2. Mitigation Is Completely Different from Remediation

- **Mitigation:** reduces the probability of exploitation or impact, such as a network block effective while waiting for a patch.
- **Remediation:** performs an action addressing the root cause/risk, which may be a patch, configuration, replacement, or feature removal.
- **Risk acceptance:** the risk owner accepts the remaining risk within an authorized scope/timeframe.

Do not report "patched" when you have only enabled a WAF rule. Record **"mitigated pending patch"** along with the conditions requiring verification.

## 5. Which Components Do Patches Apply To?

| Layer | Patch Target | Common Distribution Method | Assurance Concerns |
| --- | --- | --- | --- |
| Operating system | Kernel, system packages, libc, libraries | OS package update, image refresh | Does the kernel need a reboot? Which nodes are still old? |
| Runtime | JDK/JRE, .NET runtime, Python interpreter | Runtime update/rebuild | Which runtime version is actually inside the running process? |
| Application | Business code, HTTP handlers, authz rules | Commit/release/JAR/image | Was the right commit/build deployed? |
| Dependency | Direct/transitive libraries, plugins | Dependency version update | Which version is on the classpath/runtime? |
| Container | Base image, OS libraries, app layers | Build/push new immutable image | Are pods running the new digest? |
| Database | DBMS engine, extension, driver | Vendor package/managed maintenance | Are schemas/queries/replicas compatible? |
| Infrastructure | Hypervisor, router, firewall, load balancer | Vendor patch/firmware | Do HA, failover, and network policies still work? |
| Firmware/Device | BIOS/UEFI, BMC, NIC, storage firmware | Firmware update | Are downtime and recovery feasible? |
| SaaS/Managed | Provider-operated components | Provider rollout | Evidence scope/shared responsibility? |
| CI/CD tooling | Runner agent, build tools, plugins | Pipeline/toolchain update | Does it alter trust boundaries/provenance? |
| Endpoint | Workstations/mobile/EDR | Managed update rollout | Are offline devices detected? |
| Embedded/OT | Devices with long support lifecycles | Vendor-specific update | Safety/availability and specialized testing |

### 5.1. Shared Responsibility

With SaaS/managed services, the provider may patch the software they operate; the customer organization may still have to update **client SDKs, JDBC drivers, connectors, IAM policies, custom apps, or configurations**. Do not infer that the provider has patched every component within your own scope.

### 5.2. One Application Has Multiple Instances and Dependency Layers

A service may run across many pods/nodes/regions. A vulnerable library may exist in the base image, build-time tools, and runtime dependencies via different paths. Patch management must identify **the full inventory and versioned artifacts**.

## 6. Why Is Patching Important in Security?

A disclosed vulnerability can become easier to exploit as technical details or exploit code spread. The risk level depends on **exploitability feasibility, exposure, data/asset impact, and controls**.

Failure to patch can lead to:

- Unauthorized access and privilege escalation.
- Exposure of personal, financial, or secret data.
- Remote code execution or workload compromise.
- Denial of service and business disruption.
- Lateral movement via hosts or service accounts.
- Ransomware or tampering.
- Loss of trust in build/runtime/artifacts.
- Violation of applicable security objectives/contractual duties.
- Costly incident response and recovery.

### 6.1. Patching Is One of Many Controls

Controls that commonly accompany patching:

- Asset inventory and software composition visibility.
- Vulnerability discovery and triage.
- Secure configuration, least privilege, and segmentation.
- Monitoring/detection and incident response.
- Data backup/restore and high availability.
- Release controls, canary rollout, and rollback.
- SBOM, dependency provenance, and supply-chain controls.
- Independent verification and evidence retention.

Patching reduces known risk, but does not replace **secure architecture, secure development, identity/access controls, and continuous assurance**.

## 7. How Do "Vulnerability", "Defect", and "Patch" Differ?

- **Defect/bug:** a flaw causing behavior to deviate from expectations.
- **Vulnerability:** a weakness that can be exploited to affect confidentiality, integrity, or availability, or violate security objectives.
- **Exploit:** a method/action that takes advantage of a vulnerability under specific conditions.
- **Patch:** a change intended to fix the defect/vulnerable condition.
- **Affected asset:** an actual instance/service/package meeting the affected conditions.
- **Exposure:** the manner and degree to which an asset can be reached.
- **Finding:** an issue discovered during review/testing; requires triage and evidence.
- **Residual risk:** the remaining risk after controls, including patching.

### 7.1. Not Every Bug Is a Security Vulnerability

A UI alignment bug might not affect security objectives. However, a transaction state handling bug can violate integrity even without a public CVE. Therefore, patch management in security assurance must include **internal findings** uncovered by code review, testing, and audits, not just vendor advisories.

### 7.2. Not Every Advisory Applies to Your System

An advisory may state a package has a bug in an optional feature; if the deployment does not use that feature, affectedness needs evaluation. However, **"not seen in use" is not sufficient proof**, especially with reflection, plugins, dynamic loading, or APIs that can be triggered indirectly.

## 8. CVE, CWE, CVSS, EPSS, and Known Exploited Catalogs

In practice, patch triage uses multiple information sources:

| Concept | What Does It Tell You? | What Should Not Be Inferred |
| --- | --- | --- |
| **CVE** | Identifier for a recorded vulnerability | Does not automatically mean your system is affected |
| **CWE** | Weakness category classification (e.g., authorization, injection) | Does not indicate which package version is patched |
| **CVSS** | Score/metric describing severity per a scoring model | Is not actual exploit probability or an automatic deadline |
| **EPSS** | Model-based estimate of likelihood a CVE will be exploited within a time window | Is not a guarantee of exploitation or non-exploitation |
| **Known exploited catalog** | Catalog of vulnerabilities with evidence of exploitation, depending on publisher | Does not cover all real-world exploitation |
| **Vendor advisory** | Affected versions, fix/mitigation, constraints, and notes | Can change; must check updated versions |
| **Internal finding** | Specific issue found by testing/review/incident | Does not necessarily have a CVE or vendor patch |

### 8.1. Do Not Prioritize by a Single Number Alone

A high-scoring CVE in an unreachable component may carry different risk than a medium-scoring authorization flaw on a public API holding highly sensitive data. Conversely, active exploitation or an exposed critical asset may require urgent handling even if upgrading is complex.

A credible decision must record **asset criticality, exploitability, exposure, impact, compensating controls, dependencies, and evidence**.

### 8.2. Advisories Are Inputs Requiring Verification

Advisories can be updated with revised affected ranges, backport availability, or fix guidance. Records should store the source, information version, and time of evaluation. Avoid fabricating release dates, severity scores, or fixed versions without confirmation.

## 9. Affectedness: Does the System Really Need This Patch?

**Affectedness assessment** answers "which components of the system are within the affected scope, under what configuration and usage conditions?".

Distinguish between:

1. **Package present:** does the package appear in the SBOM/scan?
2. **Affected version:** does the version/build fall within the affected range?
3. **Vulnerable functionality:** is the defective feature used or triggerable?
4. **Reachability/exposure:** can an attacker or untrusted input reach it?
5. **Privilege/context:** what privileges does the process run with; what data could be affected?
6. **Compensating controls:** do network, authz, feature flags, or sandboxes reduce risk?
7. **Fix availability:** is a supported patch/backport or alternative available?
8. **Evidence confidence:** were runtime packages and conditions inspected, or was this based only on static reports?

### 9.1. Examples of False Positives and False Negatives

- A scanner sees a vulnerable package name/version, but the OS distribution backported the fix under an older version string: check **vendor package advisories/build metadata**, not just version string comparison.
- An SBOM misses a library because the package is shaded/relocated or loaded dynamically at runtime: "not present" is not necessarily true.
- A container image was rebuilt with a new base, but pods still run the old digest: source/image inventory reports patched while runtime is unpatched.
- A library is present in the application, but the exploitable feature is unused: record the conditions and evidence, rather than concluding "absolutely safe".

### 9.2. Affectedness Decision Table

| Outcome | Meaning | Action |
| --- | --- | --- |
| **Confirmed affected** | Asset/version/condition is within affected scope | Patch/mitigate per priority |
| **Likely affected** | Significant evidence exists, but details are missing | Prioritize inspection and handle cautiously |
| **Not affected — supported evidence** | Clear basis regarding version/backport/config/architecture | Record evidence and conditions that would invalidate it |
| **Unknown** | Insufficient inventory/telemetry/sources | Do not assume safe; require discovery |
| **Patched but unverified** | Updated/deployed, not yet proven in runtime | Run readback/verification |
| **Residual risk accepted** | Approved exception with owner/scope/expiry | Monitor and reassess |

These statuses represent an evaluation model, not a mandatory standard across every tool.

## 10. What Is a "Fixed Version"?

A **fixed version** is a distribution that the vendor/maintainer identifies as containing the fix for an issue. It is not necessarily "numerically greater".

Possible forms include:

- **Upstream patch:** release directly from maintainers.
- **Distro backport:** vendor brings the fix back to a package on an LTS branch.
- **Vendor fork:** distribution with custom patches; requires trust/evidence.
- **Security support branch:** branch receiving security fixes without all new features.
- **Patch supersedence:** a later update replaces an earlier one and may include multiple fixes.
- **Firmware revision:** version depends on model/device SKU and upgrade prerequisites.
- **Managed service patch:** provider updates may not expose underlying package versions to customers.

### 10.1. Do Not Use Text-Based Version Comparison

For example, the strings `"1.10"` and `"1.9"` have a different lexicographic order than semantic versioning. For OS packages, epoch/release/backport conventions are even more complex. Use the **corresponding package manager/vendor advisory or version comparison library**.

### 10.2. Patch Supersedence

If update C supersedes B and includes B's security fix, C may be acceptable, but must be verified against vendor policy and compatibility. Do not assume every newer release contains the fix if using a different fork/branch.

## 11. What Is Patch Management and Where Do Patches Sit?

**Patch management** is the process of identifying, assessing, planning, deploying, verifying, and maintaining component updates to fix defects and manage risk. In Security Assurance, the additional focus is **independent evidence and scoped conclusions**.

A general lifecycle:

```mermaid
flowchart TD
    INV["Inventory assets & software versions"] --> DISC["Discover advisories / findings"]
    DISC --> TRI["Affectedness & risk triage"]
    TRI --> DEC{"Patch available and applicable?"}
    DEC -->|"Yes"| PLAN["Select patch & change plan"]
    DEC -->|"Not yet"| MIT["Mitigate / restrict / monitor"]
    MIT --> RE["Reassess and track owner / expiry"]
    RE --> DISC
    PLAN --> TEST["Validate in controlled environment"]
    TEST --> GATE{"Security + operational gate passed?"}
    GATE -->|"No"| FIX["Investigate / adjust / plan safe fallback"]
    FIX --> TEST
    GATE -->|"Yes"| DEP["Deploy by staged rollout"]
    DEP --> VER["Verify active versions & effectiveness"]
    VER --> MON["Monitor stability & new threats"]
    MON --> CLOSE["Close finding with evidence"]
    CLOSE --> INV
```

### 11.1. Statuses That Must Not Be Conflated

| Status | What Does It Prove? | What It Does Not Prove |
| --- | --- | --- |
| **Patch announced** | Vendor/maintainer published a fix | Asset needs or has installed it |
| **Patch downloaded** | Package/image exists in some repository | Installed on host/runtime |
| **Patch approved** | Change has been approved | Deployment succeeded |
| **Patch installed** | Package or file was updated in a given scope | Running process/kernel is using new code |
| **Patch activated** | Running component or reboot picked up new version | Vulnerability has been verified fixed |
| **Patch verified** | Evidence exists for version and behavior in scope | System has no other vulnerabilities |
| **Finding closed** | Decision made based on reviewed evidence | Zero residual risk outside scope |

### 11.2. Security Patching Is a Continuous Activity

It is not just "Patch Tuesday". Some threats require urgent action; offline/legacy assets need dedicated plans; dependency updates must flow through the SDLC; new vendor advisories can change affectedness conclusions. Long-lived systems require tracking **risk evolution** and inventory changes.

## 12. Asset Inventory Is a Prerequisite Before Patching

You cannot thoroughly patch what you do not know exists. An inventory serving patch management should include:

- Asset ID, owner, business service, and criticality.
- Environment, region, and tenant boundary when relevant.
- OS/firmware/kernel/runtime/app versions.
- Packages, dependencies, container image digests, and SBOM references.
- Network exposure and attack surface.
- Lifecycle: EOL/EOS, support contracts, maintenance windows.
- Deployment type: mutable host, immutable VM/image, container, serverless, SaaS.
- Redundancy: availability zones, cluster replicas, blue/green support.
- Change/rollback/backup constraints.
- Version detection method and timestamp.
- Patch status, exceptions, and risk/finding IDs.

### 12.1. Multiple Inventory Sources Complement Each Other

| Source | Can Tell You | Caution |
| --- | --- | --- |
| CMDB/asset registry | Asset owner, criticality, planned configs | Data may be stale |
| Package manager | Installed OS packages | Running kernel/runtime may differ |
| Container registry | Image layers, manifests, and digests | Does not prove pods are running the new digest |
| Kubernetes API | Images and workloads at read time | May miss jobs, scaled-to-zero workloads, or external nodes |
| SBOM | Components in a specific artifact/phase | May be incomplete or miss dynamic components |
| SCA/vulnerability scan | Matching advisories against dependencies | False positives/negatives, mapping errors |
| Endpoint/host agent | Installed/running versions, state | Agent may be offline or lack privileges |
| Cloud/provider inventory | Managed services and instance metadata | Managed patch evidence depends on provider |
| Application telemetry | Build/runtime IDs and behavior | Cannot know every library from a health endpoint alone |

### 12.2. Watch Out for Shadow Assets

Legacy APIs, temporary servers, old CI runners, dynamically spawned containers, intermittently connected devices, or still-supported release branches may be missing from inventory. A wrong denominator leads to a false "100% patched" dashboard.

## 13. Intake and Patch Discovery

Channels:

- Vendor security advisories and product notices.
- Maintainer release notes or security policies.
- OS distribution/security repositories.
- SCA/host/container vulnerability scanners.
- Internal SAST/DAST/penetration tests, code reviews, and audit findings.
- Threat intelligence and verifiable exploitation information.
- Incident response/forensic findings.
- Dependency bots/automated update recommendations.
- Cloud provider maintenance and deprecation notices.

### 13.1. Do Not Blindly Trust Patch Files or URLs in Emails

A patch package and update channel are also a **supply-chain input**. Verify:

- Approved release source.
- Matching package signature/checksum/provenance.
- Repository/mirror identity and integrity.
- Correct version/branch/platform for the asset.
- Dependency chain and package manager policy.
- Approval process for third-party sources and emergency downloads.

Attackers can exploit the urgency to patch by luring teams into installing fake "security updates". Do not turn the patch process into an avenue for untrusted code installation.

### 13.2. Evidence Ingestion

Advisory records should include source, advisory ID, affected range, fixed releases, workarounds, and retrieval/triage timestamps. You do not need to copy the entire advisory text into tickets if protected references and sufficient audit metadata are retained.

## 14. Triage: Risk-Based Patch Prioritization

A triage process must answer:

1. Which asset or dependency is affected?
2. Exposure: Internet-facing, partner-only, internal, isolated?
3. Exploit preconditions: authentication, configuration, user interaction?
4. Is there evidence of exploitation in the wild or active targeting?
5. Criticality: contains PII, payments, secrets, admin plane, or infra control?
6. Are there active and verified mitigations?
7. Is a patch available, is vendor support active, or is it EOL?
8. What are deployment/rollback feasibility and operational risk?
9. What is the blast radius if waiting to patch vs. if the patch causes an incident?
10. Who is the risk owner and what is the decision evidence?

### 14.1. Illustrative Prioritization Matrix

| Scenario | Handling Direction |
| --- | --- |
| Remote exploitable, exposed, high impact, and exploit is widespread | Urgent: containment, inspect evidence, patch early per process |
| High-impact internal vulnerability across a privilege boundary | High priority; examine lateral movement potential |
| Affected dependency version with unclear exploit conditions | Rapid triage, determine reachability and mitigations; do not auto-ignore |
| Patch unavailable | Disable feature, reduce exposure, monitor, and review periodically |
| EOL asset with no fix | Replace/retire or apply bounded exception with compensating controls |
| Patch risks disrupting critical systems | Canary/HA/backup, appropriate patch window, and risk escalation |

Do not use this table to impose a single fixed SLA on every organization. **Patching deadlines must be defined by policy/risk owners by risk tier**, with an exception handling process.

### 14.2. SLA and Risk Acceptance

A policy may specify timelines for Critical/High/Medium based on exposure and exploited status, but must define **start clocks, stop-clocks, exceptions, re-open criteria, and closure evidence**. A ticket marked "deferred" does not mean the vulnerability is remediated.

## 15. Preflight: What Must Be Checked Before Applying a Patch?

A patch can fix security while causing downtime or incompatibility, so a change plan is needed.

- [ ] Exact assets/components/versions in scope?
- [ ] Vendor patch source/signature verified?
- [ ] Advisory, affectedness, and release notes reviewed?
- [ ] Any breaking API/ABI/schema/config/dependency changes?
- [ ] Test environment representative of critical functions?
- [ ] Backups/snapshots/restores and recovery points per policy?
- [ ] Feasible rollback plan for OS, DB, app, and data migrations?
- [ ] HA/traffic draining and maintenance window if needed?
- [ ] Privileged deployment access has JIT/approval and audit?
- [ ] Monitoring, SLOs, alarms, and canary criteria prepared?
- [ ] Restart/reboot allowed for components/dependencies?
- [ ] Tests proving the security fix and key regressions?
- [ ] Does incident containment need to precede the patch?
- [ ] Designated coordinator and revert/continue decision maker?
- [ ] What evidence will be collected before/after patching?

### 15.1. Testing Before Patching

It is valuable to safely reproduce the **defect condition** in a test environment; however, not every security vulnerability permits safe or authorized reproduction. When direct testing is infeasible, use vendor evidence, unit/integration tests, trusted scanners, runtime package checks, and compensating controls, while recording limitations.

### 15.2. Do Not Run Exploit Code on Production to Confirm

For Remote Code Execution or DoS, testing live exploits can cause severe impact. Use non-destructive methods, sandbox environments, vendor-approved detection, and appropriate version/behavior checks. Never require production proof-of-exploit just to close a finding.

## 16. Standard Patch Deployment Flow

Reference workflow:

```mermaid
sequenceDiagram
    participant SEC as Security / Risk
    participant OWN as Asset Owner
    participant CI as Build / Patch Pipeline
    participant ST as Staging
    participant PR as Production
    participant EV as Evidence Store
    SEC->>OWN: Advisory / finding + risk
    OWN->>OWN: Confirm affectedness and scope
    OWN->>CI: Approved patch/change ID
    CI->>ST: Deploy patched candidate
    ST-->>CI: Regression/security result
    CI->>EV: Tested build/patch metadata
    OWN->>CI: Authorize scoped production rollout
    CI->>PR: Canary / rolling / maintenance deploy
    PR-->>CI: Health, active version, events
    CI->>EV: Runtime version and rollout evidence
    SEC->>EV: Revalidate claim and remaining gaps
    SEC-->>OWN: Close / partial / rollback / exception
```

### 16.1. When Is a Patch Considered Successfully Installed?

Conditions depend on the system type. Examples:

- OS package updated and related services restarted.
- Kernel update may require a reboot for the running kernel to change version.
- New JDK binary on disk, but an un-restarted Java process still uses the old runtime.
- New container base image built, but Kubernetes workloads still run the old digest.
- New Gradle dependency merged, but the old JAR remains deployed.
- Managed DB engine patched, but replicas/regions have different maintenance states.
- Firmware update succeeded, but cluster HA failover has not been tested.

**Disk version, package version, running process version, and deployed artifact digest are different types of evidence.**

### 16.2. Distinguishing Install from Activate

For systems with long-running processes, a patch installed on disk is not necessarily loaded by the process. For example, a Java service requires a restart; a loaded native library may still reside in memory. Reboot/restart policies must follow vendor guidance and operational impact.

## 17. Rollout: Deploying Patches Without Excessive System Disruption

Patching is also a **change operation**. Security risk decreases after the patch takes effect, but availability/integrity risk can increase if deployment lacks control. Rollout design must balance both risk groups.

### 17.1. Common Strategies

| Strategy | Idea | Suitable When | What Needs Checking |
| --- | --- | --- | --- |
| **In-place update** | Update components on the current host | Host/service supports safe updates | Running version, restart, backup, drift |
| **Rolling update** | Replace instances/groups sequentially | Multiple replicas and health checks exist | Capacity, mixed-version compatibility |
| **Canary** | Direct a small portion of traffic/instances to the new build | Telemetry and traffic splitting exist | SLOs, regressions, authz/security behavior |
| **Blue/green** | Prepare a new environment, switch traffic | Fast traffic rollback desired | State/data schema/side effects |
| **Immutable replacement** | Build a new image, replace old VM/node/pod | Cloud/container fleets | Artifact digest, old instances |
| **Maintenance window** | Stop/limit service to update | DB/firmware/legacy requiring downtime | Backup, restore, dependencies, timing |
| **Managed rollout** | Provider executes per service policy | SaaS/managed services | Scope, provider evidence, customer tasks |

### 17.2. Health Checks Do Not Automatically Prove Security

A canary with HTTP 200 and good latency that still uses a vulnerable Java library is not "patched". Check **security-specific criteria**: artifact digest, active package version, affected component, relevant authorization/injection behavior, and absence of unpatched replicas.

### 17.3. Mixed-Version Window

Rolling updates can create a window where pods run old and new versions simultaneously. Specify the maximum acceptable mixed-state duration, traffic routing across versions, schema compatibility, and how to prevent attackers from reaching old pods. For actively exploited vulnerabilities, **containment and traffic isolation** may be needed alongside the rollout.

### 17.4. Do Canaries Need Production Data?

Real telemetry and authorized shadow/synthetic tests can be used, but dangerous exploit payloads or unnecessary PII should not be sent. Test plans must separate **availability**, **functionality**, and **security effectiveness**.

## 18. Verify: Verifying the Patch Is Actually Effective

This is the core step of **security assurance**: not just asserting "change succeeded", but proving **was the right issue fixed on the right asset?**

### 18.1. Six Layers of Verification

1. **Change identity:** ticket, advisory, and patch/fixed-version references match.
2. **Asset identity:** host/pod/service/tenant/environment are within scope.
3. **Installation:** package/image/application was updated.
4. **Activation:** kernel/process/container/managed engine actually uses the fixed version.
5. **Effectiveness:** vulnerable condition is resolved or outside affected scope with evidence.
6. **Operational safety:** functionality, data, availability, and monitoring still meet acceptance conditions.

### 18.2. Layered Evidence Matrix

| Claim | Example Evidence | Notes |
| --- | --- | --- |
| Patch approved | Change record, owner, advisory reference | Does not prove deployment |
| Package installed | Package manager/query output with timestamp | Process may not be restarted |
| Binary/process activated | Runtime build/version, process start, loaded modules | Version string may lack backport metadata |
| Container image replaced | Deployment manifest and **running image digest** | Text tag is insufficient |
| Dependency fixed | Resolved runtime dependency graph, packaged artifact inspection | Source version catalog is insufficient |
| Relevant flaw blocked | Safe regression/negative test, vendor-approved check | Test scope does not cover all exploit variations |
| All replicas/regions compliant | Inventory and per-instance readback | Autoscaling might spawn an old pod after checking |
| No out-of-bounds disruption | SLO/error/latency/capacity metrics | Health-only check does not prove security |
| Finding closed | Review of evidence and residual risk | Does not mean zero vulnerabilities |

### 18.3. Readback Must Come from the Right System

Reading a Git config file does not prove production instances changed. Similarly:

- Registry has the new image, but workloads run the old digest.
- IaC updated, but apply failed.
- Host installed a newer kernel, but still boots the old kernel.
- Library version bumped in build script, but runtime classpath still uses another dependency.
- Vendor sends "maintenance complete" notice, but the asset belongs to a different region/service tier.

Identify the **source of truth for active version** for each technology.

### 18.4. Does "No More Findings" Mean Patched?

A scanner reporting no CVEs after patching is a supporting signal, but could happen because the scanner has not rescanned, signatures are missing, assets are offline, SBOM is incomplete, or advisory mapping is wrong. Cross-check against **vendor fix guidance, runtime version, affectedness evidence, and tests**.

### 18.5. Residual Risk

Even after patching, insecure configurations, similar flaws in other paths, leaked credentials, unrevoked sessions, or previously exfiltrated data may remain. If prior compromise is suspected, perform **incident response and threat hunting** per scope, not just installing updates.

## 19. Rollback, Restore, and Hard-to-Reverse Scenarios

Rollback is the ability to return to an appropriate state after a faulty patch. Not every patch type reverses simply.

### 19.1. When Is Rollback Appropriate?

- Canary shows regressions exceeding thresholds.
- Core business invariants are violated.
- New build causes data corruption or incompatibility.
- Response time/downtime exceeds acceptable limits.
- Deployment does not match the approved artifact.
- Update key/signature/source is found untrustworthy.

### 19.2. Rollback Can Reopen the Vulnerability

Returning to a pre-patch artifact can reintroduce the vulnerability. Thus, a rollback decision must consider:

- Are there containment rules to limit exposure?
- Can affected functionality or routes be disabled?
- Is there another patched build/alternative mitigation?
- Does the risk owner approve running the vulnerable version for a bounded period?
- Are monitoring and a deadline to re-remediate in place?

Do not perform blind rollbacks when a threat is actively exploited.

### 19.3. Database/Schema Migration

Code can roll back, but schemas may have changed or data may have been converted irreversibly. Design expand–migrate–contract, backup/restore, and compatibility; do not promise "one-button rollback" for every migration.

### 19.4. Firmware/OS

Firmware updates may not support downgrades, or rollback may wipe configurations. OS/kernels need reboot/lifecycle plans. Read vendor restrictions and have a recovery route before high-risk changes.

## 20. When No Patch Is Available: Zero-Day, End-of-Life, and Compensating Controls

Not every vulnerability has a fix ready. An issue may not yet be confirmed by the vendor, may have a patch not yet backported, or the asset may be EOL.

### 20.1. Temporary Mitigations

- Disable the vulnerable feature/endpoint.
- Block or restrict traffic to affected entry points.
- Network segmentation/egress controls.
- Tighten authentication/authorization for relevant actions.
- Limit file types/payload sizes/inputs.
- WAF/IPS rules with clear test coverage.
- Quarantine the asset or replace with a less exposed instance.
- Monitor logs, indicators, and suspicious behavior.
- Temporary replacement/migration to a maintained component.
- JIT access, restricting process privileges, and reducing blast radius.

These measures **do not automatically turn an asset into patched**. Record status, effectiveness evidence, expiry/reassessment triggers, and owner.

### 20.2. Example Risk Record

```yaml
patch_risk_decision:
  finding_id: "PATCH-RISK-DEMO-01"
  asset_reference: "<opaque-asset-id>"
  advisory_reference: "<vendor-advisory-id>"
  affectedness: "confirmed"
  patch_available: false
  disposition: "mitigated_pending_patch"
  mitigations:
    - "Disable vulnerable endpoint"
    - "Restrict network exposure"
    - "Monitor attempted access"
  verification:
    - "Endpoint cannot be reached from untrusted network"
    - "Monitoring rule and alert tested"
  decision_owner: "<approved-risk-owner>"
  approved_at: "<UTC-timestamp>"
  reassess_on:
    - "Vendor releases a fix"
    - "Exposure or exploit activity changes"
    - "Approved exception expires"
  expiry: "<review-date>"
  residual_risk: "<documented-assessment>"
```

This is an illustrative structure, **not a real record**. The value `patch_available: false` must not be assumed from a single day without notices; it must rely on recorded sources and check timestamps.

### 20.3. EOL: Patch Management Can Become Replacement Management

If the vendor discontinues support and stops releasing fixes, "continuing to patch" may be infeasible. Remediation requirements may be **retire, isolate, migrate, or replace**; accept remaining risk only with authority, scope, expiry, and appropriate compensating controls.

## 21. Operating System Patching: New Packages May Not Be Running Yet

An operating system contains the kernel, system libraries, service daemons, command-line tools, and many packages.

### 21.1. Logical Flow

1. Collect asset/OS/kernel/package inventory.
2. Map security advisories to the distribution and installed package release.
3. Verify package manager sources/trust/signatures.
4. Identify package dependencies, service restarts, and reboots.
5. Test updates on a representative environment.
6. Roll out per HA/availability plan.
7. Verify package installed and **active process/kernel version**.
8. Rescan/verify relevant vulnerabilities, checking services/regressions.
9. Store per-host/instance evidence and handle offline nodes.

### 21.2. Example Information to Distinguish

```text
Installed kernel package: <new-kernel-package>
Running kernel:          <old-running-kernel>
Update action:           package installation completed
Activation status:       pending reboot / not yet verified
Assurance conclusion:    patch installed, not confirmed active
```

If the old runtime kernel is still active, do not close the finding based solely on package inventory.

### 21.3. Linux Distribution Backports

A distro may keep an older upstream version string while adding security fixes to the package revision. Therefore, do not assess solely by upstream version; reference vendor advisories, package release metadata, and runtime readback.

### 21.4. Fleet Management

One patched host does not prove the entire fleet is patched. Specify coverage of active nodes, offline nodes, autoscaling templates, golden images, standby hosts, and rebuild paths. An old golden image can continuously spawn unpatched hosts after the current fleet is updated.

## 22. Container Patching: Replace Immutable Images, Do Not Hot-Fix Inside Pods

For containerized workloads, patches may reside in:

- Base image (OS/runtime).
- JDK/runtime layer.
- Application JAR/WAR.
- Direct/transitive libraries.
- Sidecars, service mesh proxies, and agents.
- Init containers or operators.
- Kubernetes node OS/container runtime.

### 22.1. A Common Safe Workflow

```mermaid
flowchart LR
    ADV["Advisory / finding"] --> SBOM["Inventory + SBOM"]
    SBOM --> SRC["Update source/dependencies/base image"]
    SRC --> CI["Controlled rebuild + tests"]
    CI --> IMG["New immutable image digest"]
    IMG --> STG["Stage + security verification"]
    STG --> CAN["Canary / rolling deployment"]
    CAN --> RUN["Verify running pod image digests"]
    RUN --> EVI["Assurance evidence + close / residual risk"]
```

### 22.2. Anti-Pattern: Updating Packages Inside a Running Pod

Using a shell to update packages inside a running container makes temporary changes, but:

- Changes are lost on pod restart/recreation.
- Not included in a release-managed image digest.
- Hard to audit/test/reproduce.
- Does not fix the base image/template spawning new pods.
- Can create drift against source and SBOM.
- Does not protect other replicas.

**Rebuild the image**, publish an artifact with digest/provenance, and roll out workloads per policy. Special emergency containment, if used, must have an owner, expiry, and subsequent remediation.

### 22.3. Why Scanning the New Image Is Not Enough

A registry scan may report clean for digest X, while pods run digest Y. Kubernetes manifests might use mutable tags. What must be proven:

- Source revision and base digest match.
- Resolved runtime dependencies are updated.
- Image digest X was deployed per specific resource/version.
- Pods/replicas received digest X; no failed rollouts.
- Sidecars/init containers and node components in scope were examined.
- Vulnerability checks/tests for X are appropriate.
- Autoscalers/rollbacks do not redeploy vulnerable digests.

## 23. Patching JDK/JRE and Java Runtimes

The Java runtime can come from a host-installed JDK, container base image, bundled JRE, or managed environment.

### 23.1. Identify the Real Runtime

- Which JDK version/vendor/build does the app run on?
- Is the JRE packaged with the app/JLink image?
- Are there multiple Java processes/instances with different toolchains?
- Does the CI build JDK differ from the runtime JDK?
- Is there a runtime image digest or startup/build metadata?
- Is a service restart or new image rollout needed to activate the update?

### 23.2. Illustrative Example

```text
Repository JDK toolchain target: 21
Build agent JDK:                 21 / <build-A>
Production container JDK:        21 / <build-B>
Security fix included in:        <vendor-approved-fixed-build>
Result:                          compare exact runtime/vendor build,
                                 not only major version "21"
```

Placeholders are pedagogical. **The same major version does not necessarily mean the same patch level**.

### 23.3. Testing After Upgrading Patch Level

- TLS/JSSE, certificates, ciphers, and client connectivity.
- Serialization, date/time, locale, and character encodings.
- Garbage collector/heap behavior, CPU/memory/latency.
- Native libraries, JNI, and cryptographic providers.
- Database drivers, message brokers, and authentication flows.
- Startup/shutdown, health/liveness/readiness.
- Security requirements related to the advisory.
- Compatibility with containers/base image/system libs.

Do not assume a JDK patch release is completely transparent to applications; review release notes and test per business criticality.

## 24. Patching Java Dependencies: Direct, Transitive, and Runtime Classpath

A Spring Boot application typically has many dependencies. Vulnerability scanners may detect a library even if not declared directly in `build.gradle`.

### 24.1. Direct vs Transitive

- **Direct dependency:** declared in the build file.
- **Transitive dependency:** pulled in by another dependency.
- **Runtime dependency:** present on the runtime classpath or in the artifact.
- **Build-time dependency:** Gradle plugin/annotation processor/tooling; has a different attack surface.
- **Optional/dynamic dependency:** may not appear in a static graph.
- **Shaded/relocated dependency:** bytecode repackaged into another artifact with hard-to-recognize package names/versions.

Patch plans must record **actual targets** and dependency resolution paths, rather than changing one declaration and assuming all paths are fixed.

### 24.2. Example Gradle Commands for Analysis, Not Automated Execution

```bash
# Illustrative example in an authorized Java/Gradle repository:
./gradlew dependencies --configuration runtimeClasspath

# Analyze why a library appears on the classpath:
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency example-library

# Run tests after updating dependencies:
./gradlew test
```

The commands above are **examples for learners**; configuration names, plugins, and tasks vary by project. Do not run them on this lesson's workspace. Inspecting the packaged runtime artifact, dependency locks, and version constraints is also necessary.

### 24.3. Conceptual Version Change Example

```kotlin
dependencies {
    // Placeholder; choose a version verified by vendor/advisory.
    implementation("com.example:example-library:<approved-fixed-version>")
}
```

Do not pick a version just because it is "higher" without verifying security advisories, transitive overrides, dependency constraints, and compatibility.

### 24.4. Spring Boot Dependency Management

If a project uses a BOM/dependency management, the actual resolved version may differ from what the developer expects. Patches may be supplied via BOM upgrades, Spring Boot maintenance releases, or controlled overrides. Always inspect the **resolved runtime dependency graph**, packaging, and runtime rollout.

### 24.5. Business Testing After a Dependency Patch

For example, if a JSON parser library is patched: test parsing boundaries, file upload/API requests, serialization, input sizes, and error handling; also test critical business features. If a patch touches authorization middleware or JWT verification, negative tests for invalid tokens/tenant isolation are crucial.

## 25. Patching Databases, Drivers, and Schemas

DBMS patches often affect storage/integrity/availability. Distinguish:

- Database server engine patches.
- Database extensions and procedural runtimes.
- JDBC driver/connection pool patches in applications.
- Schema/data migrations from application changes.
- Client tools, backup agents, and replication components.
- Provider-managed database maintenance.

### 25.1. Risks to Check

- Replication lag, failover, leader election, and connection drops.
- Query planner or SQL behavior changes.
- Backup/restore consistency and recovery.
- TLS/authentication, certificates, and roles.
- Driver/protocol compatibility.
- Transaction isolation, locking, and deadlocks.
- Database encryption/KMS integration.
- Non-rollbackable schema migrations.
- Databases/replicas across different regions.

### 25.2. Example Acceptance Criteria

> After DBMS patching, all production instances/replicas in scope must run the approved active engine build; replication and failover tests must pass; backups must be verified restorable; security-critical queries/transactions must preserve tenant scoping and invariants; no access paths may use an unsupported engine build.

### 25.3. Do Not Conflate "Database Patched" with "Application Fixed"

A new JDBC driver may reduce client-side risk, but does not replace a DB engine patch. A new engine will not fix SQL injection caused by application string concatenation. Map **root cause – component – control – evidence** accurately.

## 26. Patching Firmware, Network Devices, and Specialized Environments

Firmware, hypervisors, and network/OT devices have different risks and recoverability than web applications.

### 26.1. Differences

- Devices may have dual firmware banks or prohibit downgrades.
- Updates require reboots and cause network/service loss.
- HA clusters can shift traffic, but need failover testing.
- Firmware packages must match model, board revision, and vendor signing.
- Some devices have rare maintenance windows or safety constraints.
- Vendors may require intermediate upgrade steps.
- Telemetry of active firmware differs from installed package.
- Control-plane patches can affect routing/policies.
- Air-gapped assets require controlled offline distribution.

### 26.2. In OT/Safety-Critical Environments

Do not apply an "emergency patch immediately" policy without assessing impacts on human safety, industrial processes, or equipment. Coordinate with vendors, operations, and safety owners; use compensating controls during testing/migration. **Security risk and safety/availability risk must be evaluated together**.

## 27. Managed Cloud, SaaS, and Provider Responsibility

For managed services, an organization may not directly control the OS/kernel. Evaluate:

- Which components the vendor patches vs. the customer patches.
- Maintenance window policies, version channels, and upgrade controls.
- How the provider publishes status/maintenance evidence.
- Whether any region/account/service tier remains unupdated.
- Whether there are customer-owned custom extensions, client drivers, or network/IAM configs.
- SLAs/support lifecycles and contractual notification obligations.
- If a vendor patch causes an outage, who is responsible for fallback/rollback?
- Which releases/channels security advisories apply to?

### 27.1. Provider Statements Do Not Replace Scoped Evidence

A provider notice of "security maintenance complete" may apply to a managed DB engine, but does not prove application pods, JDBC drivers, customer-managed OS, or IAM configurations are fixed.

### 27.2. Vendor Evidence

Release/maintenance records, service version metadata, provider attestations, and contractual reports can be collected; evaluate **relevance, environment, timing, asset mapping, and granularity**. When visibility into underlying components is absent, document assumptions/shared responsibility instead of claiming every layer was verified.

## 28. A Patch Is Also a Software Supply-Chain Change

Patches originate from external sources or internal code. Thus, patch management links directly to **software supply chain security**.

### 28.1. Risk Sources

- Counterfeit packages published under vendor-like names.
- Dependency confusion or compromised repository mirrors.
- Update scripts executing with higher privileges than needed.
- Downloads without verifying signatures/certificates or digests.
- Update pipelines holding broad publish/deploy/secrets permissions.
- Rebuilding images from an uncontrolled mutable base tag.
- Automated patch bots modifying branches/workflows/IAM policies outside review.
- New artifacts not matching approved source.
- Toolchain upgrades unexpectedly altering output/provenance.
- Confusing staging and production paths during image promotion.

### 28.2. Steps to Protect Patch Sources

1. Obtain advisories from vetted vendor/maintainer sources.
2. Verify package origin, version/branch, and signature/checksum per package type.
3. Review changelogs and impact/configuration changes.
4. For dependencies/Java, confirm the resolved dependency graph and toolchain.
5. Build in a pipeline with appropriate identity, permissions, and trust boundaries.
6. Store artifact digest, provenance, and test reports alongside source revision.
7. Promote the **exact verified digest**, not a lone mutable tag.
8. Verify artifact identity and active version during deployment.
9. Monitor drift/rollback and prevent reintroduction of old versions.

### 28.3. Do Not Skip Review Just Because It Is a "Security Fix"

A patch script might require root/admin privileges or alter core service configs. Evaluate source, permissions, and impact. **Urgency does not make an unverified source trustworthy.** Controlled emergency workflows can be used, but minimum safety checks and post-review remain necessary.

## 29. Security Requirements and Control Objectives for Patch Management

Some verifiable requirements:

| Requirement ID | Security Requirement | Verification Focus |
| --- | --- | --- |
| **PATCH-REQ-001** | Every in-scope asset must have an owner and reliable version/patch status source | Inventory coverage and scan freshness |
| **PATCH-REQ-002** | Applicable security advisories must be risk-triaged within policy timeframes | Triage timestamps, exposure, and decisions |
| **PATCH-REQ-003** | Do not install patches from unapproved/unverified sources | Repository/package trust checks |
| **PATCH-REQ-004** | Patches must be tested for security fix and business regression commensurate with risk | Test plans and actual results |
| **PATCH-REQ-005** | Deployments must link change approval, artifact/patch identity, and scope | CI/CD, change logs, and digests |
| **PATCH-REQ-006** | Active version must be verified on every relevant asset post-rollout | Runtime/fleet readback |
| **PATCH-REQ-007** | Do not close findings if the patch is not active or unverified in scope | Finding lifecycle and closure review |
| **PATCH-REQ-008** | When no patch exists, there must be a mitigation/risk decision with owner and review trigger | Exception/compensating control evidence |
| **PATCH-REQ-009** | Patch rollouts must have appropriate rollback/recovery and availability criteria | Canary/restore/rollback tests |
| **PATCH-REQ-010** | Do not redeploy vulnerable base images/artifacts post-patch | Registry/template/drift checks |
| **PATCH-REQ-011** | Patch provenance and artifact integrity must be verified before promotion | Signing/digest/verifier evidence |
| **PATCH-REQ-012** | After a security incident, installing a patch does not substitute for compromise assessment | IR investigation and threat hunting |
| **PATCH-REQ-013** | Patch policies/SLAs/exceptions must have owners, versions, scopes, and audit trails | Policy and risk governance review |
| **PATCH-REQ-014** | Reopen/reassess when vendor updates affectedness, exploit activity, or asset exposure | Change-trigger records |

These requirements are only a **sample set**. Tailor them to asset types, impact, verified compliance obligations, and operational capability. No single rigid patching timeline fits all systems.

### 29.1. Control Allocation

Security requirements can be implemented via one or more controls:

- CMDB/EDR/SBOM for asset visibility.
- Advisory ingestion, vulnerability management, and triage.
- Package managers, verified registries, and trusted build pipelines.
- Change approval, canary rollouts, rollback, and backups.
- Host/cluster management, immutable images, configuration drift detection.
- Tests, runtime scanners, package/process-version readback.
- Risk registers, exception workflows, and escalation.
- Audit evidence stores, assurance reviews, and monitoring.

Do not count "having a tool" as "control operating effectively" without proof across specific assets and periods.

## 30. Risk–Control–Evidence Mapping

| Risk Scenario | Control Objective | Control | Evidence |
| --- | --- | --- | --- |
| PM-R01: Internet API uses exploitable dependency | Reduce exposure from affected runtime component | Update dependency + rebuild + deploy | Resolved runtime graph, artifact digest, negative test |
| PM-R02: Package update installed but process still old | Activate patch | Restart/reboot and runtime readback | Active process/kernel version, timestamps |
| PM-R03: Kubernetes still has old pod image | Full rollout coverage | Image replacement + controller reconcile | Per-pod running image digests |
| PM-R04: Old golden image spawns unpatched VMs | Prevent reintroduction | Patch image template + deployment policy | Approved image revision, new-instance test |
| PM-R05: Vendor backport misflagged by scanner | Accurate affectedness decision | Vendor mapping, distro package metadata | Advisory + installed/running release evidence |
| PM-R06: RCE flaw has no fix | Restrict attacks while awaiting patch | Disable feature, segmentation, monitoring | Reachability tests, alert test, exception |
| PM-R07: Patch replaced by malicious package | Update integrity | Verified signed repository/package | Signature/provenance check and source policy |
| PM-R08: Rollout causes major downtime | Maintain availability and recovery | Canary/HA/rollback/backup | SLOs, rollback drill, restore evidence |
| PM-R09: Incompatible DB schema | Protect data integrity | Migration plan, compatibility tests | Test/restore/replication results |
| PM-R10: Transitive library remains vulnerable | Remediate actual runtime classpath | Dependency resolution and packaging review | Dependency graph, binary inspection, rescans |
| PM-R11: EOL component | Avoid unfixable risk | Replace/retire or bounded isolation | Migration plan, exception expiry, retest |
| PM-R12: Revert reintroduces vulnerability | Manage rollback risk | Mitigation + risk authority + follow-up | Rollback decision, exposure control, target date |
| PM-R13: Scanner reports clean due to offline agent | Complete evidence coverage | Asset reconciliation, offline policy | Coverage/agent status, scan timestamp |
| PM-R14: Compromise persists post-patch | Address residual compromise | Incident assessment, credential rotation if needed | IR evidence, containment/recovery records |
| PM-R15: Provider patch not applied to all regions | Shared responsibility coverage | Vendor maintenance mapping | Region/version state, provider attestations |
| PM-R16: Firmware update causes outage | Safety/availability assurance | Vendor-approved staged update | Device versions, failover/recovery results |
| PM-R17: Patch installed from unverified source | Supply-chain integrity | Approved repository & package verification | Signed packages, mirror policy, CI review |
| PM-R18: Finding closed before verification | Prevent false security assurance | Evidence-based closure gate | Reviewer decision, asset-specific readback |

### 30.1. Bind Scope and Point in Time

A risk can span hundreds of assets. Evidence must specify **asset list, time window, relevant version, deployment artifact, test method, and exclusions**. A passing test in staging does not substitute for production runtime evidence.

### 30.2. Independence of Evidence

Three dashboards might all read from the same stale package inventory; they do not provide three independent verifications. Cross-check across layers, e.g., source/registry/pod runtime, or package installed/process running, tailored to the specific risk.

## 31. Test Matrix: Proving the Patch Resolved the Issue

The tests below are examples for designing an assurance plan, not instructions to run live exploits on production systems.

| ID | Condition / Scenario | Expected Outcome |
| --- | --- | --- |
| PM-T01 | Asset/version falls in affected range | Triage accurately identifies affected |
| PM-T02 | Asset has trustworthy vendor backport | Do not conclude vulnerable solely from upstream string |
| PM-T03 | Advisory does not apply to distro/branch | Evidence of "not affected", avoiding wrong patch |
| PM-T04 | Unapproved package source/mirror | Do not install or promote |
| PM-T05 | Tampered package/digest | Signature/integrity verification rejects |
| PM-T06 | Direct dependency upgraded, old transitive remains | Dependency check detects mismatch |
| PM-T07 | Gradle version catalog changed, runtime JAR still old | Readback detects incomplete remediation |
| PM-T08 | Host installed new kernel but has not rebooted | Status remains "installed-not-active" |
| PM-T09 | JVM process not restarted after JDK update | Active runtime check fails |
| PM-T10 | New container image in registry, pods run old digest | Do not close finding |
| PM-T11 | One region/replica not rolled out | Coverage report accurate, remediation remains open |
| PM-T12 | Autoscaling spawns pod from old template | Drift/template test detects |
| PM-T13 | Canary hits severe regression | Rollout stops; rollback/mitigation per plan |
| PM-T14 | Rolling update mixes versions | Versions compatible within bounded window |
| PM-T15 | DB patch alters query/driver behavior | Business invariants and replication tests pass |
| PM-T16 | Firmware patch with failover | Availability/recovery in scope passes |
| PM-T17 | No patch available, endpoint disabled | Reachability check proves mitigation |
| PM-T18 | WAF rule enabled but alternate path bypasses | Test finds limitation; not reported patched |
| PM-T19 | Scanner offline for several days | Dashboard does not treat "no findings" as clean |
| PM-T20 | Finding closed but old artifact redeployed | Reopen/drift alert |
| PM-T21 | Rollback to vulnerable version | Mandatory risk/exception and compensating controls |
| PM-T22 | Deployment artifact digest differs from approved build | Release gate rejects |
| PM-T23 | Patch fix tested in staging, prod config differs | Record scope limitation, require runtime evidence |
| PM-T24 | Dependency update causes authz regression | Cross-tenant/negative authorization tests detect |
| PM-T25 | Patch rolled out via provider-managed service | Corresponding scope/region/status verified |
| PM-T26 | Credential leaked before patching | IR process assesses/rotates rather than just closing |
| PM-T27 | Backup restore recreates service from old snapshot | Patch/drift reconciliation post-restore |
| PM-T28 | Patch build has SBOM but lacks provenance | Do not assert supply-chain claim met |
| PM-T29 | Mitigation exception expires | Triggers escalation/reassessment |
| PM-T30 | Runtime version correct, security check fails | Finding stays open and root cause investigated |

### 31.1. Defining Test Oracles

Each test should state:

- **Preconditions:** asset, version, exposure, test environment.
- **Input/action:** patch deployment, restart, scan, or safe defect test.
- **Expected result:** version/runtime and behavior.
- **Evidence:** logs, package info, image digest, test result, change ID.
- **Exclusions:** untested assets or vulnerability paths.
- **Validity:** correct build, policy, and timestamp.

### 31.2. Do Not Substitute "HTTP 200" for a Security Test

An API still returning HTTP 200 post-patch only proves endpoint availability for one request. If a patch fixes BOLA/IDOR, test a **valid token with a cross-tenant resource** and assert no data disclosure or side effects. If a patch fixes a parsing DoS, test using safe boundary cases and monitoring without causing destructive load on production.

### 31.3. Value of Before/After Testing

Safely reproducing the flaw in a test environment on the old version and proving it no longer occurs on the new version under the same conditions provides strong evidence. However, verify the **exact vulnerability condition**, not simply "old test failed, new passed" due to faulty test setup.

## 32. Case Study: Patching a Dependency in a Java/Spring Boot Money Transfer System

### 32.1. Context

A multi-tenant platform has:

- Customer/employee API in Spring Boot.
- JDK running inside an OCI container.
- Gradle/BOM managing dependencies.
- PostgreSQL for transfers and reports.
- Message broker for payment/export workers.
- Kubernetes deployed across multiple regions.
- Object storage holding export files.
- CI/CD generating signed artifacts and provenance.

A vulnerability scanner detects **a hypothetical serialization library** in the runtime dependency graph. The vendor advisory states an untrusted input handling path can cause severe defects and provides a fixed maintenance release. No real CVE/version needs to be assigned to understand the workflow.

### 32.2. Risk Assessment

| Question | Required Analysis |
| --- | --- |
| Which artifacts actually contain the library? | Resolved graph, SBOM, and binary inspection |
| Is the affected functionality used? | Call paths, data flow, configuration, tests |
| Where does input originate? | Public API, message broker, vendor callbacks |
| What is the impact? | Confidentiality/integrity/availability of payments and PII |
| What mitigations exist? | Input caps, route controls, WAF, authentication/segmentation |
| Is the patch release suitable? | Vendor advisory, BOM compatibility, transitive resolution |
| Deployment exposure? | Instances/regions, canary, workers, legacy deployments |
| When can rollout happen? | Risk, change window, SLOs, active exploit evidence |
| Who decides? | App owner, security/risk owner, release authority per policy |

### 32.3. Patching Plan

1. Create finding/advisory record and list of affected artifacts.
2. Confirm fixed release from a trusted vendor source.
3. Update Gradle/BOM dependency constraints appropriately.
4. Rebuild in a protected pipeline; generate new SBOM and artifact digest.
5. Run unit/security/integration/regression tests; check serialization and tenant authorization.
6. Test message-worker and external provider callback paths.
7. Deploy to staging and measure latency, resource usage, and log anomalies.
8. Production canary with defined rollback gates.
9. Roll out across the fleet including API, workers, standby/regions.
10. Read back running image digests and runtime dependency evidence.
11. Rescan or verify safe behavior within scope.
12. Store release/test/rollout evidence; close finding upon verification.

### 32.4. Discovery During Execution

The deployment team updated the BOM and built a new API container, but the **export worker** used a different image still bundling the old library version. If the dashboard only measures the API, patch coverage is misreported.

Remediation: expand asset inventory and requirement scope, build a new worker image, inspect output/digest, verify job consumer paths, and read back versions on deployed workers.

### 32.5. Example Before/After Status

```text
Finding:  PATCH-CASE-007 (training example)
Advisory: vendor-advisory-ref (placeholder)

Before:
  report-api:        affected, image digest A
  export-worker:     affected, image digest B
  payment-worker:    not assessed

After API rollout:
  report-api:        active patched digest C, tests pass
  export-worker:     still affected, digest B
  payment-worker:    unknown

Conclusion:
  PARTIAL — do not close finding for full service scope.

After worker triage and rollout:
  report-api:        verified patched
  export-worker:     verified patched
  payment-worker:    affectedness documented with evidence
  residual risks:    review remaining limits and threat history
```

These digests, advisory references, and conclusions are hypothetical, not real deployment data.

### 32.6. Do Not Skip Incident Analysis

If scanners/telemetry or threat intelligence suggest prior exploitation before patching, the team must review logs, access, credentials, affected data, and potential persistence per the incident process. Installing a patch does not erase prior impacts.

### 32.7. Finding Closure Criteria

- Correct advisory/root cause and affected versions.
- Source-to-build-to-deployed digest mapping exists.
- Both API and worker/batch paths in scope addressed.
- Regression/security tests have clear outputs and environments.
- Running versions/digests verified across all relevant instances.
- No remaining old instances/templates in scope, or transparent exception documented.
- Signs of pre-patch compromise addressed if present.
- Remaining risks/exceptions have owners, scopes, and expiries.
- Reviewer closes the finding based on evidence, not just a commit merge.

## 33. Claim–Argument–Evidence: From "Installed" to "Verified"

A claim can be written as:

> **CLAIM-PATCH-001:** All production workloads within the report-processing scope of the money transfer service have activated the fix for advisory A, and evaluated input processing paths no longer exhibit the relevant flaw within the defined testing scope.

### 33.1. Argument

1. Asset inventory covers relevant APIs/workers, images, and regions.
2. Advisory/fix mapping confirms the package/version requiring update.
3. Build pipeline produces the fixed artifact from approved sources.
4. CI tests and security-specific tests exercise affected code paths.
5. Release rollout delivers the right digest to each deployment.
6. Runtime readback confirms the active version across all in-scope replicas.
7. Scanner/tests/telemetry find no vulnerable condition per defined methods.
8. Exceptions/unknowns are documented; owners decide residual risk.

### 33.2. Required Evidence

| Evidence ID | Artifact | Supported Claim |
| --- | --- | --- |
| EV-P01 | Asset/component inventory snapshot | Population assets in scope |
| EV-P02 | Vendor advisory + affected/fixed mapping | Fix selection appropriate |
| EV-P03 | Dependency graph/SBOM | Component version resolved |
| EV-P04 | Commit review + CI build logs | Approved implementation process |
| EV-P05 | Immutable artifact digest/provenance | Artifact identity/source trace |
| EV-P06 | Security & regression test results | Behavior validated in test scope |
| EV-P07 | Change/deployment record | Rollout decision/time/environment |
| EV-P08 | Per-instance runtime version/image digest | Patch active on target fleet |
| EV-P09 | Relevant rescan/negative test | Residual vulnerable condition checked |
| EV-P10 | Exception/retest/risk-owner decision | Limitations and unresolved risks |

### 33.3. Design Effectiveness vs. Operating Effectiveness

- **Design effectiveness:** suitable policy, process, owners, risk triage, approvals, rollout, and evidence requirements exist.
- **Operating effectiveness:** the process **actually runs** for the population, advisories, assets, and assessment period; readbacks, tests, exceptions, and event logs exist.

Having a policy stating "critical patches within X days" does not prove all assets complied. **Actual tickets, timestamps, runtime data, and coverage** are required.

### 33.4. Sample YAML Evidence Record

```yaml
patch_assurance:
  assessment_id: "PATCH-DEMO-001"
  module: "SECURITY_SECURITY_ASSURANCE"
  advisory:
    reference: "<vendor-advisory-id>"
    source: "<approved-advisory-reference>"
    assessed_at: "<UTC-timestamp>"
    affected_component: "<package-or-product>"
    affected_versions: "<vendor-defined-range>"
    fixed_release: "<verified-fixed-build>"
  scope:
    service: "transfer-reporting"
    environment: "production"
    regions: ["<region-A>", "<region-B>"]
    affected_assets:
      - "<api-workload-id>"
      - "<export-worker-id>"
    out_of_scope: []
  risk:
    initial_assessment: "<risk-reference>"
    exploited_status: "<confirmed-unknown-or-not-applicable>"
    urgency_policy: "<risk-based-policy-id>"
    owner: "<risk-owner>"
  change:
    id: "<change-id>"
    approved_at: "<UTC-timestamp>"
    source_commit: "<reviewed-commit>"
    build_run: "<ci-run-id>"
    artifact_digest: "<sha256-value>"
    deployment_id: "<release-id>"
  verification:
    - check: "runtime-deployed-digest"
      assets: ["<api-workload-id>", "<export-worker-id>"]
      result: "pending"
      evidence: "<runtime-evidence-reference>"
    - check: "security-regression"
      result: "pending"
      evidence: "<test-report-reference>"
    - check: "affectedness-revalidation"
      result: "pending"
      evidence: "<scanner-and-vendor-evidence>"
  limitations:
    - "<untested-input-path>"
  residual_risk:
    status: "not_assessed"
    exception: null
    review_trigger: "Exposure, advisory or deployment changes"
  evidence_provenance:
    collected_at: "<UTC-timestamp>"
    collector: "<authorized-assessor>"
    integrity_reference: "<managed-evidence-id>"
  conclusion: "insufficient_evidence"
```

This template **intentionally uses placeholders and `pending`**, not representing real results. Never record tokens, keys, raw PII, or exploit payloads in evidence records.

### 33.5. Conclude Only Within Proven Scope

If a region is under maintenance, a worker is offline, or an artifact is untested, conclude **partial/insufficient evidence**, never 100% patched. A security fix may have sufficient production evidence without independent exploit simulation if alternative methods are justified and the risk owner accepts the limitation.

## 34. Metrics: Measuring Patch Management Effectiveness

| Metric | Meaning | Common Pitfalls |
| --- | --- | --- |
| Asset inventory coverage | Do we know the assets needing patches? | Missing shadow/offline assets |
| Affected assets identified | Know scope of advisory/finding | Scanner misses runtime components |
| Patch adoption by severity/exposure | Measure progress by risk | Counting "downloaded" instead of "active" |
| Active patch coverage | Running versions verified | Measuring only installed packages |
| Mean/median time-to-remediate | Speed of resolving findings | Inconsistent start/end clocks |
| High-risk overdue findings | Backlog needing escalation | Incomplete accounting of exceptions |
| Verified mitigations pending patch | Coverage before fix exists | WAF rule exists but bypass untested |
| Rollback/reopen rate | Quality of rollout and verification | Low rollback is not always safe |
| Patch-caused incidents/downtime | Operational risk | Under-reporting hides failures |
| Reintroduced vulnerable versions | Drift and golden-image risk | Not measuring auto-scaling/restores |
| Exception expiry compliance | Governance of residual risk | Accepted exceptions counted as patched |
| Evidence freshness | Do tests/status reflect current runtime? | Fresh scan on wrong scope |
| Missing/offline scan population | Blind spots | Dashboard drops from denominator |
| EOL assets with approved treatment | Risk without vendor fix | "Isolated" unverified |
| Release artifact digest match rate | Source-to-deploy traceability | Mutable tags distort mapping |
| Vulnerability recurrence/escape | Feedback into SDLC and architecture | Zero detection does not mean zero risk |

### 34.1. How Is Patch Coverage Calculated?

Conceptual example:

```text
Verified Patch Coverage =
  Affected assets with active fix confirmed
  and required verification evidence
  -------------------------------------------
  Total inventoried affected assets in scope
```

When the denominator misses offline assets or unknown affectedness, coverage is meaningless. Reports should separately display **unknown, not assessed, mitigated, exempted, installed-not-active, verified patched**.

### 34.2. Patching SLAs

SLAs may define remediation times by risk class and exposure, but must specify start times (advisory ingestion/confirmed exposure), completion criteria (verified active fix), handling of maintenance windows, and exception approvals. Do not turn SLAs into a race to "close tickets early" by skipping verification.

### 34.3. Reviewing Production Impact

If patching is fast but causes severe outages, the program needs to improve preflight, canary, rollback, and coordination. If patching is too slow due to fear of disruption, improve immutable deployment, test automation, HA, and architecture—not just lecturing operators.

## 35. Roles and Responsibilities in Patch Management

| Role | Responsibility |
| --- | --- |
| **Asset/Service Owner** | Inventory, business impact, prioritization, and runtime status |
| **Security/Vulnerability Management** | Advisory ingestion, threat/risk triage, coverage, and follow-up |
| **Engineering/Developers** | Code/dependency fixes, compatibility, tests, and builds |
| **Infrastructure/Endpoint Operations** | OS/kernel/firmware/endpoint deployment, reboots, and fleet coverage |
| **Platform/SRE** | Container/node/cloud rollout, availability/monitoring, rollback |
| **DBA/Data Platform** | DB engine/driver patches, replication, backup/restore, schemas |
| **Release/Change Manager** | Change approval, scheduling, release traceability |
| **Supply Chain Security** | Package provenance, image signing, dependency integrity |
| **QA/AppSec** | Security-specific and regression acceptance tests |
| **SecOps/Incident Response** | Exploitation signals, containment, credential/compromise assessment |
| **Risk Owner** | Exception and time-bound residual risk decisions |
| **Internal Audit/Assessor** | Independent assessment of design and operating evidence |
| **Vendor/Cloud Owner** | Shared responsibility, maintenance evidence, provider communications |

One person may hold multiple roles in a small organization, but high-impact changes require **appropriate approval and independent review**; never let the same actor self-accept risk and self-certify all tests passed without oversight.

## 36. Common Mistakes and Misconceptions

| Misconception | Why It Is Wrong | Improvement |
| --- | --- | --- |
| Patching is only for Windows/OS | Apps, libraries, firmware, and cloud also need it | Inventory the entire software stack |
| Every update is a security patch | Updates may just be features/changes | Check advisory/root cause |
| Newer version always means fixed | Backport/fork/branch semantics differ | Vendor package status and fix mapping |
| High CVE means system is definitely exploitable | Depends on affectedness, exposure, controls | Risk-based triage |
| No CVE means no patch needed | Internal authz/logic findings are still security risks | Accept findings from SDLC/audits |
| Clean scanner means 100% patched | Offline assets or incomplete SBOMs may exist | Runtime readback and coverage |
| Package installed means patch active | Process/kernel may still run old code | Restart/reboot + active version |
| Changing Gradle version is enough | Runtime artifact/deploy has not changed | Resolved graph, digest, and rollout |
| Building a new image means prod is patched | Old pods may still be running | Per-pod digest verification |
| Registry scanning suffices for Kubernetes | Does not reflect actual deployed state | Deployment/runtime inspection |
| Patching only APIs, skipping workers | Shared libraries may be in batch/workers | Full asset/dependency mapping |
| WAF rule means patched | Only a mitigation with bypass risks | Record true status, plan fix |
| Patching removes all post-exploit consequences | Credentials/data/persistence may remain | Incident/forensics assessment |
| Rollback is always safe | May reopen the vulnerability | Risk-aware rollback/mitigation |
| If DB is not rolled back, no backup needed | Data migration can corrupt data | Backup/restore evidence |
| Provider patched means everything is safe | Customer configs/drivers/apps remain | Shared responsibility |
| Firmware updates do not need testing | Downtime/safety/HA risks | Vendor guidance and staged rollout |
| Green CI means security fix verified | Tests may miss vulnerable paths | Specific acceptance tests |
| Change approved means implemented | Approval does not equal deployment | Release/run evidence |
| Ticket closed means risk gone | May lack verification or exception | Evidence-gated closure |
| "No exploit detected" means not exploited | Logging and detection have limits | Risk-based incident assessment |
| Installing packages from random hotfix emails | Supply-chain compromise | Verified vendor source/signature |
| "100% compliant" without a denominator | Hides shadow/offline/EOL assets | Publish population/exclusions |
| Emergency patch skips all controls | Can install malware or cause outages | Minimum checks and post-review |

## 37. Patch Management Checklist for Assessors

### 37.1. Understanding the Patch and Scope

- [ ] Correct defect, risk/advisory, and affected components identified?
- [ ] Patch, mitigation, update, upgrade, and risk acceptance distinguished?
- [ ] Asset/software inventory covers hosts, apps, workers, nodes, containers, and regions?
- [ ] Trustworthy source/owner, affected range, vendor backport, and fixed build available?
- [ ] Exposed paths, privileges, criticality, and exploit evidence analyzed?
- [ ] SLA/risk prioritization, exceptions, and change owners defined per policy?

### 37.2. Installation and Deployment Controls

- [ ] Patch source/package signature/digest verified?
- [ ] Dependencies, runtime, OS/firmware/DB compatibility evaluated?
- [ ] Preflight, backup, and recovery/rollback plans tailored to system type?
- [ ] Security-specific and business regression tests run before production?
- [ ] Canary/rolling/maintenance rollouts have gates and telemetry?
- [ ] IAM/secrets/deployment privileges follow least privilege?
- [ ] Patches managed for images/golden templates, not just current instances?
- [ ] Restart/reboot/activation handled per vendor guidance?
- [ ] Controlled rollback does not reopen risk beyond accepted limits?

### 37.3. Verification and Evidence

- [ ] Active/running version evidence tied to asset identity?
- [ ] Source-to-build-to-deployed digest mapping available when applicable?
- [ ] Resolved dependencies and binary/runtime free of affected versions?
- [ ] Scanner/advisory mappings checked for backports and false positives?
- [ ] Tests covering vulnerability and security invariants have valid preconditions?
- [ ] No-regression checked for authn/authz/data integrity/availability?
- [ ] Coverage includes all replicas, workers, regions, standby, and templates?
- [ ] Evidence records source, collector, timestamp, build/config/version, and scope?
- [ ] Offline/unknown/not-assessed assets reported separately, not counted as patched?
- [ ] Findings closed only after readback and reviewer verification?
- [ ] Remaining mitigations/exceptions have owner, expiry, and reassessment trigger?
- [ ] If compromise signs existed, incident assessment completed per scope?
- [ ] Evidence stored securely without unnecessary tokens/secrets/PII?

### 37.4. Continuous Operations

- [ ] Patch status and fleet drift monitored post-rollout?
- [ ] Golden images, rollback pipelines, and autoscaling prevented from reintroducing old versions?
- [ ] New advisories/asset exposure changes trigger new triage?
- [ ] Vendor EOL/unsupported packages have migration plans?
- [ ] Metrics separate installed, active, verified, mitigated, exception, and unknown?
- [ ] Design effectiveness and operating effectiveness evaluated separately?
- [ ] Risk documentation, runbooks, tests, and lessons learned updated?

Checklists only standardize questions. **Evidence and scoped decisions** support assurance conclusions.

## 38. Practice Exercises

**Exercise 1 — Definitions.** Write a definition of a patch and explain three cases: security patch, functional bug fix, and mitigation; state what must not be inferred from each.

**Exercise 2 — Terminology.** Distinguish patch, update, upgrade, hotfix, backport, and replacement using an example of a Java application on an LTS version.

**Exercise 3 — Affectedness.** A scanner detects a vulnerable library in an SBOM; code search shows the application does not call the vulnerable API. Present the missing evidence required before concluding "not affected".

**Exercise 4 — Vendor Backport.** An OS vendor backported a security fix, but the upstream version string looks old. Describe how to reconcile package revision, advisory, and runtime evidence.

**Exercise 5 — Active Kernel.** A host installed a new kernel package, but `uname` shows it still runs the old kernel. Identify the patch state, next actions, and evidence required to close the finding.

**Exercise 6 — Java Runtime.** The build uses a new JDK, but production pods use a base image with an older JDK build. Map the chain from build toolchain to runtime deployment and define test criteria.

**Exercise 7 — Gradle Transitive.** A library is pulled in by two different dependencies. Design how to find the resolved runtime graph, apply override/BOM, and verify no vulnerable version remains.

**Exercise 8 — Container.** The image digest was updated in the registry, but an old ReplicaSet still serves traffic. Propose rollout/monitoring and full-fleet closure criteria.

**Exercise 9 — Canary.** A security patch causes CPU spikes in the canary. Draft a go/no-go policy covering exploit risk, SLOs, mitigation, rollback, and risk owner.

**Exercise 10 — Database.** An engine patch requires a restart and changes the query planner. Design backup/restore, replication, driver compatibility, and business invariant tests.

**Exercise 11 — Zero-Day.** The vendor has not released a patch for a vulnerable public upload endpoint. Propose containment, monitoring, affectedness, exception expiry, and recheck triggers.

**Exercise 12 — WAF Mitigation.** A WAF blocks an exploit pattern, but a direct internal API remains reachable. Write an assurance note and how to test bypasses safely.

**Exercise 13 — EOL Component.** A network device is EOL and no longer receives security support. Plan retirement/replacement or approved isolation and failover testing.

**Exercise 14 — Patch Source.** The team receives an email containing an "urgent security patch" from an unknown source. Build a process to verify vendor/source/signature and emergency change policy.

**Exercise 15 — Supply Chain.** A patch PR is merged, but the CI build lacks provenance and containers deploy via mutable tags. Write the controls and evidence needed to prove the right artifact.

**Exercise 16 — Incident Response.** Signs indicate an attacker exploited the flaw before patching. Explain why patching does not automatically remove persistence, leaked credentials, or exfiltrated data.

**Exercise 17 — Assurance Case.** Build a Claim–Argument–Evidence case for "all report-processing workloads have activated the fixed dependency", separating staging/prod/worker/region scopes.

**Exercise 18 — Metrics.** A report claims "97% servers updated" without distinguishing reboot/active version. Design the denominator and new statuses to measure verified patch coverage.

**Exercise 19 — Restore Drift.** After restoring an old VM snapshot, the system reverts to a vulnerable patch level. Design automation to control reintroduction and retesting.

**Exercise 20 — Risk Decision.** A patch has high security impact, but the next maintenance window is weeks away. Present risk-based escalation, interim mitigation, evidence, and owner approval.

**Exercise 21 — Scanner Mismatch.** Container scan reports no findings, but the production process still uses an affected embedded library. List inventory sources and how to verify assumptions.

**Exercise 22 — Vendor-Managed Service.** A cloud provider claims a service is patched in some regions; the application still uses an old driver. Delineate shared responsibility and evidence per layer.

**Exercise 23 — Security Regression.** An authentication library patch breaks session revocation. Design tests for expired tokens, disabled accounts, cross-tenant authorization, and rollback options.

**Exercise 24 — Finding Closure.** A developer bumps a version in `build.gradle` and closes the ticket. Explain why this is insufficient and list the artifacts/tests/runtime evidence needed before a reviewer closes it.

**Exercise 25 — Capstone Exercise.** Choose a service with an API, worker, DB, and container; design an end-to-end patch cycle covering risk triage, canary, active version verification, rollback, evidence, metrics, and residual risk.

## 39. Conclusion

A **patch** is a change intended to fix a specific defect or issue in software, firmware, or a system component; a **security patch** aims to remediate weaknesses affecting security objectives. Patches may be distributed as packages, dependency releases, application updates, container images, firmware, or provider-side maintenance. Distinguish **patch** from **update/upgrade**, **hotfix**, **backport**, **mitigation/workaround**, **replacement**, and **risk acceptance**, as each change produces different evidence and risk reduction levels.

In **SECURITY_SECURITY_ASSURANCE**, a "patched" conclusion is valid when you can trace **risk/advisory → affected asset/component → trusted fix → tested change → deployed artifact/package → active runtime version → security/regression verification → residual risk and finding closure**. An announced, downloaded, disk-installed, code-merged, or registry-pushed patch **does not prove** it is active across all instances. Evidence must state the **asset, service, environment, region, version/build/digest, timestamp, verification method, scope, and limitations**. Whenever advisories, exposure, topology, dependencies, or deployments change, conclusions must be reassessed to sustain continuous security assurance in development and operations.

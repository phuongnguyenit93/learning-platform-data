# Distinguishing Artifact Storage from Vulnerability Scanning or Component Blocking

## 1. The Problem: Does Entering Nexus Equal Being Safe?

An organization uses **Sonatype Nexus Repository** to store and distribute Maven, npm, Docker, NuGet, and build artifacts. CI publishes internal libraries, proxies dependencies from public registries, and deployments pull packages through group repositories. After an audit, the team discovers that several stored packages contain critical CVEs or disallowed licenses.

The team needs to clarify: Does Nexus automatically scan every file upon upload? Does a valid checksum prove a package is safe? Can proxies block dangerous dependencies before builds download them? Are older components cached prior to enabling controls automatically quarantined? Does staging replace a scanner? Does a policy violation automatically fail CI?

There are three distinct functional areas:

1. **Artifact storage and distribution:** Nexus Repository stores components/assets, manages repositories, metadata, access, and distributes to clients.
2. **Security intelligence and policy evaluation:** Sonatype IQ Server evaluates components for vulnerabilities, licenses, policies, and certain supply chain risks.
3. **Enforcement and release governance:** Repository Firewall enforces policies/quarantine on configured proxies; Staging/Build Promotion controls moving artifacts across repositories per release workflows.

These capabilities can integrate, but they are not automatically synonymous. A successful upload proves only that the request was accepted under current permissions and storage policies. It does not prove the file lacks vulnerabilities, contains no malware, complies with licenses, or was built from trusted sources.

This lesson belongs to the **Supply Chain** chapter of the module on operating Sonatype Nexus Repository to manage, distribute, and control artifacts in build/release pipelines. The topic is **distinguishing artifact storage from vulnerability scanning or component blocking**.

After this lesson, you will be able to:

1. Distinguish repository storage, component intelligence, vulnerability scanning, policy evaluation, quarantine, and staging.
2. Explain what Nexus Repository proves and what it does not prove on its own.
3. Identify the roles of IQ Server and Repository Firewall.
4. Distinguish proxy enforcement from controls on artifacts uploaded to hosted repositories.
5. Understand why new components can be quarantined while pre-existing components are only audited.
6. Design pipelines with gates for source, build, scan, publish, promotion, and deploy.
7. Distinguish repository access errors from policy violations.
8. Handle exceptions, waivers, re-evaluation, and remediation.
9. Use hashes, signatures, SBOMs, and provenance for their intended purposes.
10. Verify that violating components are genuinely blocked at the configured enforcement point.

> Feature names, editions, licenses, minimum versions, and integration capabilities depend on product/deployment. Before configuring production, verify Sonatype documentation for your exact Nexus/IQ Server version. Do not infer that every Nexus instance includes IQ Server or Repository Firewall.

## 2. What Does an Artifact Repository Do?

### 2.1. Role of Nexus Repository

Nexus Repository is an artifact management system. It provides format/protocol-specific repositories for producers to publish, consumers to resolve/download, operators to manage metadata/permissions, and proxies to cache from upstreams.

Typical capabilities:

- Hosted repositories receive internal artifacts.
- Proxy repositories access and cache content from remote repositories.
- Group repositories aggregate members so clients use a single endpoint.
- Repository formats supply metadata/APIs tailored to Maven, npm, Docker, PyPI, NuGet, Raw, and other ecosystems.
- Security/RBAC controls who can read, upload, browse, or administer.
- Blob storage and databases retain content alongside metadata.
- Logging/auditing supports investigating access and changes.

### 2.2. What a Successful Upload Does Not Prove

Suppose CI pushes a Maven JAR into hosted and receives HTTP 201/200:

~~~text
com.acme:payment-core:4.2.0
~~~

This does not prove the JAR has no exploitable code, no transitive dependencies with CVEs, compatible licenses, non-malicious packages, source from an approved commit, builds on a trusted runner, or authorization for production deployment.

Nexus can record components/assets and metadata/checksums. Dependency risk evaluation requires intelligence/scanners/policies; origin verification requires provenance/signatures; release decisions require quality gates and promotion.

### 2.3. Storage, Integrity, and Security Are Three Separate Questions

| Question | Appropriate Mechanism | What That Mechanism Does Not Prove on Its Own |
| --- | --- | --- |
| Can the file be stored and downloaded via the repository? | Nexus Repository | That the file is vulnerability-free |
| Do bytes match the reference digest? | SHA-256/checksum verification | Who created the file or whether it is safe |
| Is the artifact tied to a signer/source? | Digital signatures, provenance, attestations | That all vulnerabilities have been detected |
| Does the component have CVEs/license/policy violations? | IQ Server/component intelligence/scanner | That the artifact was built from trusted source |
| Is it permitted in proxies/builds/releases? | Policy evaluation and enforcement | That all risk is eliminated |
| Did the release candidate pass testing? | Staging/build promotion and CI gates | That no unknown vulnerabilities exist |

A file can be accurately stored by Nexus, match its checksum, and carry valid provenance while still containing a critical CVE. There is no contradiction: each control answers a different question.

## 3. Vulnerability Scanning, Component Analysis, and Policy Evaluation

### 3.1. Vulnerability Scanning

Vulnerability scanning analyzes a component or application to identify dependencies with known vulnerabilities. Outputs may include component identity/version, CVE/advisory, severity or risk rating, fixed versions, direct vs. transitive status, and impacted application scope.

Results depend on vulnerability data, component recognition capabilities, dependency graphs, scanner version, and evaluation timing. No scanner proves software is completely vulnerability-free, especially against zero-days or unrecognized components.

### 3.2. Component Intelligence Is Broader Than CVEs

Supply chain evaluation may consider licenses, policy-banned components, namespace/package confusion, anomalous release integrity, components flagged as malicious, provenance/owners, and review status. Thus, vulnerability scanning is a subset of component analysis, not an umbrella term for all supply chain controls.

### 3.3. Policy Evaluation

Policies convert component findings into decisions under organizational rules.

| Condition | Example Action |
| --- | --- |
| CVSS/risk exceeds threshold | Warn or fail by stage |
| License on deny list | Fail build/release |
| Component flagged malicious | Quarantine/block |
| Integrity rating under investigation | Quarantine or review |
| Unrecognized component | Warn/fail per risk appetite |
| Component has valid waiver | Allow within waiver scope and timeframe |

Scan findings alone do not automatically mean requests are blocked. Policies, actions, stages, and integrations enforcing the decision are required.

### 3.4. Policy Actions Work Only When Integrations Handle Them

Policy actions instruct integrated tools how to react. Warn may mark a build unstable; fail may halt a pipeline. If plugins/APIs/scripts do not receive and act upon evaluation outcomes, a policy failure in IQ Server will not necessarily fail an external job on its own.

Check evaluation, application/organization, stage, action, integration, and job exit codes. See [Sonatype Policy Actions](https://help.sonatype.com/en/policy-actions.html).

## 4. Repository Firewall: Enforcement on Proxy Repositories

### 4.1. What Does Repository Firewall Add?

Repository Firewall integrates with Nexus Repository to evaluate components when dependencies are accessed through protected proxies. Per configuration, policy-violating components can be quarantined so they cannot be downloaded through that proxy until reviewed/waived or the policy issue is resolved.

It is not another name for repository storage. It uses intelligence/policies and enforcement to control components entering dependency flows.

Sonatype describes Repository Firewall for Nexus Repository Pro/Pro+ with corresponding entitlements; IQ Server/license and minimum version requirements vary by deployment. Current requirements tables list IQ Server 208+ and Nexus 3.97.0 for Pro+ self-hosted; Pro self-hosted has different thresholds and requires a separate Firewall entitlement. Verify the requirements table before configuring. See [Repository Firewall](https://help.sonatype.com/en/repository-firewall.html).

### 4.2. Protected Proxy Flow

~~~mermaid
flowchart TD
  C["Maven / npm / Docker client"] --> P["Nexus proxy repository"]
  P --> E["Repository Firewall / IQ policy"]
  E --> D{"Policy decision"}
  D -->|"Allowed"| U["Fetch/cache component"]
  U --> C
  D -->|"Violation"| Q["Quarantine component"]
  Q --> X["Client cannot download via proxy"]
  Q --> R["Security review / waiver"]
  R --> A["Re-allow if approved"]
~~~

This is a high-level flow. Exact endpoints, evaluation timing, and responses depend on format, Nexus/IQ versions, and Capability/Quarantined settings.

### 4.3. Enforcement Must Be Enabled per Proxy

Per Sonatype best practices, enforcement is the primary use case for Repository Firewall. IQ Server manages policies; the capability must be configured and enabled, and the Quarantined option selected for each proxy repository to protect.

A deployment may involve:
1. Connecting Nexus to IQ Server.
2. Valid Firewall license/entitlement.
3. Selecting repositories to protect.
4. Defining policies in IQ Server.
5. Enabling enforcement/quarantine on proxies.
6. Granting integration service accounts required evaluation permissions.
7. Testing new components with known policy outcomes.

Simply installing a license or connecting IQ Server does not prove every proxy is protected. Check each repository individually.

### 4.4. New Components vs. Pre-Existing Components

Sonatype highlights an important distinction:
- Components already in a repository when Firewall is enabled are audited to generate risk reports.
- New policy-violating components are quarantined per configuration.
- Existing components are not automatically quarantined solely because an audit detects newly flagged risks.

This avoids breaking builds relying on legacy components. However, organizations must maintain a separate vulnerability backlog remediation plan; audited status does not mean safe.

See [Repository Firewall Best Practices](https://help.sonatype.com/en/repository-firewall-best-practices.html) and [Getting Started](https://help.sonatype.com/en/repository-firewall-getting-started.html).

### 4.5. What Does Quarantine Mean?

When a component violates open-source policy, Repository Firewall can place the component in quarantine. Quarantined components cannot be downloaded through protected proxy repositories. Requesters receive errors with details; security teams review violations on the Firewall dashboard.

Quarantine does not necessarily delete components from blob stores or erase metadata. It is an enforcement state preventing clients from receiving the component via the proxy under policy.

If a component is reviewed and the risk accepted, security can waive the violation per workflow so the component becomes downloadable again. Waivers require rationale, owner, scope, expiry/review date, and approval evidence.

See [Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html).

## 5. Staging and Build Promotion: Controlling the Release Lifecycle

### 5.1. Staging Solves a Different Problem

Staging moves components between hosted repositories to manage release candidates across stages:

~~~text
maven-incoming
    |
    v
maven-uat
    |
    v
maven-releases
~~~

Nexus Staging helps organize builds into logical groups, apply rules to builds, control visibility by stage, and promote or discard candidates. This feature is available only in Sonatype-supported entitlements/editions; it is not present in all deployments by default.

See [Sonatype Staging](https://help.sonatype.com/en/staging.html) and [Staging Concepts](https://help.sonatype.com/en/staging-concepts.html).

### 5.2. Staging Is Not a Vulnerability Scanner

Staging answers which artifacts/builds are in which stage, which build candidates passed tests, which batches can be promoted to UAT/production, and whether failing builds can be discarded.

Scanners/IQ policies answer whether a component has CVEs/license/policy violations, whether risk exceeds thresholds, and whether to fail, warn, or quarantine.

Both mechanisms complement each other. A build can pass unit tests yet fail a security gate. A component passing policy evaluation can still fail functional/integration tests.

### 5.3. Release Candidate Workflow

~~~mermaid
flowchart LR
  B["Build and test"] --> I["Hosted: incoming"]
  I --> V["Security / license / provenance checks"]
  V --> D{"Quality gates passed?"}
  D -->|"No"| X["Hold / remediation"]
  D -->|"Yes"| U["Hosted: UAT"]
  U --> T["Acceptance tests"]
  T --> P{"Release approval?"}
  P -->|"No"| X
  P -->|"Yes"| R["Hosted: production releases"]
  R --> C["Consumer group / deployment"]
~~~

CI/CD or release managers orchestrate promotion. Nexus supports moving components/builds between hosted repositories; scanners, test runners, and approval systems must be wired into the workflow.

### 5.4. Do Not Use Groups as Default Staging Destinations

Groups are typically unified read endpoints. Staging/promotion happens between hosted repositories via supported features and APIs. Do not treat a group as a release stage or assume uploading/promoting through a group creates a lifecycle gate.

## 6. Combining Storage, Scanning, and Enforcement in Pipelines

### 6.1. Multi-Gate Artifact Lifecycle

A mature supply chain may include:
1. Source review and dependency declarations.
2. Dependency resolution from approved proxies/repositories.
3. Component analysis and policy evaluation.
4. Build and testing.
5. Verifying artifact outputs, checksums, signatures, and provenance.
6. Publishing to incoming/staging hosted repositories.
7. Scanning/evaluating release candidates.
8. Promoting through UAT/releases per policy.
9. Deployment and continuous monitoring.
10. Tracking new advisories and addressing released components.

Not every gate lives inside Nexus. CI, source control, IQ Server, scanners, signing systems, registries, and deployment platforms all participate.

### 6.2. Responsibility Diagram

~~~mermaid
flowchart TD
  SRC["Source control / dependency files"] --> CI["CI build runner"]
  CI --> PROXY["Nexus proxy/group"]
  PROXY --> FW["Repository Firewall / IQ"]
  FW -->|Allowed| DEP["Resolve dependencies"]
  FW -->|Quarantined| STOP["Stop download / review"]
  DEP --> BUILD["Build, test, scan"]
  BUILD --> IN["Nexus hosted incoming"]
  IN --> EVAL["IQ / policy evaluation"]
  EVAL -->|Fail| HOLD["Hold / remediate"]
  EVAL -->|Pass| STAGE["Staging / UAT"]
  STAGE --> PROMOTE["Promote to release hosted"]
  PROMOTE --> PROD["Consumer / deployment"]
~~~

### 6.3. Division of Responsibilities

| Component | Primary Responsibility |
| --- | --- |
| Nexus Repository | Storage, metadata, proxy/cache, access, and distribution |
| Repository Firewall | Enforcement/quarantine of new components on protected proxies |
| IQ Server | Component intelligence, policies, evaluations, and reporting |
| CI/CD | Orchestrating builds/tests/scans, handling actions, and halting/promoting |
| Signing/provenance service | Creating/verifying digests, signatures, and build provenance |
| Security team | Defining risk policies, reviewing violations, waivers, and remediation |
| Release manager | Approvals, staging, and promotion |
| Deployment platform | Pulling artifacts from approved endpoints/releases |

### 6.4. Separating Endpoints and Credentials

Dependency consumers use read-only tokens for groups/proxies; publishers use credentials restricted to uploading to incoming/hosted; staging automation holds tag/promote permissions per function; Nexus-to-IQ integration uses a dedicated service account; IQ policy administration belongs to security; production deploy identities only read release repositories/groups.

Never use Nexus admin across every step. Publishers do not need to edit Firewall policies; read-only consumers do not need promotion/delete rights.

## 7. Understanding Supply Chain Check Types Accurately

### 7.1. Vulnerability Scanning Is Not Comprehensive Malware Analysis

Vulnerability intelligence identifies components/versions with known advisories. A package can lack any known CVE yet behave maliciously; carry a CVE temporarily accepted under a waiver; hold an incompatible license; or be flagged for anomalous release integrity.

Sonatype describes Release Integrity to detect suspicious/malicious releases using dedicated signals and analysis beyond CVEs alone. See [Release Integrity](https://help.sonatype.com/en/release-integrity.html).

### 7.2. SBOMs Do Not Automatically Fix or Block Dependencies

An SBOM lists components inside an artifact/application. It assists inventory, vulnerability matching, and audits. However, generating an SBOM does not automatically upgrade vulnerable components, block downloads, prove all dependencies were recognized, prove trusted source builds, or fail pipelines without policy integration.

Integrate SBOMs into scan/evaluation steps and define actions on results.

### 7.3. Checksums Are Not Vulnerability Scans

SHA-256 confirms a downloaded file matches an approved digest. If a component contains a CVE, its checksum can still match. If an attacker replaces both file and checksum inside the same trust boundary, sidecar checksums do not authenticate publishers.

Use hashes for byte integrity; signatures for signer authenticity; provenance/attestations for build origin/process; SBOMs/component analysis for inventory and risk; policy enforcement for accept/block decisions; and staging for release lifecycles.

### 7.4. TLS Does Not Replace Artifact Validation

TLS secures connections and authenticates endpoints via certificate trust. It does not inspect code inside JARs, npm tarballs, or container images. Packages fetched over valid HTTPS can still be vulnerable or exploitable.

## 8. Policies, Severities, and Defining Gates

### 8.1. Not Every Finding Requires the Same Action

| Finding | Build Stage | Release Stage | Proxy Enforcement |
| --- | --- | --- | --- |
| Known malicious component | Fail | Fail | Quarantine/block |
| Critical exploitable vulnerability | Fail or controlled exception | Fail | Block per policy |
| High vulnerability with fix available | Warn/fail per risk | Do not promote until resolved | Policy-dependent |
| Banned license | Fail | Fail | Quarantine if enforcement enabled |
| Unknown component | Review/warn or fail | Do not promote until verified | May block unknown |
| Suspicious release integrity | Review/quarantine | Hold | Feature/policy-dependent |
| Low severity, no fix | Warn/track | Time-bounded acceptance | Policy-dependent |

This is an example for shaping risk appetite, not a default configuration. Runtime exposure, exploitability, compensating controls, and upgrade paths determine exact actions.

### 8.2. Stages and Actions Must Match Workflows

Sonatype IQ provides stages such as Develop, Source, Build, Stage Release, Release, and Operate. Warn/fail actions rely on integrated tools to react; if no integration reads the action, it may not stop the pipeline.

Build can fail on severe violations; Stage Release warns/fails per UAT standards; Release is the final barrier before production; Operate integrates with deployment tools/scripts. Cross-check [Policy Actions](https://help.sonatype.com/en/policy-actions.html).

### 8.3. Quarantine and Waivers

Quarantine temporarily blocks downloads via protected proxies. A waiver is an authorized decision permitting a violation within documented bounds. Waivers do not fix components or eliminate vulnerabilities.

Waivers require specific components/violations, application/repository/scope, rationale, compensating controls, owner/approver, expiration/review dates, and upgrade/replacement plans. Never grant broad namespace-wide waivers just to turn CI green.

## 9. Limitations to Understand Before Enabling Enforcement

### 9.1. Existing Components and Backlogs

Firewall audits pre-existing components to produce risk reports, yet best practices advise against immediately deleting/quarantining all legacy components, which can break dependent applications. Maintain a separate remediation backlog; distinguish new from existing components; never claim a repository is clean simply because proxy enforcement is on; and consider portfolio scans to see what runs in production.

### 9.2. Only Configured Proxies Have Enforcement

Enabling Firewall on a single Maven proxy does not protect another npm proxy, another Docker proxy, hosted repositories receiving internal files, Raw repositories, dependencies pulled directly from the Internet bypassing Nexus, or CI scripts pointing to another index. Inventory all dependency paths and configure every repository requiring protection.

### 9.3. Quarantine Blocks Distribution Only Through That Proxy

If a component is quarantined on proxy A, users might still retrieve the same component from proxy B, another hosted repo, client caches, other mirrors, or the Internet if those paths are uncontrolled.

Enforcement must pair with source policies, network egress/credential controls, and bypass testing. Never equate quarantine at one endpoint with system-wide blocking.

### 9.4. Scanners Have Recognition Limits

Artifacts lacking standard component metadata—custom binaries, Raw contents, or manifest-less dependencies—may not be evaluated like Maven/npm components. Scanning depends on supported formats, package metadata, SBOMs, and integrations.

For container images, scan image/OS packages/application dependencies with appropriate tooling; protecting a Docker proxy alone does not prove CI-built output images have been fully evaluated.

## 10. Practical Testing: Confirming Storage and Enforcement Differ

### 10.1. Test Storage Independently

Create a harmless lab component and upload it to hosted. Verify HTTP success status, component/asset visibility in Browse, client download, matching SHA-256 on both sides, proper role identity, and Nexus request logs. This confirms only storage/access/distribution.

### 10.2. Test Policy Evaluation Independently

In a test environment with IQ Server:
1. Select the appropriate application/organization.
2. Identify a sample component with a known policy finding or Sonatype-provided test case.
3. Run evaluation at the appropriate stage.
4. Inspect component identity, violations, severities, policies, and actions.
5. Confirm pipeline integration reacts properly.

Never introduce real malware into production to test; use test fixtures/sandboxes.

### 10.3. Test Repository Firewall Enforcement

On a licensed lab proxy:
1. Confirm Nexus connects to IQ Server.
2. Enable the Firewall capability on the test proxy.
3. Enable the Quarantined option per instructions.
4. Choose a safe testable violation policy in a controlled environment.
5. Request a new component triggering the violation.
6. Observe the request getting quarantined and the client unable to download through the proxy.
7. Check the Firewall dashboard/repository results.
8. Review/waive if testing requires, and confirm status updates.

Never use genuinely dangerous components or modify production policies just to run demos.

### 10.4. Test Pre-Existing Components

Pre-cache a lab test component before enabling Firewall. Turn on enforcement and run a repository audit. Check whether existing components report findings without auto-quarantining while newly violating components get quarantined per configuration. This is a critical test to avoid misunderstanding enforcement scope.

### 10.5. Test Staging and Promotion

Using lab incoming, UAT, and release hosted repositories:
1. Upload/tag a multi-component build.
2. Run unit/integration/security gates.
3. Promote only when gates pass.
4. Test holding the build when gates fail.
5. Confirm consumers read only from appropriate endpoints.
6. Record build tags, source/target repositories, approvals, and audit evidence.

Staging tests prove release lifecycle governance; they do not replace Firewall/IQ testing.

## 11. Troubleshooting by Functional Layer

| Symptom | Layer to Check | Evidence |
| --- | --- | --- |
| Upload succeeds yet component has CVEs | Storage vs. scanning | IQ evaluation/report and component identity |
| Scan reports findings yet pipeline stays green | Policy action unhandled by CI or wrong stage | Integration logs, stage/action, and exit code |
| Proxy downloads violating component | Firewall capability/quarantine off, policy mismatch, or unprotected repo | Proxy config, IQ policy, quarantine state |
| Existing vulnerable component still downloadable | Legacy component audited, not auto-quarantined | Cache/ingestion timestamps and repository results |
| New component not evaluated | Proxy unconfigured or IQ connectivity error | Capability status, connection check, logs |
| Client receives error without clear violation | Diagnostics/errors under-displayed | Request ID and Firewall dashboard |
| Waiver does not unblock component | Wrong waiver scope, another policy still failing, or stale evaluation | Violation list, waiver scope, re-evaluation |
| Staging promotes despite scan failure | Promotion job lacks dependency on gate/action | Pipeline graph and promotion API |
| Artifact checksum valid yet still blocked | Hash vs. policy risk are separate issues | Digest and component violation |
| Package bypasses proxy | Client uses different index/registry or direct Internet | Client verbose logs, egress logs |
| IQ integration authentication fails | Wrong service account/permissions/certificates | IQ setup and IQ logs |
| Repository audit takes too long | Large repository or evaluation load | Repository results, task timings, metrics |
| License violation does not fail | Misconfigured license policy/action/stage | Policy constraints, stage/action |
| Docker image runs despite proxy blocking dependency | Image/layers already cached on local node | Clean node/pull test and image digest |

### 11.1. Quick Investigation Runbook

1. Identify component format, name, version, and repository.
2. Trace whether the request routed through hosted, proxy, group, or external sources.
3. Verify the artifact exists and is accessible under RBAC.
4. Confirm IQ Server/Repository Firewall entitlements exist.
5. Check whether that proxy is protected by the Firewall capability.
6. Inspect policies, stages, actions, and violations.
7. Distinguish new components from pre-existing components.
8. Check quarantine/waiver/re-evaluation states.
9. Confirm whether CI integration handles warn/fail actions.
10. Inspect client caches, alternate mirrors, and direct Internet paths.
11. Document evidence, owner, risk decision, and remediation.

## 12. Designing Layered Supply-Chain Controls

| Stage | Control | Purpose |
| --- | --- | --- |
| Source | Reviews, branch protection, dependency reviews | Reduce untrusted inputs |
| Resolve | Nexus proxy/group and Repository Firewall | Control incoming components |
| Build | IQ evaluation, SCA, secret scans, tests | Evaluate dependencies and source/build |
| Package | SBOM, checksums, signatures, provenance | Record components and origin |
| Publish | Hosted staging repositories, publisher RBAC | Control where artifacts are written |
| Promote | Staging/build promotion and approvals | Advance only gate-passing builds to release |
| Deploy | Consumer read-only, digest pinning, policies | Deploy only approved artifacts |
| Operate | Continuous monitoring/advisory response | Handle newly discovered risks |

No single gate suffices: Firewall does not replace source review; scanners do not replace signature verification; hashes do not replace publisher authentication; staging does not replace vulnerability policies; repository access controls do not replace malware analysis; SBOMs do not automatically block dependencies; continuous monitoring does not replace pre-deployment checks.

## 13. Practical Exercise: Differentiating Three Mechanisms on One Release

### 13.1. Lab Context

The Nexus lab contains:

~~~text
maven-proxy-lab
maven-incoming-lab (hosted)
maven-uat-lab (hosted)
maven-releases-lab (hosted)
maven-public-lab (group)
~~~

A CI pipeline builds a demo app and resolves dependencies through proxy/group. Use IQ Server/Repository Firewall entitlements if practicing enforcement; otherwise complete the storage/staging portions and simulate policy gates with fixtures, explicitly noting Firewall sections as unexecuted.

### 13.2. Part A — Confirm Storage

1. Resolve test dependencies from the group.
2. Publish a demo artifact to incoming hosted.
3. Inspect path, component metadata, and assets.
4. Download back via the consumer endpoint.
5. Compare SHA-256 against the build output.
6. Record Nexus logs and statuses.

Separate conclusion: do storage, metadata, and byte integrity work?

### 13.3. Part B — Confirm Component Evaluation

1. Connect Nexus to IQ Server per version instructions.
2. Select the appropriate repository/application.
3. Run evaluation on a known test component.
4. Record component identity and vulnerability/license/integrity findings.
5. Inspect policy stage/action.
6. Confirm CI receives the result and reacts properly.

Separate conclusion: was the component evaluated? Did policy produce the right action? Did the pipeline handle the action?

### 13.4. Part C — Confirm Proxy Quarantine

In a controlled lab:
1. Enable Firewall capability and Quarantined on the test proxy.
2. Select a test policy with a known violation condition.
3. Request a new component meeting the condition.
4. Verify the client cannot download through the proxy.
5. Check quarantine status/dashboard.
6. Explicitly record whether the component was previously cached or newly requested.

Never use real malicious packages, and never push test artifacts into production proxies.

### 13.5. Part D — Test Pre-Existing Components

1. Pre-cache a test component.
2. Enable Firewall/enforcement.
3. Run a repository audit.
4. Verify the legacy component reports findings without auto-quarantining.
5. Re-request the component and record behavior.
6. Contrast with a newly violating component introduced after enforcement is active.

### 13.6. Part E — Test Staging/Promotion

1. Tag or identify a build batch in incoming.
2. Run unit/integration/security gates.
3. When gates fail, confirm the pipeline does not promote.
4. When gates pass, promote to UAT.
5. Run acceptance tests and approvals.
6. Promote to release hosted.
7. Confirm the consumer group can read the release.
8. Record build ID, source/target repositories, and approvals.

### 13.7. Acceptance Matrix

| Check | Storage | IQ/Policy | Firewall | Staging |
| --- | --- | --- | --- | --- |
| Upload artifact | Succeeds per RBAC | Not auto-evaluated on upload alone | Not a proxy intake test | Incoming hosted |
| Resolve dependency | Served from repo | Can evaluate | Quarantines if configured | Not primary goal |
| CVE/license finding | Not storage | Evaluation/reporting | Policy can block/quarantine | Blocks only if CI gate connected |
| New violating component | Can exist per storage policy | Has violation | Can quarantine on protected proxy | Does not detect CVEs |
| Legacy component with violation | Can remain stored | Audit/evaluation | Not auto-quarantined per best practice | Can hold per process |
| Promote release | Repository movement | Policy gate from integration | Does not replace promotion | Promotion between hosted repos |
| Checksum | Metadata/hash | Does not replace scanning | Does not replace scanning | Can be added to release gate |
| Source provenance | Not self-proven | Does not prove full origin | Does not prove origin | Requires attestation |

### 13.8. Evidence Sheet

~~~text
Nexus version/edition/deployment:
IQ Server version/license:
Repository name/type:
Firewall capability enabled:
Quarantined option enabled:
Component identity/format:
Component new or pre-existing:
Client request endpoint:
Storage status:
SHA-256 result:
IQ evaluation ID/stage:
Policy and violation:
Policy action:
Firewall quarantine state:
Client response:
CI exit code:
Staging build/tag:
Source and target hosted repositories:
Promotion approval:
Waiver/exception reference:
Nexus/IQ log references:
Known limitations:
Owner/reviewer:
~~~

## 14. Self-Assessment Questions

1. What role does Nexus Repository perform in the artifact supply chain?
2. Why does HTTP 201 after upload not prove a component is safe?
3. How do SHA-256, digital signatures, and provenance answer different questions?
4. How does vulnerability scanning differ from license policies and malicious component detection?
5. What does IQ Server do in the policy evaluation flow?
6. On which repository type is Repository Firewall enforcement configured?
7. Why can newly violating components be quarantined while pre-existing components are only audited?
8. What does quarantine prevent, and which bypass paths can it not stop?
9. Does a policy failure automatically halt CI if no integration handles it?
10. How does Staging/Build Promotion differ from vulnerability scanning in purpose?
11. Why do group repositories not replace hosted staging repositories?
12. How do you prove a pipeline genuinely blocks a violating component?
13. If an artifact has a valid checksum yet carries a critical CVE, which mechanism should drive the decision?
14. Why does enabling Firewall on one proxy not protect all dependency sources?
15. What evidence must be preserved when waiving a policy violation?

**Completion Criteria:** learners can distinguish artifact storage/distribution from component analysis, vulnerability scanning, policy evaluation, proxy quarantine, and staging/promotion; identify the limits of each mechanism; design appropriate pipeline gates; and demonstrate via tests/logs whether violating components are blocked at configured control points.

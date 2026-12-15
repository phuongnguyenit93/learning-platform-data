# Software supply chain in Security Assurance: protecting the chain of building, delivering, and deploying software with evidence

## 1. What is the software supply chain?

The **software supply chain** is the network of **people, processes, tools, source code, dependencies, build infrastructure, artifacts, distribution channels, and deployment environments** involved in creating and delivering software to users. It does not stop at open-source libraries: internal code, compilers, CI runners, build plugins, package registries, container base images, signing services, deployment automation, and service providers can all create or alter the final software.

**Supply chain security** aims to reduce the risk of components or stages being forged, substituted, injected with malicious code, tampered with, or operated against policy before the software reaches production. **Software supply chain assurance** goes beyond a set of protective tools: the organization must prove with **evidence of clear provenance and scope** that appropriate controls have been designed, implemented, operated, and evaluated.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is to build an evidence-based assessment methodology from **risk → security requirements → controls → testing/audit → findings → remediation → continuous assurance**. Applied to the software supply chain, key questions include:

1. Is the artifact running in production genuinely built from the approved source and process?
2. Who is allowed to modify source, build workflows, dependencies, release metadata, images, and manifests?
3. Under **what conditions** are dependencies, plugins, container images, build services, and vendors trusted, rather than merely because "they have been used before"?
4. Can **provenance, artifact digest, signatures/attestations, publishers, build identity, and policy version** be verified?
5. How are components with vulnerabilities, malware, license risk, or end-of-life status detected, prioritized, and remediated?
6. Are **uncontrolled builds** or **unauthorized artifacts** prevented from going directly into production?
7. When an upstream package, signing key, CI service, or artifact registry is compromised, can the blast radius be identified and artifacts revoked/reissued?
8. Is the evidence sufficiently fresh, tied to the right release, and tamper-resistant to support assurance conclusions?

**Running example:** A learning platform using Java/Spring Boot has `learning-api`, `grade-worker`, and `notification-worker`. Each service depends on Maven/Gradle packages, JDK, build plugins, container base images, and CI/CD workflows. Clean code reviewed by developers can still produce a malicious artifact if a dependency is hijacked, a CI runner is compromised, or an image in the registry is replaced.

> **Principle:** "Source code scanned" ≠ "secure supply chain". You must verify that **the exact artifact was produced from the right source, by the right builder, with the right dependencies, and only that artifact is deployed**.

### Learning objectives

After this lesson, learners will be able to:

- Map the trust boundaries of the software supply chain from source to runtime.
- Distinguish between **SBOM, SCA, VEX, provenance, signature, attestation, and reproducible build**.
- Analyze dependency confusion, typosquatting, maintainer compromise, CI workflow injection, artifact substitution, and compromised releases.
- Define measurable security requirements for source control, build, dependency, release, distribution, and deployment.
- Understand how to use SLSA, NIST SSDF, OpenSSF, in-toto, Sigstore, and SBOM standard formats in an assurance program.
- Illustrate control workflows for Maven/Gradle, containers, CI/CD, Kubernetes, and third-party services.
- Build **threat–control–test–evidence traceability**, evaluate PASS/FAIL/NOT VERIFIED states, and organize continuous remediation.

## 2. Why is the software supply chain part of Security Assurance?

Modern applications typically use many components that the team does not directly write or control. An incident in a single shared component can propagate across hundreds of applications. Risk lies not only in **bugs within code** but also in **the path by which code is formed and shipped**.

| Commonly heard claim | What the claim can prove | What it does not prove |
| --- | --- | --- |
| "The pull request had 2 reviewers." | Some source changes went through review. | Workflows, dependencies, and post-build artifacts have not been altered. |
| "The CI pipeline is green." | The configured jobs reported success. | Jobs had sufficient coverage, the runner is trustworthy, and outputs were not substituted. |
| "We have an SBOM." | A component list exists for the generated scope. | The list is complete/accurate, dependencies are safe, and the exact artifact is running. |
| "The container image is signed." | The signature confirms the binding between digest and signing identity/key per verifier. | The image contains no vulnerabilities; the signer/builder was genuinely authorized. |
| "The registry uses HTTPS." | The transport channel is protected according to TLS configuration. | The registry, account, or artifact contents have not been compromised. |
| "The package has many downloads." | There is a popularity signal. | The package has not suffered account takeover/maintainer change/malware injection. |
| "SLSA is mentioned in the policy." | The organization is aware of a framework. | Requirements/provenance/build controls of the selected profile are actually met. |
| "The scanner found no CVEs." | There are no findings given that DB, version, and scan scope. | There are no undisclosed bugs, malicious behavior, or false negatives. |

**Security assurance** requires formulating **bounded claims** and linking each claim to controls, verification, and evidence. For example, vulnerability scan results only support claims about **the components and advisories recognized by that scanner**, not a blanket certification.

## 3. Scope: what does the supply chain include?

### Components to inventory

| Category | Examples | Assurance questions |
| --- | --- | --- |
| **Source** | Git repository, branches, tags, submodules. | Who has write, force-push, or protected branch modification permissions? |
| **Review/change** | Pull requests, CODEOWNERS, approvals. | Who approves and are there bypasses/overrides? |
| **Dependencies** | Maven libraries, Gradle plugins, npm frontend packages. | Where are they fetched from, what versions/metadata, who controls the namespace? |
| **Build toolchain** | JDK, Gradle/Maven, compiler, test framework, plugins. | Are toolchain versions/digests controlled? |
| **CI/CD** | Build workflows, hosted/self-hosted runners, secrets/OIDC. | Which workflows are allowed to build and publish? |
| **Artifact storage** | Maven repository, container registry, binary repository. | Who can push/overwrite/delete/tag, are there immutable digests? |
| **Provenance/signing** | Build attestation, signing identity, trusted verifier. | Does it prove source/builder/subject digest per policy? |
| **Release/approval** | Release tag, approval, deployment manifest. | Is the release artifact genuinely the output of an approved build? |
| **Deployment** | Kubernetes admission, GitOps, infrastructure automation. | Are only approved image digests allowed to run? |
| **Runtime** | Pods, loaded libraries, sidecars, extensions. | Do running images match approved artifacts? |
| **Third parties** | SaaS CI, VCS host, package registry, cloud provider. | Shared responsibility, incident support, and evidence coverage? |
| **People/process** | Maintainers, release managers, security reviewers. | Ownership, least privilege, offboarding, and emergency access? |

Do not limit the inventory to the Java library list. **Frontend bundles, CI actions, container base layers, IaC modules, and deploy scripts** are also in scope whenever they can affect the product.

### Boundaries and assets

Assets requiring protection include **source integrity**, pipeline secrets/tokens, artifact integrity, release identities, build logs, dependency manifests, deployment permissions, personal data in build/test, audit evidence, and the ability to revoke releases.

## 4. Data flow and trust boundaries from developer to production

```mermaid
flowchart LR
    DEV["Developer / Pull Request"] --> SRC["Git source + review gate"]
    UP["Upstream packages / plugins / base images"] --> RES["Dependency resolver"]
    SRC --> CI["Trusted CI builder"]
    RES --> CI
    POL["Approved source / dependency / build policy"] --> CI
    CI --> ART["Artifact by immutable digest"]
    CI --> ATT["Build provenance / SBOM / scan evidence"]
    ART --> REG[("Artifact registry")]
    ATT --> REG
    REG --> VERIFY["Release policy verification"]
    VERIFY --> DEP["Deploy controller / admission"]
    DEP --> RUN["Production workload"]
    RUN --> OBS["Runtime inventory / telemetry / incident"]
    OBS -.-> POL
```

**Trust boundary A – Source → CI:** code and workflows are properly reviewed/approved, but code from a PR is untrusted before build/publish permissions are determined.

**Trust boundary B – Dependency resolver → builder:** packages may come from registries outside the organization; package identity, source, version, checksum, and risk must be verified.

**Trust boundary C – Builder → artifact registry:** only a trusted build identity may publish, and artifacts must be bound with digest, provenance, and test results per policy.

**Trust boundary D – Registry → deployment:** production does not trust an image merely because it resides in the registry; it must verify **digest, signer/issuer, provenance predicate, source, builder, release approval, and policy**, by design.

**Trust boundary E – Deployment → runtime:** an approved artifact can be replaced via out-of-band updates, runtime mutation, tag drift, or privileged access. It is necessary to reconcile **the running digest against the approved release**.

### A sample claim chain

1. The `learning-api` repository only allows merges into the release branch via review and checks.
2. The workflow uses a controlled builder and does not pass release secrets to untrusted PRs.
3. The release build produces an immutable container digest and corresponding attestation.
4. The policy verifier verifies signer/issuer, source revision, build type, and subject digest.
5. The admission controller only permits deploying approved digests.
6. Runtime inventory proves workloads are running the approved image digest.

Every link must have **evidence**; skipping a link weakens the conclusion. Do not turn isolated results into a contextless "trusted=true" label.

## 5. Actors and permissions requiring separation

| Actor | Legitimate permissions | Risk if overly broad |
| --- | --- | --- |
| **Developer** | Propose code and tests; reviewed per policy. | Could modify workflows and publish releases bypassing controls. |
| **Code reviewer** | Approve changes within scope. | Compromised reviewer account creates malicious approvals. |
| **CI build identity** | Read source/dependencies, write build artifacts per job. | Token could modify repo, read production secrets, or deploy. |
| **Release identity** | Publish signed artifacts/attestations per approved workflow. | Any job could impersonate the release signer. |
| **Security policy owner** | Issue gates, exceptions, baselines. | Could unilaterally relax policy after a build fails without audit. |
| **Artifact registry admin** | Operate registry, manage retention/access. | Could replace/delete artifacts or move tags. |
| **Deployment controller** | Pull verified digest, roll out workloads. | Could run arbitrary images in production. |
| **Runtime service account** | Access limited business resources. | If shared with CI/deploy identity, attacker expands blast radius. |
| **Third-party maintainer** | Publish packages within their namespace. | If account is compromised, many downstream consumers receive malicious versions. |

**Separation of duties** limits the ability of a single identity to alter source, modify workflows, issue signatures, bypass policy, and deploy to production. Small teams may need compensating controls, but having one admin account hold all permissions must never be treated as normal.

## 6. Threat modeling: which links do attacks traverse?

| Threat ID | Attack scenario | Impact | Key boundary/control |
| --- | --- | --- | --- |
| **THR-SC-01** | Typosquatting: dependency name closely resembles a standard library. | Build downloads an unintended package. | Namespace review, allowlist, dependency verification. |
| **THR-SC-02** | Dependency confusion: internal package name resolves from a public registry. | External code is used instead of an internal component. | Repository priority/exclusive content, namespace reservation. |
| **THR-SC-03** | Maintainer/upstream account compromise. | Released package contains malicious payload or backdoor. | Update reviews, publisher trust, pinning, incident response. |
| **THR-SC-04** | Build plugin or lifecycle script executes unexpectedly. | Exfiltrates secrets, alters artifacts, makes network calls. | Build isolation, secret separation, approved plugins. |
| **THR-SC-05** | Workflow injection via PR/untrusted metadata. | Code execution in a context with publish permissions. | CI trust boundaries, review, short-lived credentials. |
| **THR-SC-06** | Compromised CI runner or persistent state from a prior job. | Alters output, steals credentials, poisons cache. | Ephemeral runners, isolation, builder hardening. |
| **THR-SC-07** | Artifact substitution: tag or binary replaced after scanning. | Production runs an unevaluated file. | Digest binding, immutable release, verified provenance. |
| **THR-SC-08** | Build provenance/attestation forged or obtained from untrusted job. | Policy accepts an artifact from the wrong source. | Trusted issuer/builder, attestation validation, policy. |
| **THR-SC-09** | Signing key/identity compromised or misused. | Malicious artifact carries a "valid" signature. | Key/identity lifecycle, issuer conditions, revocation. |
| **THR-SC-10** | Base image contains vulnerable components. | Runtime exploitation after deployment. | Base image maintenance, SBOM/SCA, runtime controls. |
| **THR-SC-11** | Scanner misses transitive dependencies or native libraries. | Risk is falsely recorded as low. | Multi-layer inventory, coverage assessment. |
| **THR-SC-12** | CI dependency cache poisoned. | Build uses bytes not matching the approved source. | Cache isolation, checksum/digest verification. |
| **THR-SC-13** | Admin bypasses admission/deploys image directly by mutable tag. | Runs artifact outside approved release. | Admission, runtime reconciliation, break-glass audit. |
| **THR-SC-14** | Upstream package removed, registry outage, license/maintenance change. | Unable to build/restore, or legal/operational risk. | Availability mirrors, support strategy, legal review. |
| **THR-SC-15** | Attacker tampers with release metadata or update manifest. | Client receives wrong binary even if registry is intact. | Signed metadata, trusted update process, digest check. |
| **THR-SC-16** | Compromised CI publishes secret inside SBOM/logs. | Exposes credentials or sensitive information. | Secret scanning, evidence minimization, access control. |

**Risk sources can be accidental or intentional.** An unmaintained package creates different risks from a package injected with malware; remediation and evidence requirements differ as well. The threat model must distinguish attacker capability, trust boundary, preconditions, and blast radius.

## 7. Security objectives of the software supply chain

| Objective | Related measures | Claim to prove |
| --- | --- | --- |
| **Source integrity** | Repository protection, review, signed commits if policy uses them. | Only authorized changes reach the release branch. |
| **Dependency integrity** | Versions/digests, package provenance, registry policy. | Dependency bytes and identity match the reviewed selection. |
| **Build integrity** | Trusted builder, isolated environment, controlled steps. | Artifact is formed from declared inputs via approved workflow. |
| **Artifact integrity** | Cryptographic digest and signature/attestation binding. | Verified binary has not changed since creation/signing. |
| **Authenticity/provenance** | Identity, attestations, trust roots, build records. | Artifact was built/published by an approved source/builder. |
| **Vulnerability hygiene** | SCA, security advisories, prioritization, patches. | Known vulnerabilities are managed per risk policy. |
| **Deploy control** | Release approval, image digest allowlist, admission. | Production only runs artifacts conforming to release policy. |
| **Confidentiality** | CI secret isolation, least privilege, vault/OIDC. | Builds do not leak credentials/sensitive data out of scope. |
| **Resilience** | Mirrors, backup artifacts, offline rebuild/recovery capability. | Supply chain outages/compromises have recovery plans. |
| **Auditability** | Evidence chain and change/exception records. | Release lineage can be investigated and reconstructed. |

**Integrity and authenticity do not equal absence of vulnerabilities.** A binary verified from the right source can still contain vulnerabilities or malicious functionality added by an authorized actor; separate claims must be verified.

## 8. Policies and requirement baselines by stage

To avoid generic checklists, each requirement should have an **ID, scope, policy version, owner, expected outcome, assessment method, and evidence**.

| ID | Proposed requirement | Evidence/verification |
| --- | --- | --- |
| **SC-REQ-01** | All release sources have an owner, protected branches/tags, and enforced review policy. | Repository config, negative bypass tests, PR/approval audit. |
| **SC-REQ-02** | Build workflows and third-party actions/plugins have version pinning and approval. | Pipeline configuration, trust review, runtime build traces. |
| **SC-REQ-03** | Dependency resolution only uses sources, namespaces, and versions meeting policy. | Resolver config, dependency graph, private/public confusion test. |
| **SC-REQ-04** | Builds execute in a defined environment, isolating untrusted code from publish credentials. | CI IAM, runner isolation, secret exposure tests. |
| **SC-REQ-05** | Production artifacts have immutable digests linked to approved source revisions. | Registry digest, build/provenance evidence, verification. |
| **SC-REQ-06** | Trusted provenance/attestations are verified at release/deploy gates. | Signature/issuer/build-identity/subject-digest negative tests. |
| **SC-REQ-07** | SBOMs exist per scope; transitive dependencies and critical runtime layers are covered. | SBOM generator output, reconciliation, and format validation. |
| **SC-REQ-08** | Vulnerability/SCA findings undergo risk triage, remediation, and retest with deadlines. | Scans, advisories, exploitability review, tickets, and rebuilds. |
| **SC-REQ-09** | Deploy pipelines only accept approved artifacts; no uncontrolled bypasses. | Admission tests, GitOps history, running digest reconciliation. |
| **SC-REQ-10** | CI/secrets/release signing identities have least privilege, rotation/revocation, and audit. | IAM review, OIDC conditions, compromise drills. |
| **SC-REQ-11** | Base images, build tools, and third-party components have inventory, owner, and update cadence. | Registry/toolchain references, freshness and EOL reports. |
| **SC-REQ-12** | Incident response can identify affected artifacts, dependency graphs, rollback/rebuild, and revoke. | Tabletop exercises, lineage queries, emergency release tests. |
| **SC-REQ-13** | Exceptions, missing evidence, and unsupported components are managed with time bounds. | Exception register, approvals, expiry/retest. |
| **SC-REQ-14** | Continuous monitoring exists for source/workflow/dependency/registry/runtime drift. | Alerts, inventory diffs, release traceability, reviews. |

These are internal illustrative IDs, **not official clauses** of NIST, SLSA, or ISO. SLSA levels or policies must be mapped to the exact framework version and organizational requirements.

## 9. Source control security and review authority

The source repository is the starting point of many build paths, but controls are only effective if they cannot be **bypassed via admin privileges or alternative workflows**.

### Controls to evaluate

- Branch/release protection rules, required reviews/checks, force-push/deletion policies.
- Separation of human and automation identities, appropriate MFA/passkeys, offboarding processes.
- Checking who has permission to modify workflow files, release tags, dependency manifests, and CODEOWNERS.
- Reviewing sensitive changes: build scripts, registry settings, package publishing, secret references, privileged manifests.
- Applying the **two-person rule** or separation of duties when risk requires; reviewing emergency exceptions.
- Never granting release credentials to pipelines triggered from forks/untrusted pull requests.
- Auditing admin/bypass privileges, branch protection changes, PR approvals, and force merges.
- Code scanning and secrets scanning, while distinguishing **detecting code risk** from **verifying release provenance**.

### What role do signed commits play?

Commit signing can help verify that a commit is associated with an identity/key accepted under policy, but **it does not guarantee that the code was reviewed, the signer was not compromised, or the artifact was built from that commit**. Build provenance and release verification are also required.

### Example review rule

For `learning-api`, changes to `build.gradle.kts`, `settings.gradle.kts`, `pom.xml`, CI workflows, and deployment manifests must go through authorized owners, protected branches, and security checks. A PR that only modifies documentation may require lighter review; policy should be based on **change risk**, not just file count.

## 10. Third-party dependency trust is not a Boolean

### Direct and transitive dependencies

A Java project directly depends on `spring-boot-starter-web` and many transitive dependencies. Build plugins also have their own dependencies; the container runtime brings additional OS packages. A `build.gradle` or `pom.xml` file does not by itself describe **every component in the running image**.

| Component | Risk | Controls to examine |
| --- | --- | --- |
| **Direct library** | Vulnerable version, maintainer change. | Version policy, advisory review, update testing. |
| **Transitive library** | Not visible in top-level manifest. | Resolved dependency graph/SBOM. |
| **Build plugin** | Executes code inside builder, can read secrets. | Plugin allowlist, pinning, isolated build. |
| **CI action/task** | Receives job token/permissions. | Trusted publisher/digest/commit pinning, permission minimization. |
| **Container base image** | OS/runtime libraries, EOL. | Trusted base digest, OS SBOM, regular rebuilds. |
| **Compiler/JDK/toolchain** | Can alter output or contain vulnerabilities. | Version/source, checksums, trusted distribution. |
| **Private internal package** | Dependency confusion and namespace takeover. | Repository exclusivity, publication permissions. |
| **Update agent** | Can distribute new binaries to many nodes. | Signed metadata, version/rollback protection, approval. |

### Signals for evaluating a dependency

- Are the distribution source/namespace and publisher trustworthy?
- Does the release have verifiable integrity metadata or provenance/signatures?
- Is the project maintained, responsive to security issues, with an owner and support lifecycle?
- What is the vulnerability/advisory status and exploitability in the actual deployment?
- Have license, origin/copyright, and legal obligations been reviewed?
- Can versions be pinned and the resolved graph reproduced?
- Do install/build scripts perform dangerous side effects?
- Is the package actually used in the artifact/runtime or only in test/build scope?

**Do not mark PASS solely due to high stars/downloads**, or FAIL solely due to lack of signature if other approved policies/evidence sources apply. A **risk-based policy and bounded conclusions** are required.

## 11. Dependency confusion, typosquatting, and resolver policy

### Dependency confusion

Risk arises when a package name intended only for internal organizational use can be **fetched by the resolver from an external registry** due to uncontrolled priority ordering or namespace resolution. Countermeasures include:

1. Classify internal package namespaces.
2. Configure **exclusive repository mapping** or equivalent: internal groups resolve only from trusted internal registries.
3. Restrict sources for build plugins and separate dependencies if supported by the tool.
4. Pin versions, verify checksums/signatures, and inspect resolved sources.
5. Test impact when mirrors/proxies/caches are modified.
6. Conduct negative tests in an isolated environment; **never publish malicious packages to public registries**.

### Typosquatting

If a developer mistypes a library name, the build tool may legitimately resolve a different package belonging to a different owner. Code review, allowlists, dependency insights, detection of lookalike names, and package owner verification help reduce this risk.

### Version pinning is not enough

Pinning a specific version reduces the risk of unexpected updates, but **does not prevent a package that was already published maliciously** and does not by itself guarantee bytes have not been altered. Combine **checksum/digest verification, repository trust, update reviews, SCA, and artifact provenance** within applicable scope.

## 12. Maven/Gradle: managing dependencies and plugin trust

### Gradle Kotlin DSL example – routing dependency sources

```kotlin
// settings.gradle.kts - illustrative only
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
        // Add organization-approved plugin repository if needed.
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
        // Map internal groups exclusively to the internal repository
        // in a separately reviewed, credentials-safe policy.
    }
}
```

**This is not a complete anti-dependency-confusion configuration.** In production, you must enforce repository **content filters/exclusive mapping** for internal groups, prohibit repository injection where policy requires, manage credentials safely, and verify Gradle version and config behavior.

### Gradle areas to review

- Version catalogs centralize version management but do not automatically lock the resolved graph.
- **Dependency locking** can freeze resolved versions per configuration; review how locks are updated and how dynamic/changing modules are handled.
- **Dependency verification metadata** supports integrity/trust checks per tool mechanism and must be properly configured/maintained.
- Verify **Gradle Wrapper** distribution URL, version, and distribution checksum per policy, preventing arbitrary wrapper downloads.
- Plugin repositories and plugin versions have a separate trust boundary from application dependencies.
- Build cache is an input that can affect output; protect keys/isolation and verify assumptions.
- Do not put registry tokens into source, printed build arguments, debug logs, or artifact metadata.

### Maven example – dependency resolution must also evaluate plugins

```xml
<!-- pom.xml excerpt: version pinning is only one control -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
    <version>REVIEWED_VERSION</version>
  </dependency>
</dependencies>
```

The value `REVIEWED_VERSION` is an **illustrative placeholder**, not a valid runnable version. With Maven, you must manage parent/BOM, dependencyManagement, pluginManagement, repositories/pluginRepositories, snapshots, transitive dependencies, and mirror settings. Resolvers must use permitted sources; checksums/signatures have their own limitations depending on repositories and configuration.

### Lockfiles/verification do not replace vulnerability checks

A lockfile states **which version was selected**; a checksum states **whether bytes match a reference**; SCA states **which advisories were identified**; provenance states **whether the artifact was built by a declared process trusted under policy**. These are four distinct claims that must be combined for the right purpose.

## 13. SBOM: Software Bill of Materials

An **SBOM** is a structured inventory of software components and their relationships in a defined product/build. It supports inventory, vulnerability management, license analysis, dependency lineage, and incident scoping.

### Useful fields

| Field | Assurance significance |
| --- | --- |
| **SBOM identity/version** | Identifies the document and format/spec version. |
| **Subject artifact digest** | Binds the SBOM to a specific image/JAR/release, avoiding another build's SBOM. |
| **Component name/version** | Identified package name and version. |
| **Package identifier** | PURL or CPE where appropriate for advisory mapping. |
| **Supplier/author/publisher** | Origin metadata, not by itself proof of authenticity. |
| **Relationships/dependency graph** | Which package depends on/contains which; direct/transitive scope. |
| **Licenses** | Information for legal/compliance review. |
| **Hashes** | Aids byte identification when present; does not replace signatures. |
| **Generation metadata** | Tool/version/time, build-based or scan-based method. |
| **Completeness declaration** | Coverage and limitations, e.g., native libraries, OS packages, dynamic downloads. |

### Common formats

- **SPDX:** a standard describing software components and relationships, capable of representing license and provenance metadata depending on version.
- **CycloneDX:** a BOM format for components, dependencies, and security metadata, supporting many use cases including SBOM/VEX depending on version.

Organizations choose format/version based on interoperability and toolchain. **Do not assume SPDX and CycloneDX share the same schema**, or that all tools support identical fields.

### An SBOM for a Java image may have multiple layers

1. Build dependencies: plugins/compiler/toolchain.
2. Application runtime dependencies: packaged JARs.
3. Container base OS packages and runtime/JRE.
4. Frontend assets if packaged together.
5. Binaries/native libraries downloaded during the build.

An SBOM from the source tree can **differ from an SBOM from the image digest**. When assessing production artifacts, identify the exact **SBOM subject and generation method**; reconcile at least across critical dependency paths.

### Common misconceptions

The existence of an SBOM does not prove:

- That it is complete or accurate.
- That components have no vulnerabilities.
- That build provenance is trustworthy.
- That packages contain no malware.
- That runtime is running the exact artifact described by the SBOM.

## 14. SCA, advisories, VEX, and prioritization

**Software Composition Analysis (SCA)** helps identify components and known risks, typically relying on dependency metadata and vulnerability databases. Its output is **one source of evidence**, not a final verdict.

| Signal | Question | Limitation |
| --- | --- | --- |
| **CVE/advisory** | Are there disclosed vulnerabilities? | DBs may lag or lack aliases/version ranges. |
| **Affected version** | Does this component/version fall in the affected range? | Version mapping/packaging may be inaccurate. |
| **Exploitability/reachability** | Can vulnerable code be invoked under production conditions? | Static reachability does not prove exploitability or lack thereof. |
| **Exposure** | Internet-facing, privileged, secrets, sensitive data? | Depends on runtime topology and authz. |
| **Fix availability** | Is there a patched version, vendor workaround, or compensating control? | Updates may cause incompatibility or regression. |
| **VEX statement** | Is the specific product/version affected or not, and why? | Must check author, scope, status, rationale, and freshness. |

**VEX (Vulnerability Exploitability eXchange)** communicates the assessment of a vulnerability for a **specific product/artifact**. It is not simply a "hide CVE" switch. A `not_affected` statement needs verifiable rationale matching the package/code path and firmware/build/runtime; a finding lacking evidence should remain **NOT VERIFIED**, not automatically become `not_affected`.

### Risk-based remediation

Do not prioritize solely by CVSS base score. Consider **asset criticality, exploit evidence, reachability, privilege, internet exposure, data sensitivity, detection, active exploitation, patch risk, and remediation SLA**. CVSS is an input, not a substitute for human judgment.

### Patches must produce a newly verified artifact

Updating a dependency version and getting a green CI run is not enough. After updating, you must:

- Resolve the new dependency graph.
- Rebuild from trusted inputs.
- Update the SBOM, scans, and provenance for the **new artifact digest**.
- Run regression, authorization, and data handling tests.
- Verify at release and deployment gates.
- Verify the new runtime digest replaces the old version.

Do not close a ticket upon merging a pull request without evidence that production is using the fix.

## 15. SLSA, build provenance, and assurance levels

**SLSA (Supply-chain Levels for Software Artifacts)** is a framework describing practices and assurance levels for the supply chain, including **build provenance** and build integrity. Check the **specification version and track/profile adopted by the organization**; do not treat levels from an older edition as an immutable checklist for all releases.

### What provenance typically needs to show

- **Subject:** which artifact, identified by cryptographic digest.
- **Source/materials:** source, commit revision, and relevant inputs per predicate/spec.
- **Builder identity:** which build infrastructure/process produced the artifact.
- **Build definition/type:** workflow/script/build configuration executed.
- **Invocation/context:** influencing parameters, triggers, timestamps, or metadata per specification.
- **Attestation integrity/authenticity:** identity/key and appropriate verification mechanism.

### Two distinct questions

1. **Who signed/created the provenance?** Verify cryptographic authenticity and trust root.
2. **Are the builder and process referenced by the provenance actually trustworthy?** Inspect permissions, isolation, tamper resistance, how materials were gathered, and claim scope.

A self-written JSON provenance file signed with a key accessible to every developer **does not automatically achieve assurance equivalent to a trusted builder**. A valid signature only proves the signer held the key/identity per trust policy, not that fields inside the attestation are truthful if the builder was compromised.

### Distinguishing claims

| Claim | Appropriate evidence | Insufficient to infer |
| --- | --- | --- |
| Source revision recorded. | Provenance source field and trusted build attestation. | Commit contains no malicious code. |
| Artifact bytes unchanged. | Digest comparison and signature/attestation binding. | Artifact was built from the right source. |
| Artifact from approved builder. | Builder identity, issuer, verified provenance, and policy. | Builder has no vulnerabilities/insiders. |
| Dependencies inventoried. | Digest-matched SBOM, resolved graph. | No malicious dependencies exist. |
| Production runs approved release. | Admission event, deployment spec, and runtime image ID/digest. | Runtime cannot be exploited post-deployment. |

**Assurance must state the claim type, evidence, and limitations**, avoiding statements like "SLSA compliant" unless the exact version/profile, criteria, and scope have been verified.

## 16. Build isolation and trusted builders

A **trusted builder** is a build environment/process that the organization has grounds to trust under its threat model, such as a CI platform with boundaries between jobs, permission policies, identity, and provenance emission. "Using cloud CI" does not automatically mean the builder is trusted in every configuration.

### Properties to evaluate

| Property | Goal | Verification check |
| --- | --- | --- |
| **Job isolation** | Untrusted PRs cannot hijack other release jobs. | Permission/secret isolation tests, runner reuse review. |
| **Ephemeral environment** | No sensitive state persists from prior runs. | Runner lifecycle, disk/cache cleanup audit. |
| **Secret isolation** | Untrusted source/build steps cannot access production secrets. | PR-without-secrets tests, permission review. |
| **Trusted build definition** | Release steps run from approved workflows. | Source revision and workflow identity evidence. |
| **Controlled inputs** | Dependencies, base images, toolchain versions are recorded. | Materials/lockfiles/resolved graph verification. |
| **Network policy** | Builds do not arbitrarily fetch/exfiltrate outside allowed sources when risk requires. | Egress logs, offline/proxy build exercise. |
| **Artifact output binding** | Digest and provenance correspond to the same build run. | Subject digest match test. |
| **Tamper resistance** | Publish/signer paths block unapproved jobs from forging trusted attestations. | Wrong-identity/unauthorized-run negative tests. |
| **Observability** | Logs, policy decisions, run IDs, actors, timestamps exist. | Reconstruct release lineage. |

### Self-hosted runners carry special risks

Self-hosted runners may reuse filesystems/containers/sockets from prior runs. Running builds from untrusted PRs on the same machine holding credentials or production access poses a high risk of **persistent compromise** and lateral movement. Consider:

- Ephemeral runners for jobs with different trust levels.
- Never granting registry/repo write permissions or production environment access to untrusted PRs.
- Prohibiting arbitrary Docker socket or host directory mounts in untrusted code environments.
- OS/VM/container isolation suited to the threat model.
- Secret-less PR validation; separate release jobs after approvals.
- Segregated cache namespaces and integrity checks.

Not every scenario requires the same isolation level, but requirements must be based on **the risk of what privileges executed code holds**, not just who clicked the build button.

## 17. CI/CD pipelines: protecting workflows, events, and permissions

CI/CD is both a control mechanism and an attack target. Workflows permitted to modify artifacts, access private registries, and publish production images must be treated as **privileged code**.

### Common design flaws

1. A job runs code from an untrusted pull request **while** holding release credentials.
2. A workflow triggers on an event with different trust than expected, passing attacker-controlled metadata into shell commands.
3. Checking out untrusted PR code inside a privileged job.
4. Referencing third-party CI actions by mutable tags without a trust/update process.
5. Default token permissions broader than needed: modifying repository, creating releases, publishing packages unnecessarily.
6. Long-lived cloud/API tokens stored in CI variables that can be printed to logs.
7. Build jobs from any branch able to sign or deploy as a production release.
8. Caches or artifacts from untrusted runs reused in privileged builds without integrity verification.

### Trust-tiered pipeline

```mermaid
flowchart TD
    PR["Untrusted PR / fork"] --> VALID["Validation job: read-only, no production secrets"]
    VALID --> REVIEW{"Required checks + review + protected merge"}
    REVIEW -- "Reject" --> STOP["No release"]
    REVIEW -- "Approved" --> MAIN["Trusted source revision"]
    MAIN --> BUILD["Isolated release builder"]
    BUILD --> TEST["Tests + dependency/security evidence"]
    TEST --> ATTEST["Provenance + SBOM + signature"]
    ATTEST --> VERIFY{"Policy verifier"}
    VERIFY -- "Reject" --> HOLD["Quarantine / finding"]
    VERIFY -- "Allow" --> DEP["Authorized deployment"]
    DEP --> RUN["Runtime digest reconciliation"]
```

**Important:** This diagram illustrates boundaries; it may be implemented via different jobs/workflows, but source conditions, identity, approvals, and permissions must be **verified by runtime events**, not merely by job names.

### GitHub Actions YAML – least privilege (example)

```yaml
# Illustrative validation workflow, not a complete release workflow.
name: pr-validation
on:
  pull_request:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout reviewed context
        uses: actions/checkout@PIN_TO_REVIEWED_COMMIT_SHA
      - name: Explain validation
        run: echo "Run tests without production publish credentials"
```

`PIN_TO_REVIEWED_COMMIT_SHA` is a placeholder; pin the full commit SHA/version per policy for the action and review updates. This example **contains no actual build/test steps**, does not prove release compliance, and should not be copied as-is into production. For `pull_request_target` or similar workflows, assess separately: a privileged event combined with checking out untrusted PR code can expose secrets.

### Separate release job

Release jobs should only run on **approved source revisions**, with protected environments/approvals per policy, minimal permissions, short-lived identity/OIDC tokens, and strict repo/ref/workflow/audience conditions. Do not set `id-token: write` across all jobs if only one job needs federation.

**A job with write tokens is not automatically authorized to release.** Check target repository, release branch/tag, environment, approval, artifact subject digest, build-run provenance, and delegation conditions.

## 18. Hermetic, reproducible, and deterministic builds

Three related but distinct terms:

| Term | General meaning | Assurance benefit |
| --- | --- | --- |
| **Hermetic build** | Build uses only defined inputs and does not arbitrarily read external environments/sources outside permitted scope. | Reduces unknown dependencies and impact from altered environments. |
| **Reproducible build** | An independent party can produce equivalent/byte-identical output under defined conditions. | Helps verify outputs can be generated from declared inputs. |
| **Deterministic build** | Given identical inputs/conditions, output is stable and independent of uncontrolled randomness/timestamps. | Supports reproducibility and diffing. |

Hermeticity does not guarantee reproducibility if the toolchain produces nondeterministic output. Reproducible output does not prove source safety or builder trustworthiness if everyone uses **the same malicious input**.

### Sources of output differences

- Timestamps in JAR/ZIP, filesystem iteration order, locale/timezone.
- Unpinned compiler/JDK versions and flags.
- Dependencies using dynamic versions/changing artifacts.
- Download scripts from unpinned URLs or environment-dependent fetches.
- Build-time environment variables/secrets altering the artifact.
- Base images referenced by mutable tags.
- Generated code varying due to random seeds or nondeterministic ordering.

### Assurance test

Rebuild the same release source and dependency inputs in two trusted, isolated builders; compare artifact bytes/digests or normalized components per the reproducibility profile. If they mismatch, record the **root cause and scope**; do not alter or re-hash artifacts to force a match without understanding why.

**Do not require every project to achieve bit-for-bit reproducibility immediately.** It is a technique to raise assurance within a strategy combining trusted builders, verified inputs, provenance, artifact policies, and independent review.

## 19. Signatures, digests, and attestations: how they relate

### Digest

A cryptographic digest like SHA-256 identifies artifact bytes with negligible collision probability when properly used. However, **if an untrusted source publishes a hash alongside a binary, an attacker can swap both**. Digests support immutable references and equality checks, **not publisher authentication**.

### Signature

A signature binds data/digest to a **private key or signing identity** accepted by the verifier. Verify **trust root, signer authorization, key status/identity, signature validity, subject digest, timestamp, and policy**. A valid signature does not mean the binary contents are benign.

### Attestation

An attestation is a structured statement about an artifact or process, which can be signed/packaged with an authentication mechanism. Examples:

- Build provenance (source, builder, workflow, materials).
- SBOM attestation binding an SBOM to an artifact digest.
- Test result attestations per policy.
- Vulnerability scan results or approvals, with limitations and issuer.

### in-toto and DSSE

Mechanisms like **in-toto** describe and link steps/materials/products of a supply chain; **DSSE (Dead Simple Signing Envelope)** supports signing payloads in an envelope with an explicit payload type. Not every DSSE envelope is trustworthy provenance; the verifier must still check **predicate type/schema, trusted identity, subject digest, and policy fields**.

### When should signatures be verified?

1. At release/publish time.
2. At deployment admission/GitOps reconciliation.
3. During runtime inventory checks or rollbacks to older versions.
4. During incident investigation or release event reconstruction.

Do not verify only once on a developer laptop and then let production pull mutable tags without a gate.

## 20. Sigstore/cosign and keyless signing

**Sigstore** is a set of technologies supporting artifact signing, verification, and publisher transparency, often including tools like **cosign**, identity/certificate services, and transparency logs depending on profile. In **keyless signing**, short-lived identities can be proven via OIDC and certificates; the term "keyless" **does not mean no cryptographic keys are used**.

### Conceptual sequence

1. A trusted release job requests an identity token under environment, repository, workflow, and claim conditions.
2. The signing workflow obtains an attestation of signer identity per the trust root/profile.
3. The artifact is bound by digest and signed or attached with an authenticated attestation.
4. Transparency log/verification bundle evidence is stored or checked in the appropriate mode.
5. Deployment policy verifies **issuer, identity, signature, artifact digest, provenance, and conditions**.

### Example policy verification record (illustrative)

```yaml
artifact_policy:
  subject:
    registry: "registry.example.org"
    image: "education/learning-api"
    digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  signer:
    oidc_issuer: "TRUSTED_ISSUER_URL"
    identity: "APPROVED_RELEASE_WORKFLOW_IDENTITY"
  provenance:
    allowed_source_repository: "APPROVED_REPOSITORY"
    allowed_branch: "PROTECTED_RELEASE_BRANCH"
    allowed_builder_identity: "APPROVED_BUILDER"
  require:
    - "valid_artifact_signature"
    - "matching_subject_digest"
    - "verified_provenance"
    - "approved_release"
```

**This is not official syntax for cosign, Kyverno, or any specific policy engine.** It expresses the data requiring verification. Production code must use the actual CLI/API, trust roots, certificate identity matching, transparency policies/bundles, clock considerations, and a reviewed policy engine/version.

### Risks to check

- Signer identity wildcard allowing any repo/branch in the organization.
- Builds from untrusted PRs still granted release signing identity.
- Verifier checks only "signature exists" without checking signer/source/workflow.
- Artifact and attestation digests do not match.
- Compromised credential/signing key lacks a revocation/incident path.
- Transparency log is unreachable and the verifier fails open against policy.
- Missing/expired evidence treated as "no risk."

**Keyless signing requires identity governance**, not just the act of signing. If CI workflows or OIDC trust policies are overly broad, a valid signature can still represent an unauthorized build.

## 21. Release provenance bound to approved changes

A practical release policy does not just ask "is the image signed?", it must verify **that the source revision was approved for release**.

### Release authorization chain

| Checkpoint | Claim | Evidence |
| --- | --- | --- |
| Source approval | Commit/tag belongs to protected source and passed checks. | PR history, approvals, branch protection. |
| Trusted build | Release build used approved workflow/builder and permissions. | Build run ID, identity claims, runner policy. |
| Input integrity | Dependencies/toolchain met resolver policy. | Lock/verification, build materials, SBOM. |
| Output identity | Artifact digest is immutable. | Registry manifest digest and build record. |
| Attestation | Provenance points to right subject/source/builder. | Verified statement, predicate fields, trust root. |
| Security gates | Quality/security findings handled per risk policy. | Test/scan reports, exception approvals and expiry. |
| Release approval | Authorized decision-maker approved promotion. | Change/release record, environment approval. |
| Deployment | Only approved digest runs in target environment. | Admission logs, GitOps/deployment history, runtime image IDs. |

### Promotion instead of arbitrary rebuilds

Rebuilding the same source revision per environment can produce different artifacts due to toolchain/timing/dependencies. A useful governance approach is **promoting the same immutable artifact digest** from test/staging to production, preserving identity and evidence, while managing environment configs/secrets separately.

If per-environment rebuilds are mandatory, treat them as **separate artifacts**, each with its own provenance/scans/approvals and verification, rather than reusing signatures from an older build.

### Release approval differs from release signature

A technical signature proves signing identity; release approval proves an authorized decision. A service account may have permission to sign without having authority to approve business/risk exceptions. Separate these two assertions in policy.

## 22. Artifact registries, tags, and immutable references

A container registry or Maven repository is a **distribution boundary**. Scanned/signed artifacts can be replaced or misreferenced if deployed via mutable tags or uncontrolled versions.

### Rules

- Use **immutable digests** as identifiers when promoting/deploying, rather than relying solely on `latest` or `stable` tags.
- Restrict who can push, retag, overwrite, delete, alter retention, and manage registry credentials.
- Protect registry endpoints and TLS connections; audit account/service permissions.
- Combine registry access policies with provenance verifiers, as presence in a registry does not prove approval.
- Maintain archives/backups/replication per availability and incident recovery needs.
- Manage artifact retention alongside SBOMs/provenance/test reports so historical releases can be investigated.
- When deleting/revoking a release, check impact on rollback/DR and downstream consumers.

### Illustrative Kubernetes workload

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: learning-api
  template:
    metadata:
      labels:
        app: learning-api
    spec:
      containers:
        - name: learning-api
          image: registry.example.org/education/learning-api@sha256:REPLACE_WITH_REAL_64_HEX_DIGEST
          ports:
            - containerPort: 8080
```

**The placeholder digest is not deployable.** A manifest with a digest mitigates tag mutability; Kubernetes does not automatically verify signatures/provenance per policy unless admission/deploy verification is configured and bypass paths are protected.

### Container base images

A signed application image can still contain weak base OS/JRE dependencies. Policy should verify **base image identity/digest, update cadence, EOL, vulnerability/reachability, rootless/nonroot posture per requirement, and runtime compatibility**. Periodic rebuilds are sometimes necessary even without source changes to pick up base image patches.

## 23. Admission policy and deployment enforcement

An **admission controller/GitOps deploy gate** is an appropriate point to block non-compliant artifacts before execution. However, enforcement must **cover actual paths**:

- Deployments, Jobs, CronJobs, init containers, and sidecars.
- Direct kubectl/admin changes, break-glass paths, operators, and auto-updaters.
- Different production clusters/regions/tenants.
- Rollbacks to older images and republished tags.
- Image registry mirrors, multi-arch manifests, and platform-specific digests.
- Verifier errors, trust root rotation, registry outages, and missing attestations.

### Sample decision flow

```mermaid
flowchart TD
  REQ["Deploy request: image digest + context"] --> AUTH["Authorize deploy actor / environment"]
  AUTH --> DIG["Resolve immutable subject digest"]
  DIG --> SIG["Verify signature / trusted issuer and identity"]
  SIG --> PROV["Verify provenance: source, builder, workflow, subject"]
  PROV --> EVID["Verify gates: SBOM, scan, approval, exceptions"]
  EVID --> DEC{"Policy decision"}
  DEC -- "Denied / unknown" --> HOLD["Block / quarantine / investigate"]
  DEC -- "Allowed" --> RUN["Admit workload"]
  RUN --> RECON["Runtime digest and drift reconciliation"]
```

### Contextual policy checks

| Condition | Example |
| --- | --- |
| Namespace/environment | Production only accepts approved releases. |
| Image origin | Registry and repository are on the approved allowlist. |
| Signer | Specific OIDC issuer/identity or key in the trust profile. |
| Provenance | Approved source repo/ref/build workflow and matching digest. |
| Security evidence | Valid SBOM, scan/vulnerability disposition, release approval. |
| Exception | Exception scoped by artifact digest, scope, approver, expiry. |
| Failure behavior | Unknown/offline verifier does not default to allow on critical paths if policy requires deny. |

**Do not copy an admission rule from documentation without testing bypass and outage cases.** Staged rollout (audit mode → enforce), canary, and emergency approvals may be needed to avoid breaking systems when trust bundles/registries fail; however, security obligations must not be bypassed without control.

## 24. Runtime inventory and drift detection

Even when release gates are sound, runtime can drift due to **manual hotfixes, auto-updates, operator overrides, image tag drift, mutable configurations, sidecars, or compromised platform accounts**.

### Reconciliation workflow

1. Read the **approved release inventory**: service, environment, image digest, source revision, policy/provenance references.
2. Collect **running workload image IDs/digests** from orchestrator/runtime within scope.
3. Compare and classify differences (expected rollout, emergency exception, unknown).
4. Verify whether secrets/config/permission changes affect security requirements.
5. Raise alerts/findings for unknown digests or policy bypasses, with owners and evidence.
6. After remediation, retest admission/rollout and verify production contains no off-allowlist artifacts.

### Runtime evidence has limits

An image digest match does not prove the container process has not been exploited, the filesystem/runtime has not been mutated, or a third-party agent has not injected behavior. Combine **runtime posture, IAM, egress, process monitoring, and incident controls** when risk requires. Do not use artifact provenance as a substitute for all runtime security.

## 25. CI credentials, workload identity, and secrets

CI/CD can hold high-value credentials. If an untrusted build step can read a cloud deploy token, an attacker can bypass most source reviews.

### Principles

- **Short-lived federated credentials** via OIDC/workload identity where appropriate, replacing long-lived shared secrets.
- Scope trust policies strictly by verifiable **issuer, audience, repository, branch/ref, workflow identity, and protected environment**.
- Separate build identity (read), publish identity (write registry), deployment identity (rollout), and production runtime identity (data access).
- Do not allow PR jobs, untrusted third-party actions, or arbitrary scripts to run with release privileges.
- Environment approvals/least privilege for production, not merely UI toggles.
- Key/secret rotation, revocation, and audit; ensure credentials never persist in public artifacts/caches.
- Restrict CI runner network access to required resources.
- Maintain an incident runbook for OIDC trust compromise, leaked signing keys, or registry tokens.

### Example permission model

| Job | Required permissions | Must not have |
| --- | --- | --- |
| **PR validate** | Read source + public/approved dependency resolution. | Release signing, push production images, deploy secrets. |
| **Trusted release build** | Read protected revision, publish draft artifacts and attestations within scope. | Arbitrary production data read, IAM admin. |
| **Release promotion** | Verify/approve subject digest, then promote per environment. | Modifying source/attestations to legitimize unauthorized builds. |
| **Production deploy** | Roll out verified digest to target namespace/service. | Global cluster-admin, unrestricted registries. |
| **Runtime service** | Minimum business access. | CI management, release signing, or registry write permissions. |

### OIDC is not a silver bullet

If a trust policy lets any repository or any branch in an organization assume a production role, an attacker can create/compromise a weak repo and obtain a valid token. Test that **untrusted repos/refs/environments/workflows** cannot assume the role, not just the valid path.

## 26. Vendors and shared responsibility

A software supply chain may rely on VCS SaaS, CI providers, artifact registries, dependency repositories, cloud KMS, malware scanners, or container security tools. Each vendor has a distinct control scope.

| Party | May provide | Remains the organization's responsibility |
| --- | --- | --- |
| **VCS provider** | Branch protection, audit events, security APIs. | Who has permissions, review policy, bypass monitoring. |
| **CI provider** | Runner isolation, OIDC identity, logs, attestations. | Trusted workflows, permissions, source/build policy. |
| **Package registry** | Package hosting, metadata, access controls. | Dependency selection, namespace mapping, validation. |
| **Artifact registry** | Storage, immutability settings, IAM, replication. | Digest trust, signer/provenance policy, promotions. |
| **Cloud KMS/signing** | Key operations, audit, and isolation per configuration. | Key policy, identity binding, rotation/incident response. |
| **SCA vendor** | Component/CVE mapping and findings. | Coverage, prioritization, VEX/risk decisions, and remediation. |
| **Admission/GitOps vendor** | Enforcement engine and policy evaluation. | Policy semantics, fail behavior, bypass coverage. |

### Third-party evidence review

- Which services/profiles/versions are covered by independent reports, certifications, or control documentation?
- Which controls are operated by the provider vs **complementary customer controls**?
- Does evidence match the timeframe/scope of the release being assessed?
- Does the provider support incident notification, provenance/attestation export, forensic logs, and artifact deletion/rollback?
- During an upstream outage/compromise, can the organization **build/publish/deploy/recover** through a controlled alternative?

**A CI provider's certification does not prove an application's release job is securely configured.** Shared responsibility must map from requirements to real owners and evidence.

## 27. Secure software updates and client distribution

Not every product runs behind Kubernetes admission. Mobile apps, desktop clients, plugins, firmware, or self-updating apps have their own **update trust chain**.

### Key risks

- Release manifest modified by attacker, pointing to a different binary.
- Signing key compromised or granted to an unauthorized workflow.
- Rollback to a vulnerable version if the updater lacks proper version/rollback protection.
- Mirror/CDN serves different bytes while the client checks only URL or TLS.
- Partial updates or interrupted downloads leave clients corrupted.
- Private artifacts published to public channels.

### Requirements to consider

1. Update metadata is authenticated via trust root and signature per profile.
2. Artifact bytes are digest-checked against authenticated metadata.
3. Version/expiration/rollback policies and key rotation/recovery exist.
4. Updates are atomic or have integrity-preserving rollback/repair paths.
5. Channels/recipient groups are accurate; artifacts are not misdelivered across tenants/clients.
6. Logs and release metadata suffice to determine who received which version.

Frameworks like **The Update Framework (TUF)** provide design patterns for metadata, roles, threshold signatures, and defending against update attacks; consult the appropriate standard/profile. Do not assume any update mechanism matches TUF-level protection merely because it checks SHA-256.

## 28. Incident response: compromised upstream package or build pipeline

When a dependency or builder is compromised, the first question is not "is there a CVE yet?" but **which artifacts, builds, environments, and consumers may be affected**.

### Illustrative workflow

1. **Intake:** receive advisory/indicator from maintainer, registry, CI, threat intel, SOC, or internal audit; record confidence and timestamp.
2. **Contain:** prevent use of suspect packages/artifacts, restrict publishing/deployment, and isolate credentials per incident policy.
3. **Scope:** use dependency graphs, digest-bound SBOMs, provenance, build logs, registry inventory, and runtime image IDs to identify affected releases.
4. **Credential review:** inspect whether build tokens, OIDC trusts, signing identities, deploy keys, registry permissions, and secrets were exposed.
5. **Assess impact:** affected data/tenants/regions, privileged code execution, lateral movement, persistence, and customer obligations.
6. **Remediate:** remove/bump dependency, fix build workflow, rotate/revoke keys, rebuild from a trusted clean environment.
7. **Verify:** build/attest/scan/test the new artifact; deploy only approved digests, verify runtime drift.
8. **Recover:** support rollback/restore if safe, reconcile data/configs, and maintain service continuity.
9. **Communicate:** stakeholder/customer/vendor notifications per policy/contract/law.
10. **Post-incident:** update threat model, control/evidence coverage, findings, exceptions, and regression tests.

### If a signing key is leaked

**Removing the key from source code is not enough.** Identify which artifacts were signed while the key could have been abused, revoke/rotate trust per supported mechanism, evaluate verifier cache/offline cases, and reissue artifacts from trusted sources if needed. A valid signature with a compromised key **is no longer sufficient evidence** of release trust during the exposure window.

### If provenance is lost or invalid

Do not automatically allow an artifact just because the build "looks like" the previous version. Re-verify from independent sources and make an appropriate release/risk decision; missing evidence must be recorded as **NOT VERIFIED** or a policy-compliant exception, never converted to PASS.

## 29. Malware, secret exposure, and code execution in builds

Building is not merely passive compilation. Plugins, code generators, test hooks, post-install scripts, and custom tasks can **execute code** with CI privileges.

### Security invariants

| Invariant | How to check |
| --- | --- |
| Untrusted build scripts cannot read release signing secrets. | Restricted runners, secret-less PR tests. |
| Arbitrary network downloads are not used as inputs without recording/verification. | Egress controls, build logs, dependency graphs. |
| Artifacts do not contain passwords/API tokens/SSH keys. | Secret scanning on source, image layers, and artifacts. |
| Build outputs cannot be modified outside approved processes. | Digest + signing/provenance binding. |
| CI caches cannot be escalated across trust levels. | Cache namespaces, poisoning negative tests. |
| Build logs do not expose secrets or test/prod PII. | Log review/redaction, data minimization, retention. |
| Tests/linters do not use production user data out of scope. | Test data policies, access audits. |

### Scanners should be used as sensors

Malware/secret/vulnerability scanners can miss obfuscation, runtime-only triggers, post-scan generated files, or unrecognized secret formats. Combine **prevention controls** (isolation, permissions, publish gates) with **detection controls**; do not treat "scan green" as absolute proof.

## 30. Case study: dependency confusion in the grading service

### Context

The `grade-worker` team has an internal library with package coordinate `com.acme.education:grade-rules`. A resolver configuration allows searching both an internal registry and a public repository without namespace restrictions. During a version change, CI resolved an artifact from a source other than the expected internal repository. The build and basic unit tests still passed; the image was pushed to the registry and tagged `stable`.

### Control gaps

| Layer | Observation | Finding |
| --- | --- | --- |
| Dependency source | Internal group not restricted to internal registry. | Flawed resolver trust boundary; dependency confusion risk. |
| Version/integrity | No verified bytes/supplier mapping for internal coordinate. | Cannot confirm the artifact was authorized. |
| Build pipeline | Job has registry publish permissions and broad network egress. | High blast radius if build step is malicious. |
| Tests | Unit tests only check narrow business results. | Do not prove dependency origin or absence of malicious behavior. |
| SBOM | Records package name/version without registry origin. | Inventory insufficient to establish trusted source. |
| Release | Image pushed via mutable tag without provenance predicate check. | Allows promoting builds from unapproved sources. |
| Runtime | Running digest not reconciled with approved release. | Difficult to scope erroneous deployments. |

### Calibrated risk assessment

Actual **malware** cannot be concluded solely from an uncontrolled resolver. However, it is a design/implementation finding that enables artifact substitution. Examine **resolved dependency evidence, artifact bytes, publisher/registry logs, build traces, and runtime scope** before concluding a specific compromise occurred.

### Treatment

1. Isolate/halt promotion of suspect artifacts per incident/change authority.
2. Identify resolved package origin, hashes, release versions, and affected images.
3. Lock down internal namespaces via repository exclusivity and fix resolver policy.
4. Inspect build runners/credentials; rotate if evidence or significant risk exists.
5. Rebuild using trusted toolchain and verified dependencies.
6. Generate new SBOM/provenance/signature bound to the exact artifact digest.
7. Configure release/admission gates verifying source, builder, artifact, and policy.
8. Deploy the fixed release and reconcile runtime digests; check for data/secret exposure.
9. Run negative tests with simulated sources **in a private environment**, without abusing public registries.
10. Close the finding only when controls pass testing and operating evidence exists—not merely when `settings.gradle.kts` is merged.

### Bounded assurance statement

"In release R of `grade-worker`, internal groups are restricted to approved registries, resolved artifacts undergo integrity verification, build provenance is bound to approved workflows/sources, image digests are verified at deployment, and runtime is reconciled. Legacy packages of unverified origin are tracked in a separate finding."

This is a testable claim, not a declaration that all dependencies are permanently safe.

## 31. Traceability matrix: risk → requirement → control → test → evidence

In security assurance, **traceability** verifies that a claim has sufficient evidence from design through operations. Keeping a spreadsheet saying "scanner enabled" does not prove each threat/requirement was verified.

| Risk/Threat | Requirement | Control | Test | Valuable evidence | Limitations |
| --- | --- | --- | --- | --- | --- |
| Dependency confusion on internal package. | `SC-REQ-03` | Exclusive repository mapping + checksum/source review. | `TC-SC-03/04` | Resolver logs, approved repository config, negative test. | Does not prove package lacks malicious code. |
| Untrusted PR steals release secret. | `SC-REQ-04/10` | Isolated PR jobs, least-privilege OIDC. | `TC-SC-07/08` | CI permission map, denied assumptions, logs. | Identity policy still depends on VCS/CI config. |
| Runner alters artifact after scan. | `SC-REQ-05/06` | Digest binding + trusted provenance + release gate. | `TC-SC-12/13` | Matched digest, verifier result, attestation. | Does not detect all malicious behavior in artifact. |
| SBOM misses native/image layers. | `SC-REQ-07` | Build/image SBOM reconciliation. | `TC-SC-16/17` | Coverage report, component comparisons. | Tools may not support all package ecosystems. |
| Known exploitable dependency reaches prod. | `SC-REQ-08` | SCA, risk triage, release remediation gates. | `TC-SC-19/20` | Advisory report, disposition, new artifact evidence. | Does not guarantee zero-day absence. |
| Unauthorized image reaches prod. | `SC-REQ-09` | Admission verified digest/source/signer. | `TC-SC-23/24` | Deny events, admission config, running digest. | Direct/admin bypass paths must be tested separately. |
| Signing key or publisher compromise. | `SC-REQ-10/12` | Key lifecycle, trust root rotation, incident plan. | `TC-SC-27/28` | Revoke test, affected artifact scope, releases. | Offline verifiers/caches may lag on revocation. |
| Legacy vulnerable image persists post-fix. | `SC-REQ-11/14` | Inventory, rollouts, drift monitoring. | `TC-SC-29/30` | Runtime inventory diff, remediation/retest. | Does not by itself prove runtime integrity. |

### Sample assurance case

**Claim C1:** "Production release `learning-api` version R originates from a source and build/deploy path compliant with supply chain policy."

**Subclaims:**

1. **C1.1** Source revision was approved via review and protected branch.
2. **C1.2** Builder, workflow, and permissions meet policy.
3. **C1.3** Dependencies/toolchain were resolved per approved sources and integrity controls.
4. **C1.4** Artifact digest is properly bound to provenance, SBOM, and security assessment results.
5. **C1.5** Release approval and admission decisions rely on valid identity/digest/policy.
6. **C1.6** Runtime deployment actually uses the approved artifact with no unresolved drift.

**Evidence:** source review records, CI identity/build traces, resolved dependency graph, SBOM, attestation verification result, signed release records, deploy decision log, runtime image IDs.

**Limitations:** C1 does not assert the application has zero vulnerabilities, business authorization is completely secure, or the cloud provider cannot be compromised. Those claims require separate controls and assessments.

## 32. Test suite for software supply chain assurance

The test IDs below are **internal samples**. Never attack public registries, third-party CI, or production signing keys outside authorized scope. Use synthetic packages/artifacts in an **isolated test registry** and sandbox CI.

| Test ID | Scenario | Expected result / evidence |
| --- | --- | --- |
| **TC-SC-01** | Unauthorized contributor attempts direct push to protected branch. | Push/force-push blocked; audit event logged with details. |
| **TC-SC-02** | Workflow/release manifest modified without required reviewer. | Merge/release gate rejects; bypass logged if permitted. |
| **TC-SC-03** | Internal namespace collides with a fake package in test external registry. | Resolver blocked from external fetch; logs prove origin. |
| **TC-SC-04** | Typo dependency resembling an approved name is added. | Review/allowlist/verification gate detects; package not executed. |
| **TC-SC-05** | Build uses dynamic version or changing artifact violating policy. | Dependency policy detects; build blocked or exception required. |
| **TC-SC-06** | Gradle wrapper/plugin/source checksum mismatch. | Integrity validation fails; build/release halted. |
| **TC-SC-07** | PR from fork requests production secret/release token. | Secret/token withheld; job has read-only permissions. |
| **TC-SC-08** | Untrusted repo/ref/workflow requests cloud production role via OIDC. | STS trust policy denies; IAM audit recorded. |
| **TC-SC-09** | Authorized protected release workflow requests role for valid audience/env. | Only scoped permissions granted, expiring per policy. |
| **TC-SC-10** | Runner/caches from untrusted job injected into release job. | Job/cache isolation or integrity validation blocks unauthorized reuse. |
| **TC-SC-11** | Build run twice from controlled inputs per reproducibility profile. | Outputs match or all discrepancies are explained and evaluated. |
| **TC-SC-12** | Single byte of artifact altered after signing/attestation. | Digest/signature/provenance gate rejects. |
| **TC-SC-13** | Attestation from image A applied to image B. | Subject digest mismatch; deployment blocked. |
| **TC-SC-14** | Valid signature but issuer/identity not in allowlist. | Verifier rejects; never assumes "signed = approved." |
| **TC-SC-15** | Valid provenance signature but source/ref/builder outside policy. | Release/deploy gate denies. |
| **TC-SC-16** | Build SBOM has app dependencies but misses base OS/JRE packages. | Coverage check flags gap or requires supplemental BOM. |
| **TC-SC-17** | SBOM bound to wrong artifact digest or tampered with. | Binding/attestation/integrity test fails. |
| **TC-SC-18** | Package present in transitive graph but absent from top-level manifest. | Resolved-graph/SBOM inventory captures it for owner review. |
| **TC-SC-19** | Scanner detects advisory with available fix. | Finding triaged, owner acts, release gate enforces policy. |
| **TC-SC-20** | VEX states `not_affected` without rationale or for wrong product version. | Risk/assessor rejects automatic exemption. |
| **TC-SC-21** | EOL or unapproved-source base image introduced. | Image policy detects and blocks/raises finding. |
| **TC-SC-22** | Release job publishes artifact without approved source revision. | Release policy denies; no production promotion created. |
| **TC-SC-23** | Deploy image from disallowed registry or missing attestation. | Admission gate denies per policy. |
| **TC-SC-24** | Deploy image signed by foreign trust root or invalid signature. | Admission gate denies, recording full decision evidence. |
| **TC-SC-25** | GitOps manifest points to `latest` instead of approved digest. | Policy detects mutable reference and rejects. |
| **TC-SC-26** | Admin attempts to bypass controller via direct deployment path. | Permission/admission controls deny, or break-glass properly audited. |
| **TC-SC-27** | Lab simulation of signing identity compromise/trust root rotation. | Verifiers update trust, reject per policy, impact scope clear. |
| **TC-SC-28** | CI token/registry credential revoked in drill. | Publishing/deploying fails; no active permissions outside policy. |
| **TC-SC-29** | Unapproved image version running due to drift. | Monitor creates finding identifying namespace, workload, digest, owner. |
| **TC-SC-30** | Dependency fix merged while runtime still runs old image. | Ticket cannot close PASS for production until deployed/reconciled. |
| **TC-SC-31** | Upstream package registry inaccessible during clean rebuild. | DR/mirror policy evaluates failure/recovery and integrity controls. |
| **TC-SC-32** | Artifact deleted from registry while release needs rollback. | Restored/rebuilt from trusted inputs per runbook, evidence intact. |
| **TC-SC-33** | Fake package/build step attempts to leak test secret into artifact/logs. | Scan/isolation controls detect; evidence leaks no real secrets. |
| **TC-SC-34** | Admission verifier or transparency evidence service unavailable. | Failure behavior follows policy; never auto-allows in protected env. |
| **TC-SC-35** | Approved artifact relies on an expired CVE-risk exception. | Policy/exception expiry check denies or reopens finding per rule. |
| **TC-SC-36** | Release metadata alters source commit/approval post-attestation. | Promotion check rejects mismatch, audit event saved. |
| **TC-SC-37** | One cluster disables admission policy while others enforce it. | Coverage monitoring detects; claim rated partial/NOT VERIFIED. |
| **TC-SC-38** | CI security scan skipped yet pipeline stays green. | Mandatory gate detects missing evidence and prevents PASS. |
| **TC-SC-39** | Simulated incident with compromised dependency. | Can query affected SBOMs/digests/releases/tenants and isolate/rebuild. |
| **TC-SC-40** | Policy/provenance schema version changes or verifier upgraded. | Regression tests prove valid allow/deny behavior and compatibility. |

### Test case record

Each test must specify:

- Requirement/control ID and target **artifact digest/release**.
- Trusted/untrusted actor identity, environment, and trust boundary tested.
- Source revision, CI run ID, dependency registry/base image, and builder configuration.
- Test data (synthetic packages/secrets), expected outcome, negative conditions.
- Observed decision logs, signatures/provenance/scan artifacts, and runtime evidence.
- Build/policy/verifier versions, executor, date/time, repeatability.
- Cleanup, rollback, gaps, and untested scope.

**A passing signature test does not prove a vulnerability scan passed.** A passing admission test on one cluster does not prove all clusters/namespaces enforce it. Conclusions must match **empirical scope**.

## 33. Evidence package for an auditable release

When an assessor audits a `learning-api` release, an evidence package should answer **who created what, from where, how, at which version, and why it is permitted to run**.

| Artifact | Required contents | Evidence risks |
| --- | --- | --- |
| **Source/change records** | Approved commit, review/branch protection, sensitive file changes. | Reviewers or branch policies may have been bypassed. |
| **Dependency inventory** | Direct/transitive graph, plugins, base images, registry origin. | Manifest may not reflect resolved bytes. |
| **SBOM** | Subject digest, format, components, relationships, generation metadata. | May miss native packages, dynamic downloads, image layers. |
| **SCA/advisory report** | Scope, DB freshness, findings, risk disposition, fixes. | Scanners miss zero-days or have false negatives. |
| **Builder/workflow identity** | Approved workflow, trigger, runner isolation, OIDC claims. | Logs cannot prove trusted isolation if runner was compromised. |
| **Build provenance** | Subject digest, source, builder, build type/materials per specification. | Attestation may lack data or come from untrusted issuer. |
| **Artifact digest/signature** | Immutable image/JAR identity, signer/issuer, validation result. | Trust policy overly broad; key leaked. |
| **Release authorization** | Approver, target environment, exception disposition, and version. | Approval not bound to exact digest or expired. |
| **Admission/deploy evidence** | Gate decisions, namespace/cluster, policy version, actual digest. | Direct/manual bypasses may go unrecorded. |
| **Runtime inventory** | Running image IDs/digests, services/regions/tenants. | Snapshot stale; process altered post-start. |
| **Incident/exception records** | Outstanding risks, affected releases, owner, deadline, retest. | Tickets closed without production verification. |
| **Continuous monitoring** | Registry/source/policy drift, vulnerable components, cert/secret expiry. | No alerts when sensors fail. |

### Evidence quality

An artifact is useful if it satisfies:

1. **Relevance:** tied to the exact release, environment, requirement, and claim.
2. **Integrity:** metadata and contents are verifiable for integrity/authenticity.
3. **Provenance:** known who/which tool generated it and under which workflow.
4. **Completeness:** critical sources, dependencies, plugins, image layers, CI, deploy, and runtime are covered.
5. **Freshness:** reflects source/build/policy/verifier for the assessed period.
6. **Consistency:** artifact digest matches across SBOM, provenance, signature, registry, and runtime.
7. **Repeatability:** verification can be re-checked and lineage traced within reasonable bounds.
8. **Confidentiality:** no signing secrets, source tokens, production credentials, or PII in audit packages.
9. **Independence:** assessors do not rely solely on implementer reports; independent trust-domain verification exists where appropriate.
10. **Limitations:** explicitly states unchecked vendors/regions, incomplete SBOMs, or compromised trust assumptions.

### "Sufficient evidence" does not mean keeping all logs forever

Retention must follow **retention/security/privacy policies**, stripping excess secrets/PII and protecting read access and evidence integrity. Store **signed digests, reference IDs, and verified results** rather than duplicating sensitive raw data.

## 34. Assessment statuses: PASS, FAIL, NOT VERIFIED, and exceptions

| Status | Condition | Example |
| --- | --- | --- |
| **PASS** | Control achieves expected outcome with in-scope/timely evidence. | Admission denies unsigned/unapproved image in tested cluster. |
| **FAIL** | Evidence shows an applicable requirement is not met. | Production runner holds publish token during untrusted PR run. |
| **NOT VERIFIED** | Missing evidence, lost logs, unknown scanner coverage, or untested. | Only a signature screenshot exists; signer/provenance not checked. |
| **N/A** | Control is inapplicable by design/scope with justified review. | No client auto-update in verified server-only product. |
| **EXCEPTION** | Control applies, but gap is temporarily managed/accepted by authority if permitted. | Legacy binary lacks provenance; compensating controls/expiry exist. |

### Sample finding

| Field | Sample entry |
| --- | --- |
| Finding ID | `FIND-SC-03` |
| Requirement | `SC-REQ-06/09` – Verified provenance and deployment enforcement. |
| Scope | `learning-api` release R, production namespace X/cluster Y. |
| Expected | Only approved source/builder/artifact digests may be deployed. |
| Actual | Policy checks only image signature presence, not source revision or builder identity. |
| Evidence | Verifier config, synthetic signed unapproved image test, admission decision log. |
| Risk | Attacker or unauthorized workflow could publish/deploy artifacts signed by an overly broad identity. |
| Owner | CI/release control owner and platform owner. |
| Mitigation | Temporary digest allowlist + publisher restrictions + monitoring if approved. |
| Remediation | Policy checks provenance fields, signer trust, release approval, full coverage. |
| Retest | `TC-SC-13/14/15/22/23/24/26` and runtime drift check. |
| Closure | Independent assessor verifies fixed policy/build/cluster. |

If a finding is unfixed but has valid risk acceptance, the technical conclusion **does not become PASS**. Keep the gap, owner, scope, expiry, evidence, and authorizing authority explicit.

## 35. Exception management and changes without falsifying security status

### Exceptions may arise when

- A vendor only ships binaries without SBOM or provenance.
- A legacy system requires an EOL base image during migration.
- A partner provides a library over a private channel unsigned under the current profile.
- An emergency recovery environment must run an older artifact with an advisory.

**An exception record** needs the unmet requirement, data/service criticality, affected digests/versions, root reason, compensating controls, approver, time limit, remediation milestones, monitoring, and retest.

### Decision questions

1. Are there mandatory regulations/contracts the organization cannot waive?
2. Is there a lower-risk alternative, such as rebuilding from source, sandboxing the dependency, or restricting exposure?
3. Is the exception bound **strictly to a specific artifact digest and environment**, or overly broad for all future builds?
4. Is there evidence of compensating controls, or merely "we had a meeting"?
5. When expired or scope changes, does release policy automatically block or escalate?

**Never use permanent exceptions** to perpetuate unverified artifact sources. Exceptions manage risk gaps, not silent weakening of trust boundaries.

### Emergency releases

An urgent hotfix still requires a **trusted release path and traceability**; certain approvals may be shortened per authorized process, but never drop trusted sources, secret isolation, artifact identity, or rollback capability. Post-emergency, conduct retrospective review, backfill missing evidence, and run regression tests.

## 36. Continuous supply chain assurance and KPIs/KRIs

Supply chains constantly change: maintainers change, packages release, new CVEs appear, build providers update, signing certs expire, runner images change. An assessment on release day cannot prove all subsequent moments.

| Metric | Question tracked | Interpretation warning |
| --- | --- | --- |
| **Critical artifact inventory coverage** | How many releases/workloads have owner, digest, source, and registry? | Denominators omitting ephemeral jobs/sidecars inflate coverage. |
| **Verified provenance coverage** | How many production digests have provenance meeting trusted policy? | Having an attestation ≠ verified right issuer/source. |
| **SBOM coverage/completeness** | Does each digest have an SBOM covering critical dependencies? | Tools may lack native/dynamic component support. |
| **Known vulnerable component exposure** | Which CVEs/advisories exist in running artifacts? | CVE count ≠ exploitability and business risk. |
| **Mean time to remediate** | Time from finding confirmation to verified fix deployment. | Measuring PR merge time instead of deployment time is wrong. |
| **Unauthorized artifact attempts** | How many deploys/publishes failed signer/source/digest checks? | "0" could mean unenforced policy or lost logs. |
| **CI token privilege posture** | Which jobs/identities hold release/deploy capabilities? | Checking only YAML misses provider/IAM effective permissions. |
| **Mutable tag usage** | Number of workloads still using non-compliant mutable references. | Resolved tags may differ across nodes/times. |
| **Third-party component freshness** | Do packages, runtimes, base images have EOL/stale status? | Newer versions are not automatically safer if unreviewed. |
| **Exception age and scope** | Which gaps are overdue, multi-environment, or high-risk? | Risk acceptance does not automatically reduce technical exposure. |
| **Evidence freshness** | Do verifier/policy/source/build claims still match current releases? | Old evidence may be valid but for a different artifact. |
| **Runtime drift** | Which workloads run digests differing from approved releases? | Checking only Deployments misses Jobs/sidecars. |
| **Monitoring health** | Is scan/provenance/registry/admission telemetry intact? | Zero findings when sensors are off is not PASS. |

### Reassessment triggers

- New dependencies/plugins/base images, changing package publishers or maintainers.
- Critical security advisories, malicious package reports, compromised upstream accounts.
- Changes to CI runner types/providers/versions, workflow triggers, protected branches, or action pins.
- Changes to artifact registry/mirror/repository priority/namespace configurations.
- Changes to signing identities, OIDC issuers/trust conditions, certificates/trust bundles, or KMS policies.
- Adding deployment clusters/regions, sidecars, GitOps/operators, or alternative release paths.
- Upgrades to build output/provenance schemas/attestation verification tools.
- Incidents, missing evidence, unauthorized images, corrupted caches, secret leaks.
- Expired vendor reports, changed license/legal requirements, or contract updates.
- Expiring exceptions, bugfix releases not yet deployed to runtime, lost SCA coverage.

Each trigger requires an **impact assessment** to determine affected security claims, release digests, policies, tests/evidence, and owners. Not every minor change requires a full re-audit, but old results must never be used out of scope.

## 37. Roles & Responsibilities (RACI)

| Role | Responsibilities |
| --- | --- |
| **Supply chain security owner** | Baselines, security requirements, risk profiles, evidence/exception policies. |
| **Repository/source owner** | Branch/review controls, owners, code provenance, change audit. |
| **Dependency/package owner** | Registry policies, component inventory, updates, SCA/VEX triage. |
| **CI/platform owner** | Trusted builders, runners, OIDC, build isolation, logs, secret handling. |
| **Release/signing owner** | Artifact digests, trusted signing identities, provenance, release gates. |
| **Deployment/platform owner** | Admission, GitOps, environment controls, and runtime digest reconciliation. |
| **Application/service owner** | Dependency/runtime design, remediation, testing, and impact. |
| **Third-party/vendor owner** | Provider contracts, shared controls, incident readiness, evidence. |
| **Security assessor/auditor** | Independent testing, evidence quality, findings, and retesting. |
| **Business/risk owner** | Residual risk and exception decisions within proper authority. |
| **Incident response** | Scope investigation, containment, credential revocation, rebuild/recovery. |

R = Responsible, A = Accountable, C = Consulted, I = Informed.

| Activity | Security owner | Source/dependency owner | CI/release/platform | Assessor | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define supply chain baseline | **A/R** | C | C | C | I |
| Source review & dependency selection | C | **A/R** | C | C | I |
| Trusted builder/provenance/signing | C | C | **A/R** | C | I |
| Admission and runtime enforcement | C | I | **A/R** | C | I |
| SCA findings/remediation | **A** | **R** | R | C | C |
| Independent tests & assurance claims | C | C | C | **A/R** | I |
| Exception/residual risk decision | C | C | C | C | **A/R** |
| Incident triage/rebuild/revoke | **A** | R | R | C | C |
| Continuous monitoring & reassessment | **A** | R | R | C | I |

This is a sample RACI, not a mandatory organizational structure. Pipeline authors should not be the sole self-approvers of exceptions for their own releases; changes to trust roots/builders require authorized review.

## 38. Case exercises and solution hints

### A. Approved PR, but different image in production

A developer proves the source commit was reviewed. In production, the container digest differs from the CI run's digest.

**Question:** Can release authenticity be marked PASS?

**Hint:** No. Investigate artifact substitution/tag drift, release promotion, registry history, admission/runtime digests; reconcile provenance subject and approved source, and open a finding if out of policy.

### B. SBOM exists, but image scan status is unknown

The team provides a CycloneDX file generated from source last week. The production image was rebuilt with a new base JRE.

**Question:** Is the SBOM sufficient?

**Hint:** Require artifact digest binding, build/image layer coverage, transitive/OS packages, provenance, and scan evidence for the new release itself; an old file does not represent runtime.

### C. CI workflow uses a third-party action tag

A release job uses a third-party action referenced by a mutable tag and holds production publish permissions.

**Question:** Which controls should be improved?

**Hint:** Trusted action/version review, pinning by commit/digest where appropriate, least privilege, release secret isolation, update process, and negative tests; convenient tags do not guarantee immutable bytes.

### D. VEX states "not affected" without rationale

A vendor claims a product is unaffected by a CVE and sends a VEX without rationale/version scope.

**Question:** What should the assessor do?

**Hint:** Verify author/trust, affected product digest/version, vulnerability reference, code path/runtime evidence, and freshness; if missing, keep NOT VERIFIED rather than auto-exempting.

### E. Signed image from an unapproved source

A build job from a demo repository in the same org is granted a keyless signer identity and signs an image validly.

**Question:** Is the signature enough for production deployment?

**Hint:** No. Policy must verify issuer/identity, allowed repository, branch/workflow/builder, subject digest, release approval, and action/environment permissions.

### F. Builds from source, but not reproducible

Two builders produce JARs with different digests from the same commit; logs show different timestamps/JDK versions.

**Question:** Does this mean the source is malicious?

**Hint:** Do not jump to conclusions. This is a reproducibility/input-control gap; identify nondeterministic inputs, pin the toolchain, assess risk, and update the build profile.

### G. Internal dependency resolves from a public repository

The resolved graph shows an internal package group coming from a public registry.

**Question:** Does this prove an attack occurred?

**Hint:** Not yet, but it is a critical control failure/risk requiring verification of artifact origin/bytes, scans, release scope, CI tokens, and fixing repository mapping. Do not test by publishing malware.

### H. CVE fixed, but deployment unchanged

A PR bumping a dependency version merged and SCA on `main` is green, yet production still runs the old image digest.

**Question:** Can the finding be closed?

**Hint:** Not for the production claim. Rebuild, scan/provenance/sign the new digest, deploy approved artifact, verify runtime, and retest on the running release.

### I. Signing key leaked

An artifact-signing token/key was printed into a CI log. All prior images have valid signatures.

**Question:** Which evidence is no longer sufficient?

**Hint:** Signatures alone during the affected period are no longer sufficient trust evidence; determine exposure window, impacted digests, rotate/revoke, reissue verified artifacts, and audit CI/identities and runtime deployments.

### J. Admission bypassed in a DR cluster

The primary production cluster enforces provenance; the DR cluster still allows any image from the registry.

**Question:** What is the overall system assessment status?

**Hint:** Do not mark overall PASS. Document partial scope, test the DR cluster, add policy/bypass controls and evidence; may be FAIL or NOT VERIFIED depending on specific evidence.

## 39. Common misconceptions in the software supply chain

| Misconception | Why it is wrong | Correct approach |
| --- | --- | --- |
| "Source code was reviewed so release is safe." | Builder/dependency/registry/deploy can be altered. | End-to-end provenance and artifact verification. |
| "Signed artifact means no malware." | Signature verifies signer/bytes, not benign behavior. | Risk review, scanning, trusted builder/source. |
| "SHA-256 digest proves publisher." | Attacker can supply matching hash for a fake file. | Authenticated metadata/trust root and policy. |
| "Having an SBOM eliminates need for SCA." | Inventory does not detect vulnerabilities or reachability. | SCA + triage + evidence/update lifecycle. |
| "Zero CVEs means zero risk." | Zero-days, malicious code, false negatives exist. | Threat modeling, isolation, runtime controls. |
| "VEX not_affected always grants exemption." | VEX needs scope/rationale/trust/freshness. | Verify product/issue/evidence; record limitations. |
| "Pinning dependency versions makes them safe." | Pinned versions can be malicious/buggy, bytes or source untrusted. | Registry policy, checksums, provenance, risk review. |
| "Green CI proves build matched source." | Workflow/builder may be compromised or scans missing. | Provenance subject/source/builder + approved policy. |
| "Keyless signing means no signing keys." | Still uses keys/certs/identities with lifecycles and trust assumptions. | Identity governance, trust roots, and signer verification. |
| "Signatures alone suffice for Kubernetes." | Admission may not check or may allow bypasses. | Verified policy + negative tests + runtime reconciliation. |
| "Auto-updating base images is always good." | Updates can alter binaries without testing/approval. | Controlled updates, digests, scans, rebuild/release gates. |
| "Release tags are immutable." | Tags can be updated/moved depending on repo policy. | Immutable digests, protected tags, and audit. |
| "SLSA badge means all supply chain controls met." | Versions/profiles/tracks and implementation coverage vary. | Assess actual requirements and evidence. |
| "Reproducible builds prove clean source." | Malicious inputs can still build reproducibly. | Code/security review and trusted inputs. |
| "Signed exception turns control to PASS." | Residual risk ≠ implemented control. | Retain gap, time limit, remediation/retest. |
| "No alerts means no compromise." | Scanners/collectors/admission logs may be missing. | Coverage monitoring and independent tests. |

## 40. Final checklist and references

Before concluding that **software supply chain assurance** meets security objectives, check:

1. **Scope:** Have source, dependencies, build tools, CI, signing, registry, deploy, runtime, and third parties been inventoried?
2. **Risk model:** Are threat scenarios and trust boundaries analyzed by attacker type and asset?
3. **Source authority:** Are protected branches/tags, reviews, workflow ownership, and admin bypasses verified?
4. **Dependencies:** Are internal namespaces, repository mappings, direct/transitive graphs, plugin/base image trust, and update policies in place?
5. **Toolchain:** Do JDK/Maven/Gradle/compiler/build plugins have version, origin, and integrity controls?
6. **CI isolation:** Are untrusted PRs isolated from release secrets; are runners/caches separated by trust?
7. **Credentials:** Are OIDC/short-lived identities, issuer/audience/ref/workflow conditions, and least privilege enforced?
8. **Build definition:** Are approved source revisions, workflows, builders, materials, and runtime environments recorded?
9. **Provenance:** Does attestation include subject digest, source, builder, and trust model sufficient for the claim?
10. **Signature:** Does the verifier check exact signer/identity, trust root, digest, and validity, not just signature presence?
11. **SBOM:** Bound to exact artifact digest, covering required dependency types/image layers and generation/coverage metadata?
12. **Vulnerabilities:** Are SCA/advisories/VEX assessed by risk/reachability with owners/remediation?
13. **Release:** Are approved artifacts promoted by immutable digest; are exceptions/approvals bound to the exact digest?
14. **Registry:** Are push/overwrite/delete, retention, availability, mirroring, and audit permissions managed?
15. **Deployment:** Do admission/GitOps check origin, signer, provenance, security gates, fail behavior, and bypasses?
16. **Runtime:** Are running images/digests reconciled against approved releases across all clusters/regions?
17. **Software updates:** Do client/agent updaters have metadata authenticity, rollback/expiry, and recovery controls if applicable?
18. **Third parties:** Are shared responsibilities, provider control evidence, incident obligations, and limitations clear?
19. **Incident:** Is there a plan to identify affected builds/artifacts, revoke, quarantine, rebuild, roll back, and notify?
20. **Tests:** Positive, negative, spoofed signer, wrong digest, wrong source, CI permissions, dependency confusion, and outage cases?
21. **Evidence:** Complete, fresh, authentic, bound to release, free of secrets/PII, with clear scope?
22. **Findings:** Are PASS/FAIL/NOT VERIFIED/N/A/EXCEPTION distinguished with owners and retests?
23. **Governance:** Approved baseline, risk authority, exception expiry, independent assessment, and change controls?
24. **Continuous:** Do advisory/maintainer/registry/CI/deploy drift and monitoring coverage trigger reassessment?

**Remember:** The software supply chain is not protected by a single scanner, signature, or SBOM file. Trustworthy assurance is a **continuous chain of evidence** demonstrating that sources and dependencies are governed; builders, signing identities, and release policies are conditionally trusted; artifacts are identified by digest; deployments genuinely enforce policy; runtime can be reconciled; and every incident or change triggers reassessment.

### Guiding references

- **NIST SP 800-218 – Secure Software Development Framework (SSDF):** practice groups for preparing the organization, protecting software, producing well-secured software, and responding to vulnerabilities; verify against the applicable edition.
- **NIST SP 800-161:** Cybersecurity Supply Chain Risk Management (C-SCRM) practices for organizations/systems; connects risk, suppliers, controls, and oversight.
- **NIST SP 800-53 / SP 800-53A:** controls and assessment methods (examine, interview, test) related to supply chain, configuration, access, audit, and secure development.
- **SLSA Specification:** framework/assurance levels for build provenance and integrity; verify the exact version/track/profile applied.
- **OpenSSF Best Practices, Scorecard, Secure Software Development guidance:** risk-reduction signals for open-source projects and repository controls; scores do not replace security reviews.
- **in-toto Specifications and DSSE:** describing supply chain steps, signed attestations, materials/products, and envelope verification.
- **Sigstore/cosign Documentation:** artifact signing/verification, identities, certificates/trust roots, transparency policies, and release provenance attestations.
- **SPDX and CycloneDX Specifications:** BOM/component/relationship/security metadata formats; select versions and required fields per use case.
- **VEX guidance (OpenVEX, CycloneDX VEX, and CSAF where appropriate):** communicating affected/not-affected status for a specific product/vulnerability.
- **The Update Framework (TUF):** secure software updates, trust roles, signature thresholds, and metadata expiry/rollback controls.
- **OWASP Software Component Verification Standard (SCVS), Dependency-Check/Dependency-Track, and Software Supply Chain Security guidance:** reference control questionnaires and tooling, not automatically suited to every pipeline.
- **GitHub Actions/GitLab CI/Cloud build provider security documentation:** job permissions, trusted/untrusted events, runner isolation, OIDC federation, and provenance; consult exact provider/version.
- **Gradle User Manual / Maven Documentation:** dependency verification, locking, mirrors, repository filtering, wrapper/toolchain, and plugin management by version.
- **Kubernetes Admission / GitOps / Policy-as-code documentation:** image verification, authorization, immutable digests, enforcement, and runtime reconciliation.

**Usage limitations:** The YAML/XML snippets, control/test IDs, case studies, trust policies, and matrices in this lesson are **educational templates**, not production-verified configurations or SLSA/NIST/ISO certifications. In real implementations, verify the **framework version, provider semantics, risk model, policy source, signing trust, artifact digest, environment, test coverage, operating evidence, and approval authority**.

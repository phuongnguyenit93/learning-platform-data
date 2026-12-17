# Supply Chain Boundary — Trust Boundaries in the Software Supply Chain

## 1. Objectives and Context

An application does not run only code written by its own developers. It commonly depends on open-source libraries, commercial SDKs, container base images, compilers, package managers, CI/CD actions, plugins, code generators, build infrastructure, and distribution systems. Each component may be **developed, published, or operated by a different entity**. Whenever an application downloads, builds, or runs such a component, it brings data or code across a **supply chain boundary**—a trust boundary in the software supply chain.

This lesson belongs to the **Dependency trust** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The module's objective is to apply **least privilege, secure defaults, defense in depth, and fail-secure error handling**, while identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment.

After this lesson, learners can:

- Identify trust boundaries across **source code, dependency providers, registries, build machines, artifacts, deployment environments, and runtime**.
- Distinguish **publisher identity, artifact integrity, build provenance, process trustworthiness, and content safety**.
- Recognize attacks such as dependency confusion, typosquatting, maintainer account takeover, build pipeline poisoning, artifact substitution, and transitive dependency exploitation.
- Design policies for selecting, verifying, authorizing, and updating dependencies across each trust boundary.
- Establish tests, audit evidence, incident response, and fail-secure decisions when supply-chain verification fails.

**Opening Scenario:** An organization maintains an internal package `@acme/payment-utils`. Its CI machine inadvertently allows resolving dependencies from a public registry when a package is missing from the internal repository. An attacker creates a package with the same name—or exploits package manager source-precedence behavior—and publishes malware. When CI installs dependencies, the malicious code executes via an install script with the runner's permissions. **Code that never passed internal review has entered a trusted build environment.**

This illustrative incident shows that **the trust boundary is not just the single `import` line**; it also lies in how a package name maps to a source, how artifacts are produced and verified, and what privileges dependent code receives when executed.

## 2. What Is a Supply Chain Boundary?

The **software supply chain** encompasses the participants and stages required to move code from source to a running system: writing, reviewing, fetching dependencies, building, testing, packaging, signing/publishing, distributing, deploying, operating, updating, and decommissioning.

A **trust boundary** is the point where a component begins using data, commands, or artifacts from a domain for which it **cannot assume the same level of control and trustworthiness**. External domains may include the Internet, partner registries, developer workstations, shared CI runners, or even another team within the same organization.

For example, these transitions do not share the same trust level:

1. **Developers → source repository:** commits may be created by humans or bots; merge permissions and review mechanisms establish a boundary.
2. **Repository → CI runner:** workflows and scripts are executable code; external pull requests are untrusted inputs even when hosted on the same Git platform.
3. **Package registry → build process:** tarballs, binaries, and install hooks from suppliers enter an environment that may contain credentials.
4. **Build process → artifact registry:** two files sharing a name or tag need not share the same contents or originate from the intended workflow.
5. **Artifact registry → deploy/runtime:** artifacts are pulled into production; mere pullability does not prove authorization to deploy.
6. **Runtime → dependent services or plugins:** SDKs/plugins can make network calls, read files, handle secrets, and produce external side effects.

### 2.1. Boundary Analysis Questions

For every arrow in a system diagram, ask:

- **Who can alter the input?** Maintainer, registry admin, PR author, build operator, service account, or third party?
- **What crosses the boundary?** Source code, manifest, lockfile, binary, script, image, metadata, artifact signature, token, or config?
- **What will the receiver do with it?** Store data only, parse, install package, run script, link into binary, load plugin, or grant deploy permissions?
- **What evidence is relied upon?** Hash/digest, signature, identity, attestation, review, registry config, policy, and audit?
- **What if that evidence is wrong or missing?** Block, quarantine, reduce privileges, alert, or silently fall back to another version?

Crucially, consider the **privilege level after crossing the boundary**: a downloaded dependency used solely to parse data carries different impact than a CI action granted a token authorized to publish to production.

### 2.2. Relationship Between Source, Artifact, and Authority

| Concept | Answers the Question | Does Not By Itself Prove |
| --- | --- | --- |
| Package name/version | "Which component was requested?" | Actual byte contents, build origin, or safety |
| Registry URL | "Which service was it downloaded from?" | Publishing account is uncompromised or package is benign |
| Hash/digest | "Do the bytes match the chosen reference value?" | Who created the reference value or that code lacks flaws |
| Digital signature | "Who controls the signing key/identity and which bytes were signed?" | Build process is trustworthy or code is safe |
| Provenance/attestation | "How was the artifact created, from what source/workflow, per verifiable claims?" | Source code is benign or all dependencies are safe |
| SBOM | "Which components are in the artifact per the inventory?" | Inventory is complete, free of malware, or authorized for data access |
| Authorization policy | "Which sources/builds/versions are permitted by the organization in what scope?" | Artifact is automatically safe under every configuration/runtime |

A single control is insufficient. For example, a **checksum** detects changes relative to a pinned value, yet if both the package and initial checksum came from a compromised publisher, the checksum will still match. **Defense in depth** is required, combining pinning, origin verification, review, privilege limits, and anomaly detection.

## 3. Mapping Boundaries Across the Release Process

Consider a system deploying containers onto a cluster:

```mermaid
flowchart LR
    DEV["Developer / PR"] -->|Code, manifest| REPO["Source repository"]
    PUB["Public registry"] -->|Package, image| BUILD["CI build runner"]
    PRIV["Internal registry"] -->|Approved package| BUILD
    REPO -->|Commit + workflow| BUILD
    BUILD -->|Artifact + attestation| ART["Artifact registry"]
    ART -->|Digest + signature| GATE["Deployment policy gate"]
    GATE -->|Allowed artifact| PROD["Production runtime"]
    PROD -->|Bounded telemetry| OBS["Observability"]
    SEC["Identity / secrets service"] -.->|Scoped credentials| BUILD
    SEC -.->|Scoped credentials| GATE
```

Key boundaries:

| Boundary | Who Typically Controls the Source Side? | Mandatory Decision Before Trusting |
| --- | --- | --- |
| Contributor → protected branch | Contributor, bot, maintainer | Review, branch protection, tests, merger authentication |
| Registry → dependency resolver | Publisher/registry operator | Allowed source, exact name, version/digest, approval state |
| Dependency → runner | Package author, build script | Are scripts allowed, file/network/secret rights, sandbox/ephemeral runner |
| Runner → artifact | CI workflow, runner, toolchain | Which commit/workflow built it, are provenance and integrity trusted |
| Artifact registry → deploy | Publisher, registry, automation | Digest, signature, environment policy, and deploy authorization |
| Artifact → runtime | Packager, plugin, library | Runtime sandbox, network policy, resource rights, secrets, and updates |
| Telemetry/export → external | Collector, SaaS/vendor | Potential leak of secrets, proprietary source, or customer data |

Never treat **the same internal network or cloud account** as proof that two components share a trust level. Runners may execute code from unfamiliar PRs, registries may host packages from many teams, and clusters may run low-trust workloads.

## 4. Threat Modeling Dependencies

### 4.1. Common Attack Vectors

| Threat | Scenario | Impact | Defensive Controls |
| --- | --- | --- | --- |
| **Dependency confusion** | Internal package shares a name with a public one; resolver picks external source | Malware enters build | Scoped registry mapping, block unintended fallback, mirror/allowlist |
| **Typosquatting** | Developer types a package name resembling a real library | Attacker-published code installed | Review new dependencies, name/publisher policy, controlled registry |
| **Maintainer/account compromise** | Maintainer credentials stolen; new release embeds backdoor | Malware carries valid signature/origin | Split publish authority, MFA, provenance and change review, limit auto-updates |
| **Malicious install hook** | `preinstall`/`postinstall` runs commands at install time | Secret theft, network access, artifact tampering | Disable scripts where feasible, sandbox, deny egress, exclude prod secrets from build |
| **Build pipeline compromise** | Workflow from untrusted PR runs with write-capable token | Alters releases, steals tokens | Limit tokens/jobs, PR isolation, approvals, ephemeral runners |
| **Artifact substitution** | Image tag repointed to a different digest | Deploys unreviewed binary | Deploy by digest, verify signature/provenance and policy |
| **Transitive dependency attack** | Safe direct library pulls malicious tier-2/3 package | Malware quietly introduced | Lock dependency graph, inventory/SBOM, lockfile diff review |
| **Toolchain compromise** | Compiler, action, or base image replaced | Published artifact contains injected code | Pin toolchain, isolate build environment, attestation, least privilege |
| **Outdated vulnerable dependency** | Old version contains exploitable flaw | Runtime compromise, data leak | Inventory, exploitability assessment, tested updates |
| **Untrusted plugin/model extension** | Plugin loads external code or assets at runtime | Execution outside build controls | Plugin allowlists, verification, sandbox, runtime egress policy |

**The most critical boundary is not always the top-level package.** A seemingly low-risk library can depend on dozens of others, execute install-time code, or fetch binaries from URLs outside the package manager. Reviewing only top-level dependencies fails to capture the full trust surface.

### 4.2. Distinguishing Three Types of Failures

**Integrity failure:** actual bytes differ from approved bytes. For example, the `release` tag is overwritten.

**Origin/provenance failure:** bytes match, yet who or what path produced them cannot be identified or verified. For example, an artifact was manually uploaded to the registry outside trusted workflows.

**Policy/authorization failure:** an artifact carries valid checksums and signatures, yet is still barred from production. For example, an image built from an experimental branch, containing a banned component, or carrying an unapproved critical vulnerability.

Designs must verify **all three dimensions** rather than letting a "signature verified" message bypass approval.

## 5. Dependency Trust Policy: Whom to Trust and What to Allow

Before introducing new libraries, an organization should maintain a governed policy:

1. **Approved sources:** internal registries, controlled mirrors, accepted namespaces/scopes, and publisher groups per environment.
2. **Identity and versions:** exact names, supported versions, digests/hashes, or integrity-checked lockfiles.
3. **Acceptance workflow:** who proposes, reviews code/license/vulnerabilities, and tracks ownership and rationale.
4. **Execution surface:** whether install scripts, native binaries, code generation, dynamic plugin loading, network calls, or secret access exist.
5. **Environment privileges:** build-time libraries differ from runtime libraries; build runners should not hold production access merely to fetch packages.
6. **Updates and deprecation:** mechanisms for discovering new releases, evaluating changes, safe rollback, and handling yanked packages.

### 5.1. Treating Package Names as Scoped Identifiers

`logger-utils` on registry A **is not inherently the same entity** as `logger-utils` on registry B. When a resolver accesses multiple sources, define explicitly which source is authoritative for which namespace. Package managers, registry proxies, and environment settings have differing precedence rules; never rely on a generic assumption that "private repos are always checked first."

Desired separation example:

| Package Scope | Allowed Source | Policy When Not Found |
| --- | --- | --- |
| `@internal/*` | Authenticated internal registry/mirror | **Fail closed**: never fall back to public registries |
| Approved public libraries | Managed public mirror via proxy | Allow only vetted packages/versions; track upstream |
| Experimental packages | Dedicated sandbox/dev registry | Barred from release/production build paths |

The name `@internal/*` is illustrative. Exact configuration depends on the package manager and ecosystem; test resolver behavior using the actual CI configuration, especially with existing lockfiles, caches, and environments.

### 5.2. Understanding Pinning and Lockfiles Correctly

**Version pinning** limits unintended drift in direct dependencies. **Lockfiles** freeze the dependency graph versions to the degree supported by the package manager; **content hashes/digests** identify specific bytes. Reviewing lockfiles in code review and using non-mutating install modes in CI helps catch graph changes.

However, pinning **does not prove content safety**. Pinning a backdoored version consistently fetches that backdoor. Conversely, pinning an old vulnerable version forever is also unsafe. Combine pinning with inventory, risk intelligence, and an update process.

For containers, **tags** like `app:stable` or `base:latest` are mutable references. Digests like `sha256:...` (illustrative) bind to content. Deploy by approved digest and verify signatures and provenance before permitting execution.

### 5.3. Policy Example as Data

This is **illustrative pseudoconfiguration**, not the syntax of a specific policy engine:

```yaml
artifact_policy:
  production:
    source_repository: "git.example.test/payments/service"
    allowed_branch: "refs/heads/main"
    builder_identity: "ci-release-workflow"
    require_digest: true
    require_verified_signature: true
    require_verified_provenance: true
    allow_unsigned_artifacts: false
    allow_unreviewed_deps: false
    allowed_registries:
      - "registry.internal.example.test"
    require_approval_for_exception: true

dependency_policy:
  internal_scopes:
    - "@internal/*"
  internal_registry: "packages.internal.example.test"
  fallback_to_public_registry_for_internal_scopes: false
  require_lockfile_for_release: true
```

These addresses are illustrative. In real deployments, **registry policies cannot reside solely in config files editable by the same pipeline**. Protect policy edits via reviews, separate permissions, and enforcement by an actor independent of the party pushing artifacts into production.

## 6. Designing Secure Build Pipelines at Trust Boundaries

CI is one of the most sensitive boundaries because it **executes code** and often holds permissions to read source, fetch dependencies, write artifacts, sign releases, or trigger deploys.

### 6.1. Partitioning by Input Code Trust Level

- **PRs from untrusted forks/contributors:** build/test in isolated runners without release tokens or production secrets; restrict write and egress permissions.
- **Commits on protected branches:** execute releases only after review, tests, and branch protection checks; commit and workflow identities must be verifiable.
- **Artifact signing/push jobs:** use short-lived identities or credentials scoped to the exact repository/environment; avoid sharing tokens across all jobs.
- **Production deploy jobs:** re-verify identity, digest, provenance, and policy before pulling artifacts; enforce risk-based approval gates.

Illustrative privilege separation:

| Job | Minimum Privilege | Must Not Have |
| --- | --- | --- |
| PR lint/test | Read source and fetch packages from approved sources | Production cloud credentials, publish tokens, protected-branch write rights |
| Release build | Read reviewed source, write artifacts to staging | Deploy policy edit rights or customer data read access |
| Publish/sign | Publish to specific namespace and sign specific artifacts | Global registry admin rights |
| Deploy | Select and deploy approved artifacts to a single environment | Arbitrary artifact upload or self-approval of exceptions |

**Separation of duties** limits damage if a runner or dependency is compromised. Least privilege applies to **lifetime, resource scope, environment, and write access**, not merely role names.

### 6.2. Restricting Code Execution During Dependency Installation

Some ecosystems run scripts during package installation. If runtime/build does not require this capability, disable scripts per the package manager and test. For packages requiring native builds, run in isolated environments with restricted privileges and controlled network endpoints.

Never assume a tool **whose only job is fetching dependencies** cannot execute code. Plugin loaders, custom build steps, code generators, and wrapper scripts must all be threat-modeled.

### 6.3. Short-Lived Runners and Stateless Builds

Long-lived shared runners can retain caches, tokens, or artifacts from earlier jobs. Prefer clean/ephemeral runners for releases, scope caches, validate integrity before cache reuse, and prevent untrusted PRs from writing into release caches.

**Hermetic/reproducible builds** reduce uncontrolled inputs and detect discrepancies, yet assurance depends on implementation. Reproducibility (identical inputs producing identical outputs) does not itself prove original sources and toolchains are benign. Treat it as an additional layer of evidence.

## 7. From Source to Artifact: Checksums, Signatures, and Provenance

A release pipeline must answer **who produced an artifact, from which source, via which process, and which exact artifact is deployed**.

### 7.1. Decision Order at the Deployment Gate

```mermaid
flowchart TD
    X["Artifact deployment request"] --> D{"Does digest match selected artifact?"}
    D -->|No| DENY["Reject + log event"]
    D -->|Yes| S{"Are signature and signer identity valid?"}
    S -->|No| DENY
    S -->|Yes| P{"Is provenance verifiable?"}
    P -->|No| DENY
    P -->|Yes| A{"Are source, workflow, branch, and policy permitted?"}
    A -->|No| DENY
    A -->|Yes| R{"Are risk conditions and approvals met?"}
    R -->|No| DENY
    R -->|Yes| OK["Allow digest deployment"]
```

In this sequence:

1. **Digest** binds the exact bytes evaluated and deployed.
2. **Signature** must be verified using organization-approved trust roots and publisher identities, not merely checking "a signature exists."
3. **Provenance** binds to source commit, workflow, builder, and artifact subject; verify issuer, identity, and policy-mandated fields. Unverifiable self-attestations are insufficient.
4. **Authorization** dictates which branches, workflows, repos, environments, and conditions may produce production artifacts.
5. **Risk evaluation** checks dependencies, vulnerabilities, configuration, and valid exceptions; signature verification does not replace this step.

### 7.2. Evidence and Its Limits

Upon receiving an attestation that "build succeeded from commit X," still ask: who can modify the workflow, what were the build's dependency sources, could someone else write to the runner, were any uncontrolled binary downloads executed, and was the attestation genuinely issued by a trusted builder?

SLSA (Supply-chain Levels for Software Artifacts) offers a framework for **improving supply-chain assurance**, particularly regarding provenance and build environments. Use the applicable specification version to set targets, yet **never treat a level label as proof a package lacks vulnerabilities**.

An SBOM (Software Bill of Materials) catalogs components to trace impact during vulnerability or recall notices. Know **where the SBOM was generated, which digest it corresponds to, and whether it covers transitive and runtime-added packages**. An inaccurate, stale, or incomplete SBOM creates false confidence.

## 8. Runtime Is Another Boundary

Even when a binary is properly built and signed, dependent code runs in an environment containing real data and privileges. A dependency may harbor logic bugs, be exploited via inputs, or act beyond expected scope.

Apply **least privilege** at runtime:

- Run under dedicated identities; avoid root/admin privileges unless strictly required.
- Use scoped filesystems and writable directories; avoid mounting full source, host filesystems, or secrets.
- Constrain network egress: an SDK with no need to call the Internet should not have arbitrary outbound access.
- Partition tenants and services via workload identities, network policies, and data query permissions.
- Separate high-risk plugins/extensions from secret-holding processes where feasible; use sandboxes and strict IPC contracts.
- Maintain the ability to swap, disable, or isolate risky dependencies without widening system privileges.

**Example:** an image-processing library is considered a "legitimate" dependency, yet it accepts user-uploaded images. It remains a parser attack surface. Listing the library in an SBOM and signing the image does not replace bounding image dimensions, process privileges, CPU/memory quotas, and guarding against malicious files.

### 8.1. Distinguishing Build-Time and Runtime Dependencies

| Dependency Type | When It Can Execute | Data/Privileges at Risk | Priority Controls |
| --- | --- | --- | --- |
| Build plugin, code generator | Build time | Source, CI tokens, artifact outputs | Isolated runners, pinning, limited secrets, script review |
| Compiler/toolchain | Build time | All compiled code, resulting binaries | Toolchain pinning, provenance, build trust |
| Runtime library | Request/event handling | User data, databases, runtime secrets | Input validation, sandbox, RBAC, egress |
| Container base image | Pre-runtime and runtime | System libraries, entrypoints, OS privileges | Digests, scanning, hardening, patching |
| Remote SDK/service | On API calls | Data shared with vendor, API tokens | Egress contracts, minimal data, scoped credentials |

Do not lump all contexts under a single `trusted dependency` label; **trust depends on task and granted privileges**.

## 9. Dependency Governance Lifecycle from Onboarding to Removal

### 9.1. Onboarding a New Dependency

A practical checklist:

1. **State need and owner:** why is the package needed, which feature uses it, and is a lighter-weight solution available?
2. **Verify origin:** name, registry, publisher/namespace, repository, publish permissions, change history, and signs of impersonation.
3. **Determine graph:** direct and transitive dependencies, install scripts/native extensions, and cross-platform distributions.
4. **Assess risk:** relevant advisories, maintenance activity, license, and support lifecycle; consider maintainer trustworthiness and release processes.
5. **Apply controls:** pinning/lockfile/hashes, mirrors, source allowlists, CI/runtime permissions, egress, and build evidence.
6. **Review and test:** inspect code/lockfile diffs, run functional and security tests; verify no unexpected scripts or binaries appear.
7. **Post-release monitoring:** owner tracks CVEs/advisories, updates, maintainer changes, deprecation, and exception status.

A small dependency requiring install-time scripts and Internet access can pose substantially higher risk than a pure library executing no pre-build code.

### 9.2. Controlled Dependency Updates

Avoid policies that "update everything to `latest` and auto-deploy to production." Equally, avoid pinning old versions forever:

- Automation can **propose** version updates via PRs containing manifest, lockfile, SBOM, and risk diffs.
- Review change scope, install scripts, publisher, artifact digest, and transitive graph; prioritize needed patches by exposure and exploitability.
- Run regression and security tests; roll out via canary to monitor issues before expanding.
- When patches are unavailable, evaluate mitigations such as disabling features, filtering inputs/egress, or isolating workloads, with an owner and deadline.

Proposed updates must be evaluated as **new inputs at the boundary**, even when the package name stays the same. Attackers can compromise the publishing account of a previously trusted package.

### 9.3. Revoking or Retiring a Dependency

When a package is yanked from a registry, build evidence fails, a publisher account is compromised, or a backdoor is found:

- Block affected versions/digests in resolvers, builds, and deployment policies; alert owners.
- Locate all artifacts and workloads using that component via digest-linked inventory/SBOMs.
- Determine exposure scope and credentials potentially accessed by malicious code; revoke, rotate keys, or isolate per incident assessment.
- Replace, roll back to a **verified-safe artifact**, rebuild from approved sources, and monitor for signs of compromise.
- Preserve incident evidence and update allowlists, policies, and tests to prevent recurrence.

**Rollback is not safe by default.** Prior versions may hold other vulnerabilities, be EOL, or require schema migrations. Verify security invariants, data compatibility, and blast radius before rolling back.

## 10. Failing Securely When Sources or Verification Systems Fail

Define policies prior to incidents: what happens if the registry is unreachable, attestations are missing, signatures fail verification, stale caches error, scanners time out, or the policy system is temporarily down?

| Failure | Default Safe Behavior | Pre-Arranged Operational Option |
| --- | --- | --- |
| Internal registry unresponsive | Do not automatically fall back to public for internal scopes | Use a policy-approved cache/mirror with integrity evidence |
| Digest mismatch | Halt installation/deployment of that artifact | Locate an approved version; preserve change evidence |
| Invalid signature or provenance | Reject sensitive deployments | Investigate trust root/identity; republish via proper pipeline |
| Vulnerability scan timeout | Do not treat result as "safe" | Explicit risk-based policy; hold pending or use verified artifact |
| Dependency yanked post-deploy | Do not continue rolling out the new release | Isolate/block risky release; audit running artifacts |
| CI runner or signing identity suspected compromised | Halt publishing from that identity | Revoke credentials, inspect logs, issue new identity under controls |

**Availability** is vital yet is not grounds for disabling all checks. Maintain internal mirrors, verified artifact caches, bounded policy snapshots, backup release channels, and emergency procedures. Design and test them **before an incident**.

In emergencies, **break-glass** mechanisms (if permitted by the organization) must involve authorized approvers, narrow scope and short duration, independent auditing, artifact/environment limits, and post-event review. Never turn `SKIP_SIGNATURE_CHECK=true` into a routine deployment shortcut.

## 11. Simulating Artifact Admission Decisions at Deployment

The pseudocode below illustrates mandatory checks. It is **not the API of a specific product**:

```python
def evaluate_release(candidate, target_environment, verified_context):
    # Do not trust any fields self-declared by the client or uploader.
    if target_environment not in APPROVED_ENVIRONMENTS:
        return deny("unknown_environment")

    if not is_allowed_registry(candidate.registry, target_environment):
        return deny("registry_not_allowed")

    blob = fetch_by_digest(candidate.registry, candidate.digest)
    if blob is None or sha256(blob) != candidate.digest:
        return deny("digest_missing_or_mismatch")

    sig = verify_signature(
        artifact=blob,
        approved_trust_roots=TRUST_ROOTS[target_environment],
    )
    if not sig.valid or not signer_allowed(sig.identity, target_environment):
        return deny("signature_or_signer_denied")

    provenance = verify_provenance(
        artifact_digest=candidate.digest,
        approved_attestors=ATTESTORS[target_environment],
    )
    if not provenance.valid:
        return deny("unverified_provenance")

    if not approved_source_and_workflow(
        provenance.source_repo,
        provenance.commit,
        provenance.builder_identity,
        provenance.workflow_ref,
        target_environment,
    ):
        return deny("unapproved_build_origin")

    risk = security_policy.evaluate(
        artifact_digest=candidate.digest,
        dependency_inventory=load_verified_inventory(candidate.digest),
        target_environment=target_environment,
        verified_context=verified_context,
    )
    if not risk.allowed:
        return deny("security_policy_denied")

    return allow(
        artifact_digest=candidate.digest,
        environment=target_environment,
        policy_version=security_policy.current_version,
    )
```

All checks must be implemented using proper algorithms, formats, and verification libraries. Specifically, `sha256(blob) == candidate.digest` here simply expresses content matching; real applications must canonicalize digest formats, enforce allowed algorithms, and secure artifact retrieval. Taking `candidate.digest` from a request **does not prove that digest was approved**: policy must still bind the digest to an authorized source, workflow, and release request.

### 11.1. Do Not Trust Attestation Claims as Authoritative Data

A JSON file containing `"builder": "trusted-ci"` is not evidence by itself. Verify signature, issuer, subject identity, the artifact bound by the attestation, linkage to actual bytes, and builder policy. Without verification, an attacker can forge "passed security gate" metadata.

## 12. Practice Scenario: Internal Package Hit by Dependency Confusion

**Context:** A development team maintains library `@internal/ledger-client` for a payment service. An experimental team adds a public registry to CI config to reduce package fetch errors. Project lockfiles are not checked in PRs. Runners can read artifact-write tokens and access the Internet. Subsequently, a package with the same or similar name appears on the public registry containing an install script that downloads an executable.

**Assessment Tasks:**

1. List at least three trust boundaries that untrusted code can cross.
2. Identify three root causes enabling an attacker to move from a public package to CI privileges.
3. Propose immediate containment and safe pipeline recovery steps.
4. Design a test suite proving internal package names never resolve from public registries.
5. Explain why installing a new version and merely "running a dependency scanner" is insufficient.

**Reference Analysis:**

1. **Public registry → dependency resolver**, **package install hook → CI runner**, **runner → artifact registry**. If an artifact is published and deployed, **registry → production** is also crossed.
2. Uncontrolled resolver fallback; lack of pinning/lockfile review; runner permitting scripts to run with credential access and broad egress. Even without resolver flaws, lookalike names can cause developers to mistype packages.
3. Isolate runners, revoke potentially exposed tokens, halt releases containing suspect packages, and locate affected artifacts/workloads. Fix source mapping, pin/verify integrity, restrict secrets, use clean runners, and rebuild from approved commits. Do not reuse unverified CI caches.
4. Using real CI configuration: test `@internal/ledger-client` when the private registry has/lacks the package, during mirror timeouts, with empty and populated caches. It must fetch strictly from the internal source or **fail closed**, never falling back to public. Also test that install scripts cannot access production secrets.
5. Scanners detect only known risks dependent on advisory feeds and inventory data. A fresh malicious package may lack CVEs, and code may already execute during installation prior to scanning. Prevent and constrain execution upfront, verify origins, inspect artifacts, and investigate exposed privileges.

### 12.1. Proposed Post-Remediation CI Design

```mermaid
flowchart TD
  PR["PR changing dependencies"] --> CHECK["Review manifest + lockfile + owner"]
  CHECK --> RES["Resolver with fixed registry scopes"]
  RES -->|Unapproved source| STOP["Stop build, log reason"]
  RES -->|Approved| SANDBOX["Install on runner without prod secrets"]
  SANDBOX --> TEST["Test + inventory + policy checks"]
  TEST -->|Fail| STOP
  TEST -->|Pass| RELEASE["Release from protected branch"]
  RELEASE --> SIGN["Build artifact + provenance + signature"]
  SIGN --> DEPLOY["Gate verifying digest, signer, builder, and risk"]
  DEPLOY -->|Fail| STOP
  DEPLOY -->|Pass| PROD["Production"]
```

The goal is not eliminating all external dependencies; the goal is **permitting code across boundaries only after source is identified, content is bound to evidence, and privileges are constrained to the task**.

## 13. Testing and Evidence in Security Reviews

A supply-chain review should demand **boundary test evidence**, rather than merely screenshots of a "scan passed" dashboard.

| Test | Input or Condition | Expectation |
| --- | --- | --- |
| Dependency namespace | Package missing from internal scope | Resolver rejects; never queries public registry |
| Lookalike package name | PR swaps approved package for similar name | Policy/review catches source/name change |
| Lockfile drift | Manifest and lockfile disagree | CI fails rather than mutating lockfile during release |
| Integrity mismatch | Artifact bytes differ from selected digest | Install/deployment blocked and audited |
| Signer impersonation | Artifact signed by identity outside allowlist | Deployment gate rejects despite mathematically valid signature |
| Wrong-source provenance | Artifact built from fork or unapproved workflow | Rejected for production |
| Malicious fork PR | PR attempts to read secrets or publish artifact | Runner holds no secrets or publish rights |
| Install-time script | Test package has install hook probing network/secrets | Sandbox blocks prohibited resources or policy disables scripts |
| Transitive dependency | Top-level package pulls new out-of-policy dependency | Lockfile/SBOM diff and policy catch before deploy |
| Runtime egress | Plugin attempts outbound call to unlisted endpoint | Network policy denies; minimal log without data leak |
| Scanner/policy outage | Verification system fails or times out | Verification not skipped; approved fallback used or halted |
| Rollback | Attempt revert to pre-upgrade artifact | Digest still verified and security invariants preserved |

Beyond PASS/FAIL outcomes, retain **commit, policy version, artifact digest, builder/signer identity, review records, test runs, timestamps, and human/automated approvers**. Audit logs must enforce read access controls, integrity protection, and avoid embedding tokens or sensitive data.

### 13.1. Metrics to Surface Unexpected Drift

- Number of dependencies lacking owners, verified origin, or review.
- Count of builds fetching from non-allowlisted registries, package name collisions, and integrity check failures.
- Percentage of production artifacts with **verified** provenance/signatures, not merely "attached."
- Percentage of pipelines using runners without production secrets during PR builds.
- Time to detect and remediate vulnerable dependencies aligned with risk tier.
- Break-glass invocations, active durations, and overdue exceptions.
- Artifacts/tags or release workflows diverging from policy.

Metrics are meaningful only when tied to scope and purpose. "100% signed images" does not prove images lack backdoors; a release from a compromised builder can still be validly signed.

## 14. Pre-Deployment Review Checklist

For architectures involving dependencies or CI/CD, reviewers should ask:

1. **Inventory:** Are direct, transitive, build plugins, container base images, tooling, and runtime extensions inventoried?
2. **Trust boundaries:** Which components accept external code/data? Who controls sources, decides execution, and grants post-intake privileges?
3. **Source selection:** Are registries, namespaces, and fallback behaviors explicitly defined and tested with real configs?
4. **Integrity:** Are versions, lockfiles, content digests, and protections against artifact/tag tampering enforced?
5. **Provenance:** Are builder, source commit, workflow, and artifact subject verified using proper trust roots?
6. **Least privilege:** Do PR runners, builds, publish/sign, deploy, and runtime use distinct identities and privileges?
7. **Defense in depth:** If a legitimate package's maintainer is compromised, what layers still block or contain damage?
8. **Secure defaults:** Are missing-origin packages, signature/provenance errors, scanner timeouts, and registry outages handled safely?
9. **Updates/incidents:** Do owners exist for updating, investigating, isolating, and revoking components?
10. **Verification:** Do negative tests prove out-of-scope packages, wrong-source artifacts, unknown signers, and malicious scripts are blocked?

Inspectable deliverables include a **supply-chain flow map**, registry/dependency/build/deploy policies, per-job privilege matrices, artifact/digest inventories, incident runbooks, and integration tests exercising trust boundaries.

## 15. Core Takeaways

A **supply chain boundary** arises whenever a system introduces code, metadata, or artifacts from a less-controlled entity or environment into builds, releases, or production runtime. A familiar package name, a long-used image tag, or a valid signature **does not automatically prove safety**.

Apply secure design principles as follows:

- **Least privilege:** dependencies, CI runners, signers, publishers, and workloads receive only task-required privileges.
- **Secure defaults:** reject unknown-origin packages, digest mismatches, missing provenance, or unapproved identities.
- **Defense in depth:** combine source allowlists, pinning, code review, provenance, policy gates, isolation, scanning, auditing, and runtime restrictions.
- **Attack-surface reduction:** constrain install scripts, download sources, egress permissions, secrets, release branches, and dynamic plugins.
- **Fail securely:** registry outages or broken verifiers never justify accepting out-of-policy code; emergency paths require preconditions, expiration, and auditing.

Whenever reviewing a new dependency or CI change, always ask: **"Who can modify these bytes, who verifies origin, what privileges are granted upon acceptance, and what happens when checks fail?"** That turns supply-chain boundaries from vague assumptions into verifiable architectural decisions.

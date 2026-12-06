# Checking Code, Dependencies, and Artifacts in the Default Workflow

## 1. Why Must Security Checks Be on the Default Path?

A developer uses an **Internal Developer Platform (IDP)** to create the `orders-api` service from a standard template, pushes code to Git, runs CI, and deploys to staging. The pipeline is green and the application is running, yet weeks later the security team discovers the base image contains outdated packages, a transitive dependency has a critical vulnerability, and a workflow holds broader repository write permissions than needed.

If these checks live only in a "recommended practices" document, outcomes depend on individual developer memory. When hundreds of services share a template, a small flaw can multiply rapidly. Conversely, if pipelines run too many scanners without a triage policy, every PR can be blocked by duplicate alerts and development teams will find ways around the process.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is operated as **an internal product**: developers self-create services, provision resources, and deploy via *golden paths*, with a service catalog, templates, self-service APIs, guardrails, and experience metrics. Therefore, **code, dependency, and artifact checks** must be a **default, predictable, and actionable** part of those journeys.

**Central principle:** check **the right target, at the right stage, with the right evidence, and proportional to risk**; every significant finding is bound to a specific version/commit/digest, with an accountable owner and a remediation path. A "Security PASS" label is not a guarantee of bug-free software; it confirms that **policy conditions were evaluated** using tools and evidence with clear boundaries.

### Learning Outcomes

After this lesson, you will be able to:

1. Map the default verification chain from source → dependency → build → artifact → deployment.
2. Distinguish the goals and limitations of SAST, secret scanning, SCA, IaC/config checks, image scanning, SBOMs, and provenance verification.
3. Design **security gates** by risk, environment, and stage without making CI unusable.
4. Define triage, exception, remediation, and ownership workflows for new findings.
5. Build a golden-path pipeline with verifiable evidence, immutable artifacts, and safe release promotion.
6. Integrate consistent results across PRs, portal, CLI, APIs, GitOps, and the service catalog.
7. Test failure modes, measure signal quality, and improve workflow reliability.

## 2. What Does "By Default" Mean in an Internal Developer Platform?

In an IDP, **by default** does not mean merely offering an optional "Scan" button. It should mean that when a developer creates a service using a supported template, the required checks already exist in the workflow **without the developer manually assembling each tool**.

Key characteristics of a default security workflow:

- **Automatically wired into golden paths:** templates generate compatible CI/config; the IDP knows the service owner and environment classification.
- **Verified in trusted backend/CI:** not only in the portal or on developer machines.
- **Machine-readable results:** codes, statuses, subjects, versions, evidence, remediation.
- **Risk-based thresholds and policies:** justified differences between temporary experiments and production.
- **Not trivially bypassable:** editing a workflow file or calling a CLI directly must not bypass protections at publish/deploy time.
- **Actionable remediation:** PR annotations, dependency upgrades, runbooks, or exception review paths.
- **Reconcilable:** knowing which artifact was actually scanned, signed, promoted, and deployed.
- **Clear ownership:** platform owns pipelines, service owners own application code and updates, security defines risk policies.

### Default Does Not Mean Identical for Every Service

| Workload Type | Common Checks | Contextual Additional Checks |
| --- | --- | --- |
| REST service from template | Source/SCA/secrets/IaC/image and artifact checks | Appropriate API security/runtime checks |
| Batch processing job | Source/SCA/secrets/image and permissions | Data access, scheduled job permissions |
| Web frontend | Source/SCA/secrets and build outputs | Client-side dependencies, CSP/config |
| IaC repository | Secrets, policy/config, modules, and provenance | Blast radius/plan review |
| IDP backend plugin | Source/SCA/artifact integrity, permissions | Plugin sandbox/compatibility |
| Service template | Source/dependencies, hook/output scanning | Inspection of generated repos/CI |
| Integration connector | Source/SCA, secret handling, and image | OAuth scopes, webhooks, and egress |

Do not run a pointless scanner on a repository lacking that artifact type and count "0 findings" as success. Select checks from **inventory and capability metadata**, with minimum mandatory rules.

## 3. Before Scanning: Distinguishing Threats and Assets to Protect

Scanning tools address different risk classes. Without a threat model, platform teams easily spend resources on easy-to-count metrics while missing critical takeover paths.

### Assets That May Be Impacted

- Source code, package manifests, lockfiles, and generated repositories.
- Build pipelines, runner identities, artifact registries, and signing keys.
- Direct/transitive dependencies, base images, build actions, and IaC modules.
- Secrets/tokens, workload identities, and Git/cloud/Kubernetes permissions.
- Actual deployed artifacts along with provenance, SBOMs, and attestations.
- Service catalog metadata and template version history.
- Production data, downstream services, and integration access permissions.

### Typical Attack or Failure Paths

| Risk | Surface | Primary Checks/Mitigations |
| --- | --- | --- |
| Code with security flaws | Source/logic | SAST, reviews, tests, threat modeling |
| Committed tokens | Source/logs | Secret scanning, revoke/rotate, push protection |
| Dependency with CVE | Package/lockfile/image | SCA, remediation, contextual assessment |
| Package mimicking internal name | Resolver/registry | Namespace policy, trusted registry, lockfiles |
| Insecure Terraform/Kubernetes config | IaC/manifests | IaC/config policy checks and plans |
| Outdated base image | Container image | Base image policy, vulnerability scan |
| Artifact replaced after scan | Registry/tag | Digest pinning, signing, integrity verification |
| Compromised build runner | CI/build | Least privilege, isolation, provenance |
| Template hook running risky commands | Scaffolder | Hook policy, sandbox, scan generated outputs |
| Plugin requesting broad privileges | Plugin manifest/runtime | Permission diff, review, scoped tokens |
| Forged webhook | Integration boundary | Signature verification, replay/idempotency |
| Scanners disabled | Workflow/branch protection | Required checks, central enforcement, audit |

**Scanning does not replace architectural reviews or operational controls.** SAST may miss an improper authorization API in a live workflow; an SBOM may be complete without proving dependencies are non-malicious; an artifact signature may be valid for a build containing buggy code.

## 4. The Three-Object Model: Source, Dependencies, and Artifacts

A pipeline must know **which object is being checked** and which objects the results apply to.

| Object | Identifier to Persist | Check Examples |
| --- | --- | --- |
| **Source** | Repo + commit, branch/PR context | SAST, secret scanning, IaC, lint/config |
| **Dependency graph** | Manifest + lockfile/revision, resolved packages | SCA, license, package source provenance |
| **Build artifact** | Registry path + immutable digest, build attestation | Image/package scan, SBOM, signature, provenance |
| **Deployment input** | Artifact digest + manifest/plan revision | Admission policy, environment eligibility |
| **Running workload** | Deployed digest + resource identity/time | Drift checks, runtime config, and vulnerability re-evaluation |

A `PASS` result on source commit A **does not automatically transfer** to artifact digest B without a trusted build linkage. Scanning an image before pushing under the `latest` tag does not prove the image pulled later has the same bytes.

### Evidence Flow Diagram

~~~mermaid
flowchart TD
    PR["PR / Source revision"] --> SRC["Source + secret + IaC checks"]
    PR --> DEP["Dependency resolution + SCA"]
    SRC --> Gate1{"PR policy gate"}
    DEP --> Gate1
    Gate1 -- "Pass" --> Build["Isolated build"]
    Build --> Artifact["Immutable artifact digest"]
    Build --> Evidence["SBOM + provenance + signed attestation"]
    Artifact --> ImageScan["Artifact / image scan"]
    ImageScan --> ReleaseGate{"Release policy gate"}
    Evidence --> ReleaseGate
    ReleaseGate -- "Pass" --> Registry["Trusted registry / promotion"]
    Registry --> Admission{"Deploy admission / reverify"}
    Admission -- "Pass" --> Runtime["Running service"]
    Runtime --> Inventory["Runtime inventory + continuous re-evaluation"]
    Gate1 -- "Block" --> Feedback["PR remediation"]
    ReleaseGate -- "Block" --> Feedback
    Admission -- "Block" --> Feedback
~~~

Gates can be split by environment and risk. The crucial point is a **verifiable link between scan results and the artifact**, not simply running many pipeline steps.

## 5. Stage-Based Checking Model: Early for Speed, Close to Execution for Certainty

The *shift left* concept is helpful for early feedback, but should not be interpreted as **scanning at PR time alone is enough**. Information such as the artifact digest or production policies may only be known after building.

| Stage | Priority Checks | What Does It Block? |
| --- | --- | --- |
| **Local/editor (optional)** | Secrets/lint/types and some fast SAST | Early warnings, shorter feedback loops |
| **Pull request** | Source scans, lockfile SCA, IaC/policy, secret scanning | Prevents merging changes violating PR conditions |
| **Build** | Reproducibility/restricted dependencies, build identity | Prevents untrusted builds or out-of-policy sources |
| **Artifact publish** | Image/package scans, SBOM, digest, provenance/signature | Prevents publishing artifacts lacking evidence |
| **Environment promotion** | Policy + signatures + severity + entitlement | Prevents unapproved artifacts from reaching staging/production |
| **Runtime/lifecycle** | Deployed inventory, drift, and advisory re-evaluation | Detects new risks post-deployment |

**Local hooks are not a security boundary.** Developers can bypass pre-commit or lack tools installed; releases must be verified in trusted infrastructure.

## 6. Separating Three Gate Types to Avoid Slow, Confusing PRs

A default workflow can define **gates with distinct responsibilities**:

1. **Pull-request gate:** inspects source and configs at the commit being merged.
2. **Artifact/release gate:** evaluates built contents and release evidence.
3. **Deployment/admission gate:** verifies that the artifact entering a specific environment still satisfies policy at application time.

### Suggested Separation

| Gate | Decision | Example Conditions |
| --- | --- | --- |
| PR | Can this commit be merged? | No confirmed secrets; no new critical issues without exception |
| Release | Can this digest be published/promoted? | Scans + SBOM + valid provenance; policy passes |
| Deployment | Can this digest run in the target environment? | Valid publisher/attestation, not revoked; environment guardrails pass |

Organizations may design variations, but avoid **marking "Secure" after PR and skipping artifact verification at deploy time**. Explicitly state which checks belong to commits, which belong to digests, and which belong to environments.

## 7. Connecting Checks to the Service Catalog, Golden Paths, and Ownership

The IDP already holds the service catalog and templates; this is where manual per-repo scanner configuration can be eliminated.

### Useful Input Metadata

~~~yaml
# Illustrates service/capability metadata, not a mandatory schema
service:
  id: team-commerce/orders-api
  owner: team-commerce
  lifecycle: production
  repository: https://git.example.internal/team-commerce/orders-api
  capability: rest-service
  template:
    id: service-node-standard
    version: "2.1.3"
  runtime:
    kind: container
  artifact:
    repository: registry.example.internal/team-commerce/orders-api
  security:
    dataClass: internal
    exposure: internal
    requiredPolicyProfile: service-production
~~~

URLs, profiles, and identifiers in the example are **hypothetical**. The backend must trust governed canonical metadata, not a `security.requiredPolicyProfile` field lowered by a PR author to skip gates.

### What Service Templates Can Provide by Default

- A workflow invoking versioned **reusable security checks**.
- Package manager lockfiles and approved registry configurations.
- Image builds based on reviewed base images.
- CI permission/secret rules.
- Digest-bound SBOM/attestation/signature generation.
- Owner, artifact, and operation ID metadata.
- PR annotations and links to remediation.
- Upgrade paths when scanners/policies change.

Templates establish defaults; **build/release gates and backend policies** ensure modified or forked templates do not open bypass paths.

## 8. SAST: Finding Code Flaws Without Treating Every Warning as Exploitable

**Static Application Security Testing (SAST)** analyzes source/binary/intermediate representations for potentially risky patterns: injection, unsafe input handling, cryptographic misuse, path traversal, or suspicious data flows.

### Strengths

- Can surface issues directly in pull requests.
- Typically pinpoints files, lines, and data flow paths.
- Integrates with inline annotations on changed lines.
- Establishes a baseline for language-specific reviews/rules.

### Limitations

- Lacks full runtime context and policy awareness.
- Can yield both **false positives** and **false negatives**.
- Many rules do not prove a vulnerability is exploitable.
- Generated code/test fixtures can add noise if undistinguished.
- Authorization/business logic often needs threat modeling and additional tests.

### Helpful Developer Feedback

~~~text
Check: source-security / ACTION REQUIRED
Code: UNVALIDATED_PATH_INPUT
File: src/storage/export.ts
Lines: 88-94
Change: New finding on this PR
Risk: Path derived from request input may escape the intended export root.

Remediation:
- Constrain and validate path under an allowed base directory.
- Add a regression test for rejected traversal paths.
- Review the linked rule and example fix.
~~~

This is an **illustrative message**, not an actual flaw diagnosis. Potential false positives need a triage workflow with reviewers and evidence, not merely an "Ignore forever" button.

## 9. Secret Scanning: Detection Is Only the First Step of Incident Response

Secret scanners detect credential patterns, API keys, private keys, or committed tokens. However, seeing a "token-like" string does not prove it is active; and deleting the string in a new commit **does not invalidate an exposed token**.

### Distinguishing Detection and Remediation

| Stage | Action |
| --- | --- |
| Detected in PR | Block or warn based on secret type and confidence |
| Confirmed potentially real credential | Safely identify owner and issuing system |
| Revoke/rotate | Invalidate old credential, issue new one via secret manager |
| Exposure assessment | Check where the credential traveled: repos, logs, artifacts, forks, CI |
| Clean source | Keep secrets out of code; use secret references/workload identity |
| Audit/incident | Track impact and completion without re-printing the secret |

**Never log raw secret values in scanner outputs or PR comments.** Messages should state type, path, location, and masked references, never the intact credential.

### Scenario Analysis

A developer removes a token from a file and force-pushes. Git history, old clones, or build logs may still retain the exposed value. A "HEAD scan clean" result has not resolved the risk; rotation/revocation and auditing of consumers are required.

## 10. SCA: Checking Direct, Transitive, and Container Dependencies

**Software Composition Analysis (SCA)** identifies third-party components, versions, dependency graphs, advisories, and certain license attributes. SCA goes beyond scanning `package.json`, `pom.xml`, or `go.mod`; it must evaluate **actually resolved versions**.

### Dependency Layers

1. Direct packages declared by the service.
2. Transitive dependencies pulled by other packages.
3. Build tools and plugins.
4. CI workflow actions or scripts with dependencies.
5. Base images and OS packages.
6. IaC modules/providers and template-generated code.
7. Plugin runtimes and integration SDKs.

### Lockfiles and Resolution

| Case | Risk |
| --- | --- |
| Using only version ranges without proper lockfiles | New builds may resolve different versions |
| Lockfile committed but skipped by CI | Scanning lockfile A while building dependency B |
| Package name collides between public/internal | Dependency confusion or unintended source |
| Cache lacks integrity checks | Build uses content differing from lockfile |
| Base image uses mutable tags only | OS packages change after source scan |
| Workflow action references uncontrolled branch/tag | Executed CI code changes outside PR |

**Right path:** use consistent resolvers/lockfiles and registry policies across scan–build, then verify the actual built artifact. A lockfile has high value, yet cannot by itself prevent registry or package maintainer compromise.

## 11. Dependency Confusion, Typosquatting, and Namespace Ownership

Vulnerability scanning only detects known risks from scan databases. It does not automatically prevent look-alike packages or public packages claiming internal names.

### Configuration Controls

- Separate and govern internal package namespaces.
- Pin appropriate registry/package scopes in the resolver.
- Disallow silent fallbacks from internal registries to public ones when policy forbids it.
- Use package integrity/hashes where package managers support them.
- Review adding new dependencies, especially poorly maintained packages or those with install scripts.
- Record download/resolution origins in SBOMs or build evidence where feasible.
- Restrict install-time scripts, or isolate builds when they must run.
- Maintain a process for updating registry policies and testing them on real runners.

### Why Is a "Valid Package Name" Not Enough?

A manifest requesting `@internal/data-client` can point to another package if registry/source mappings change. Enforce **binding of name–source–version–integrity** per capability and package ecosystem. Each ecosystem has different lockfile semantics; do not apply one generic configuration if it does not actually enforce.

## 12. Assessing Vulnerabilities by Context and Exploitability

A high-CVSS CVE does not threaten every artifact equally. Conversely, a medium-scored vulnerability can be critical if it lies on a public input-handling path in production.

### Useful Signals

| Signal | Question |
| --- | --- |
| **Severity from advisory** | What is the potential impact of the flaw? |
| **Reachability/usage** | Is the vulnerable component/code path actually invoked? |
| **Exposure** | Public-facing or running solely in a build sandbox? |
| **Exploit evidence** | Is there active exploitation/prioritization from trusted sources? |
| **Fix availability** | Is there a patch, replacement, or mitigation? |
| **Data sensitivity** | Can it affect credentials, sensitive data, or production? |
| **Runtime privilege** | What privileges does the code run with? |
| **Compensating controls** | Do network, WAF, sandbox, or feature flags reduce real risk? |
| **Dependency context** | Does the package belong to runtime, dev dependencies, or build tools? |
| **Confidence** | Did the scanner accurately identify package/version/artifact? |

You may reference CVSS, CISA KEV, EPSS, and vendor advisories when permitted by the organization, while understanding **update timeliness and data sources**. Do not assume a package labeled "devDependency" is harmless: compromised build tooling still runs on privileged runners.

### Policy Rules Should Distinguish

- **New finding:** introduced by changes in the PR.
- **Existing finding/baseline:** already present on the main commit; has owner and remediation plan.
- **Unfixed finding:** no suitable patch exists yet; needs mitigation/exception.
- **Unverified finding:** CPE/package match or version mapping lacks confidence.
- **Accepted risk:** documented decision, scope, and expiration.
- **Revoked exception:** new discoveries invalidate the prior decision.

Do not let a scanner reporting "no findings" mean resolved; it could result from incomplete data or disabled scans.

## 13. Policy Must Never Reward Skipping Checks

A particular hazard: build A runs 10 steps and finds bugs; build B edits config so the scanner skips, reports "0 vulnerabilities," and PASSES.

### Required Safeguards

1. **Required checks** tied to repository/environment types from a policy source independent of the PR.
2. Scanners have explicit check/job IDs and clear **RUN/FAIL/SKIP/UNKNOWN** statuses.
3. **SKIP** is only valid when an applicability condition is verified, e.g., the repo contains no container artifacts.
4. Confirm the exact artifact/commit/digest to which the check applies.
5. Release gates evaluate **verification evidence**, not just an aggregate status string.
6. During scanner outages, report **UNAVAILABLE** with dedicated handling policy; never auto-PASS.
7. Audit all changes to exceptions, policy profiles, and gate disabling.

**Never let PR code self-declare `"securityScanRequired: false"` and be trusted by the backend.** Sensitive policy signals must come from the service catalog, environment ownership, and controlled configs.

## 14. Licenses and Compliance: "Zero CVEs" Does Not Automatically Mean Usable

A package may have zero published vulnerabilities yet carry a license or distribution terms incompatible with organizational policy. License checks are another facet of supply chain governance.

### Questions to Answer

- Is the package used at build time or runtime?
- Is code/library bundled into distributed artifacts?
- Are there attribution, disclosure, or source-distribution obligations?
- Is license metadata missing, conflicting, or changed across versions?
- Where is the review workflow for unclear licenses?
- Who holds authority to accept legal risk, and within what scope?

Do not declare a license class universally allowed or banned by name alone. Apply **organizational policy and legal consultation where appropriate**. Scanners provide informational leads; decisions must still evaluate usage context.

## 15. Checking IaC and Configurations Before Provisioning Resources

In an IDP, many dangerous changes lie not in application code but in Terraform, Kubernetes manifests, Helm values, CI configs, policy bindings, or storage settings.

### Situations to Catch

| Surface | Illustrative Misconfiguration | Appropriate Feedback |
| --- | --- | --- |
| Network | Unintended ingress opened | Diff, scope, and remediation path |
| IAM | Overly broad `*` actions/resources granted | Cite resources/actions and least-privilege alternative |
| Storage | Data-bearing resource lacks required encryption | Block or suggest compliant profile |
| Database | Backup retention misses production policy | Field annotation, rule, and valid option |
| Container | Privileged, root, writable host path | Workload policy validation |
| CI | Token holds write permissions for unneeded job | Pinpoint workflow/step and permissions to narrow |
| Kubernetes | Missing standard resource limits or security context | Flag manifest path |
| GitOps | Unusual namespace/owner change on resource | Ownership and environment review |
| Secrets | Plaintext credentials in config | Block, guide to secret references |

### Static Checks and Plans Are Two Different Layers

**Static IaC checks** detect unsuitable patterns in files; **apply-time plans/policies** evaluate actual resources, permissions, quotas, and diffs. Combine both, because a valid source manifest can create large blast-radius changes when applied to another environment.

**Do not auto-accept stale plans** when source, drift, or policies have changed. Before applying, verify version, environment, and approval per policy.

## 16. Container Images: Inspecting What Will Actually Run

Image scanning must bind to the **built digest**, not just the source manifest or base image tag. An image can contain:

- OS packages and system libraries.
- Application runtime dependencies.
- Build tools unintentionally left in the final image.
- Binaries copied from other stages.
- Secret or credential files mistakenly copied by a Dockerfile.
- Default permissions/entrypoints and insecure configurations.

### Applicable Checks

1. Base image from an approved source, digest verified.
2. Vulnerability scan on the **final runtime image digest**.
3. Package/license policy checks and SBOM generation.
4. Dockerfile build context, container permissions, and user checks when required by policy.
5. Do not embed secrets into build args/layers; use controlled secret mounts.
6. Do not copy entire repos/build contexts containing credentials into final images.
7. Image signing/provenance post-build in a trusted workflow.
8. Push artifacts by digest and promote without arbitrary rebuilds.

**An image scanned clean today can receive a new advisory tomorrow.** Maintain inventory and lifecycle re-evaluation; do not treat initial scan results as perpetual certification.

## 17. Build Scripts, Workflow Actions, and Runners Are Dependencies Too

A pipeline running SAST/SCA that invokes an action or script from an unknown origin with a repo-write token makes **the pipeline itself a supply chain surface**.

### Elements to Govern

- Reusable workflows and action versions/pinning.
- Runner identity, container image, installed tools, and plugin versions.
- Job permissions: read repository, write artifact, deploy, publish; isolate jobs whenever possible.
- Untrusted PR context: never expose production secrets to jobs executing untrusted contributor code.
- Network-fetched scripts: verify source/digest, or eliminate in favor of managed options.
- Dependency caches with integrity/isolation; avoid untrusted caches in signing steps.
- Documentation of reusable pipeline inputs/outputs and change reviews.
- Build provenance and build step logs sufficient for investigation, with secrets redacted.

**Avoid mixing untrusted-input jobs with production signing/deploy privileges.** If build artifacts can be created from unreviewed code, promotion/release steps must verify compliance with approved rules.

## 18. Dynamic Checks Are Valuable, When Properly Scoped

SAST and SCA do not capture all runtime issues. Depending on capability, pipelines can add:

- **DAST** against authorized test applications.
- **API contract/security tests** for authentication/authorization paths.
- **Integration tests** for secret/binding/network constraints.
- **Container runtime/config tests** with sandboxed workloads.
- **Fuzz/property-based tests** for parsers or untrusted inputs.
- **Threat modeling/manual reviews** for high-risk features.

### Caution with Dynamic Testing

- Run in **authorized environments**; never scan production or external systems unapproved.
- Do not use real customer data/credentials in tests without protective policies.
- Limit load and side effects, with isolation and cleanup.
- DAST does not prove complete security; it struggles to reach all states, authorizations, and business flows.
- A passing staging test does not replace artifact integrity and production admission policies.

Golden paths should supply appropriate test harnesses/preview environments. **Do not force every developer to stand up security testing infrastructure** just to deploy a standard service.

## 19. SBOM: Inventorying What Is Inside an Artifact

A **Software Bill of Materials (SBOM)** lists software components identified in a subject. Common formats include SPDX and CycloneDX, yet **format alone does not guarantee quality**.

### Required Practices

| Aspect | Requirement |
| --- | --- |
| Subject | SBOM binds to an artifact digest, not merely a build label |
| Coverage | Includes applicable dependency types: OS, runtime, transitive |
| Identifier quality | Package name/version/ecosystem and metadata needed to match advisories |
| Generation | Traceable tool/version/method |
| Integrity | SBOM published and protected alongside artifact/evidence |
| Retention | Retained long enough to locate consumers when new CVEs emerge |
| Access control | Does not expose sensitive structure/content out of scope |

A **source tree SBOM** may differ from a **final image SBOM**. In multi-stage builds, some build-stage dependencies never enter the runtime image yet remain a build attack vector. Evaluate both layers for their respective purposes.

### An SBOM Is Not a Vulnerability Report

An SBOM answers "what components are present"; SCA/advisory matching asks "which components have known risks." SBOMs allow re-evaluation when new advisories emerge without rebuilding the artifact.

## 20. Provenance and Attestations: Linking Commit, Build, and Digest

**Provenance** describes an artifact's origin and build process: repository, revision, workflow/builder identity, output digest, and input/build parameters. Frameworks like SLSA/in-toto help structure attestations, though real-world verification depends on ecosystem tooling.

### An Evidence Chain Must Bind Tightly

~~~text
source repository + immutable commit
               |
               v
approved build workflow / builder identity
               |
               v
artifact digest (subject)
               |
               +-- SBOM subject digest
               +-- scan result subject digest
               +-- signed provenance/attestation
               |
               v
release policy decision for this digest
               |
               v
deployed digest recorded in runtime inventory
~~~

If an attestation refers to digest A while deployment pulls digest B, A's PASS cannot pass B through the gate.

### Illustrative Provenance Data

~~~json
{
  "subject": {
    "name": "registry.example.internal/team-commerce/orders-api",
    "digest": {"sha256": "illustrative-only"}
  },
  "predicateType": "https://example.internal/predicate/build/v1",
  "predicate": {
    "sourceRepository": "https://git.example.internal/team-commerce/orders-api",
    "sourceRevision": "commit-abc123",
    "buildWorkflow": ".ci/release",
    "builderIdentity": "platform-trusted-builder"
  }
}
~~~

This is a **simplified explanatory structure**, not a full statement/attestation, and the digest is invalid for deployment. Production verifiers must validate signatures, trust roots, builder identity, and **exact subject digest**, rather than reading JSON and trusting self-declared fields.

### Do Not Equate Provenance with Absolute Safety

An attested build can still produce artifacts with flawed business logic, compromised dependencies, or missing tests. Provenance helps **identify and assess origin**; security decisions require multiple signals.

## 21. Signing Artifacts: Do Not Sign One Version and Deploy Another

Signing artifacts or attestations with digital signatures helps prove integrity/identity under trust policy. The key is **exact content**.

### Logical Safe Workflow

1. Build from an authorized source revision in a controlled runner.
2. Compute/obtain the **artifact digest** post-build.
3. Scan the final artifact and emit digest-bound SBOM/evidence.
4. Sign the digest or attestation using an authorized publisher/builder identity.
5. Publish the artifact to a registry with access controls and immutability rules.
6. Promote using the **exact same digest**; avoid arbitrary per-environment rebuilds.
7. Admission at target environments verifies digest, signer, provenance, scan policy, and revocations.
8. Record deployed digests in inventory for incident response/re-evaluation.

If production requires rebuilding from source on promotion, make the contract explicit that this creates a **new artifact** requiring its own evidence. Results from an older digest cannot be inherited merely because the source commit matches.

### The TOCTOU Trap

**Time-of-check/time-of-use** occurs when a scanner evaluates tag `stable`, yet deployment later pulls a different digest. Mitigate via **digest pinning, verification at point of consumption, and policies enforcing evidence bound to the exact digest**.

## 22. Sample Pipeline: Default Checks with Proper Permission Separation

A golden path can use reusable pipelines so standard services are consistently scanned. Separate **PR validation** from **artifact signing/promotion**, since the two stages have different input trust levels.

### Illustrative Pipeline (Not Directly Runnable CI Syntax)

~~~yaml
# Pseudocode YAML illustrating design; step/uses names are not real actions.
pipeline: standard-service-security-v1
on:
  pullRequest:
    - validate-source
  approvedMainCommit:
    - build-release
  releasePromotion:
    - verify-and-promote

jobs:
  validate-source:
    identity: read-only
    permissions:
      repository: read
      secrets: none
    steps:
      - checkout-immutable-revision
      - validate-capability-and-lockfile
      - detect-secrets
      - static-source-analysis
      - software-composition-analysis
      - infrastructure-policy-check
      - publish-pr-findings

  build-release:
    identity: trusted-build-workload
    dependsOn:
      - required-pr-policy-gate
    steps:
      - checkout-reviewed-revision
      - resolve-approved-dependencies
      - build-in-isolated-runner
      - verify-final-artifact-digest
      - scan-final-artifact
      - generate-sbom
      - generate-provenance
      - sign-attestation
      - evaluate-release-policy
      - publish-approved-digest

  verify-and-promote:
    identity: environment-promotion-workload
    steps:
      - fetch-artifact-by-digest
      - verify-artifact-signature
      - verify-provenance-and-scan-evidence
      - verify-environment-policy
      - create-deployment-operation
~~~

**All step names are hypothetical**, showing architecture only. A real CI must use official, evaluated actions/plugins; do not copy into a repo expecting it to execute.

### Why Separate Jobs?

- Untrusted PR code can be modified by contributors; it must not hold signing/publishing tokens.
- Build jobs need artifact publishing permissions, not necessarily production deployment permissions.
- Promotion jobs need environment permissions, and **must not** re-run uncontrolled scripts.
- Security gates should guard impactful permissions, not merely decorate PR statuses.

## 23. Structured Check Results: Policy Engines Must Know What They Evaluate

Tools have their own formats. An IDP should normalize result metadata for consistent decisions and feedback, without necessarily converting every tool output into a single exhaustive schema.

An **illustrative** finding record:

~~~json
{
  "findingId": "finding-501",
  "category": "DEPENDENCY_VULNERABILITY",
  "ruleId": "CVE-EXAMPLE-001",
  "subject": {
    "kind": "artifact",
    "digest": "sha256:illustrative"
  },
  "dependency": {
    "name": "example-library",
    "version": "1.2.0",
    "ecosystem": "npm"
  },
  "severity": "HIGH",
  "confidence": "CONFIRMED_PACKAGE_MATCH",
  "introducedByChange": true,
  "fix": {
    "available": true,
    "candidateVersion": "1.2.1"
  },
  "status": "OPEN",
  "evidenceRef": "scan://assessment-501/findings/501"
}
~~~

CVE names, packages, digests, versions, and URIs in the example are **not real vulnerability data**, only illustrating fields.

### Fields Commonly Needed by Policy

- **Subject identity:** repo/commit, dependency graph revision, or artifact digest.
- **Category:** SAST, secret, dependency, IaC, image, license, policy.
- **Rule/advisory code** and scanner version/ruleset.
- **Severity and confidence**, keeping the two distinct.
- **Introduced vs. baseline** when a comparison baseline exists.
- **Environment/exposure** and resource/applicability.
- **Remediation availability** and next action.
- **Exceptions** if present: owner, scope, expiry, evidence.
- **Timestamp and policy version** used for the decision.
- **Scan completeness:** succeeded, partial, did not run, missing evidence.

**Never collapse "scan did not run" into an empty finding list.** For gates, **missing evidence** is a distinct status.

## 24. Policy-as-Code: Decisions Grounded in Evidence, Not Status Colors

A policy profile can set different conditions for production services versus preview environments or build tools. The key is that rules are **testable** and enforced in the backend/CI/admission.

### Hypothetical Policy DSL Example

~~~yaml
apiVersion: idp.example.internal/v1
kind: ArtifactSecurityPolicy
metadata:
  name: standard-production-service
spec:
  match:
    environments: [production]
    artifactKinds: [container-image]
  require:
    sourceScan: true
    secretScan: true
    dependencyAssessment: true
    imageScan: true
    sbomBoundToDigest: true
    provenanceVerified: true
    artifactSignatureVerified: true
    allowlistedBuilder: true
  block:
    confirmedActiveSecret: true
    forbiddenRuntimePermission: true
    revokedArtifact: true
    unreviewedCriticalFindings: true
  onScannerUnavailable: hold-release
  onPolicyMismatch: block
  exceptions:
    requireOwner: true
    requireExpiry: true
    requireAudit: true
~~~

This is **not runnable policy schema** for OPA/Kubernetes/CI. It illustrates the questions that must be present. In real environments, "critical" must be defined per risk model, evidence confidence, environment, and exception rules, not merely an automatic scanner label.

### Usable Decisions

| Decision | Meaning | What Developers Should See |
| --- | --- | --- |
| `PASS` | Evidence satisfies profile at evaluation time | Commit/digest, policy version, and scope |
| `WARN` | Findings to track, non-blocking per policy | Finding, owner, due date if applicable |
| `BLOCK` | Mandatory condition failed | Rule, evidence, remediation |
| `REVIEW_REQUIRED` | Requires authorized review | Reviewer, additional info needed |
| `UNKNOWN` | Evidence missing or unverifiable | Why inconclusive and next steps |
| `EXCEPTION_APPLIED` | Permitted under valid exception | Scope, expiry, owner, and audit link |

**PASS is always scoped.** A passing source scan does not mean the artifact is signed; an artifact passing for staging is not necessarily promotable to production.

## 25. Severity Gates: Block Only What Policy Truly Intends to Block

If every "High" finding blocks every PR indefinitely, platforms build massive backlogs and encourage workarounds. Conversely, waving everything through under deadline pressure renders controls meaningless.

### Designing Proportional Rules

- **Issue type:** real secrets, tampered artifacts, and unsigned production images differ in nature from dependency advisories.
- **Certainty:** confirmed vs. heuristic/unverified.
- **New vs. pre-existing:** maintain regression detection without letting baselines mask new issues.
- **Stage:** PR, release, or admission.
- **Environment:** dev sandbox vs. production holding sensitive data.
- **Exposure:** publicly reachable, runtime loaded, build-only, isolated.
- **Remediability:** fixed version, mitigation, profile change.
- **Exception decision:** who approves, for what scope and duration.

### Illustrative Decision Table

| Finding | PR | Production Release | Rationale |
| --- | --- | --- | --- |
| New active credential committed | BLOCK | BLOCK | Needs revoke/rotate and removal |
| Image digest mismatches evidence | N/A before build | BLOCK | Integrity unverified |
| New high-confidence source SAST finding | REVIEW/BLOCK per rule | Block if unresolved per policy | Needs exploit-path evaluation |
| CVE in used dependency, high risk | Possibly BLOCK/REVIEW | BLOCK/REVIEW per profile | Must assess exposure/fix |
| Existing finding triaged with active exception | WARN + evidence | Per exception scope | Must not persist indefinitely |
| Scanner outage | UNKNOWN | HOLD or approved fallback | No basis for PASS |
| Mandatory SBOM missing for release | May be N/A at PR | BLOCK | Missing inventory for digest |

This table is a **policy example** only. Final decisions belong to organizational and environmental policy; do not treat one rigid CVSS threshold as universal truth.

## 26. Baselines Are Not a Free Pass from Accountability

For legacy services, enabling security scans for the first time can surface numerous findings. Blocking everything immediately can paralyze team pipelines. Treating every existing finding as permanently "accepted" makes backlogs immortal.

### Transitional Approach

1. Run a baseline scan with **explicit coverage and subject**.
2. Categorize findings by risk, exposure, and confidence.
3. Assign owners to issues needing remediation; do not dump every code flaw on the "platform team."
4. Set remediation SLAs/targets proportional to risk and capacity.
5. Enforce **no-new-high-risk-regressions** if chosen by the organization, paired with valid exceptions.
6. Establish backlog reduction milestones and clear deadlines.
7. Update when new advisories emerge, even if dependencies did not change.
8. Ensure baselines never waive **missing checks, leaked credentials, or artifact integrity mismatches**.

### What Makes a Finding "New"?

A vulnerability may be newly **discovered** yet have existed for a long time. Distinguish:

- `introducedInChange`: brought in by the PR/code/dependency change.
- `newlyDisclosed`: new advisory for an existing dependency.
- `newlyDetected`: improved scanner/ruleset visibility.
- `reopened`: expired exception or fix regression.

These "new" categories need distinct workflows and reporting. Simply diffing two scans without accounting for database/ruleset updates leads to wrong conclusions.

## 27. Triage: Turning Alerts Into Accountable Decisions

Scan results should flow through a **triage** process for cases that cannot be auto-resolved.

~~~mermaid
flowchart TD
    Finding["Scanner finding"] --> Normalize["Normalize + deduplicate + identify subject"]
    Normalize --> Confidence{"Sufficient match/confidence?"}
    Confidence -- "No" --> Verify["Reproduce / verify package, context"]
    Confidence -- "Yes" --> Context["Assess exposure, exploitability, fix"]
    Verify --> Context
    Context --> Action{"Actionable path?"}
    Action -- "Fix" --> Remediate["Patch / remove / constrain"]
    Action -- "Mitigation" --> Mitigate["Compensating controls + tests"]
    Action -- "Accept per policy" --> Exception["Time-bound risk exception"]
    Remediate --> Rescan["Re-scan and verify new artifact"]
    Mitigate --> Review["Risk review"]
    Exception --> Review
    Review --> Decision["PASS / WARN / BLOCK per context"]
    Rescan --> Decision
~~~

### Findings Need a Lifecycle

| State | Meaning |
| --- | --- |
| `OPEN` | Detected, unresolved |
| `TRIAGING` | Being verified and classified |
| `FIX_IN_PROGRESS` | Has owner and remediation plan |
| `MITIGATED` | Risk-reduction measures applied, requiring verification and monitoring |
| `EXCEPTION_GRANTED` | Accepted within approved scope/expiry |
| `FALSE_POSITIVE` | Evidence confirms erroneous tool mapping per workflow |
| `RESOLVED` | New artifact/source verified to eliminate the finding |
| `REOPENED` | Issue recurred or exception expired/invalidated |

Do not edit or delete historical findings to make dashboards look clean. Record **triage evidence and decisions**; when scanners/rules evolve, findings can be reconciled.

## 28. Exceptions and Waivers: Controlled Paths, Not an "Ignore" Button

In large organizations, there are always cases where a dependency cannot be updated immediately: no patch exists, the patch introduces breaking changes, or data migration is required. **Controlled exceptions** are better than users secretly disabling scanners.

### Exception Record Contents

~~~yaml
# Example exception data, not a specific company policy
exceptionId: SEC-EX-2042
findingRefs:
  - finding-501
scope:
  serviceId: team-commerce/orders-api
  environment: staging
  artifactKind: container-image
  findingCategory: dependency-vulnerability
reason: "No compatible fix; mitigation assessed"
mitigation:
  description: "Restrict exposed feature and verify runtime behavior"
  evidenceRef: review-2042
owner: team-commerce
approvedByRole: security-reviewer
validUntil: "2026-12-31T00:00:00Z"
status: APPROVED
~~~

This illustrates **required fields**, not a real granted exception. To be valid, the workflow must check signer/reviewer, scope, risk acceptance, expiry, and policy version.

### Governance Rules

- No indefinite exceptions by default.
- A staging exception does not apply to production.
- Waiving finding A does not exempt the entire scanner.
- Maintain an owner and re-evaluation path when advisories, exposure, or policies change.
- Audit who requested, who approved, why, and when.
- Upon expiration, gates re-evaluate against current data.
- Support early revocation if serious exploitation evidence emerges.

**Critical invariant:** missing mandatory signatures/provenance or tampered artifacts must never be bypassed via a generic dependency vulnerability exception.

## 29. Managing False Positives and Signal Quality

Noisy scanners cause "alert fatigue," eroding developer trust and making real alerts look like false ones.

### Ways to Improve

1. Normalize finding fingerprints to deduplicate the same issue across scanners.
2. Provide confidence and evidence type; avoid flattening everything into severity alone.
3. Attach annotations to exact files/lines/dependencies/manifest paths where possible.
4. Surface **new and actionable findings** on PRs; offer full views in the portal.
5. Provide ecosystem/version-specific remediation links, rather than generic "Fix it" text.
6. Assign rule owners and an evidence-backed false-positive reporting workflow.
7. Run regression tests for rules when tuning.
8. Track false positives/false negatives identified via feedback.
9. Avoid broad glob suppressions that exclude entire directories of critical code.
10. Do not rely on AI summaries or heuristics as sole evidence to auto-unblock high risks.

### Distinguishing Alert Noise from Missing Coverage

Fewer findings due to **scanning less** is not quality improvement. Dashboards need:
- *Findings per relevant artifact/scan*.
- *Coverage* by artifact type and required workflow.
- *Actionability* and true fix rate.
- *False-positive rate* per rule/tool.
- *Scanner failure/skipped rate*.

Never optimize solely for "decreasing alert counts."

## 30. Results Must Be Re-Verifiable and Auditable

A `PASS` on a PR at 10:00 may no longer apply when the main branch changes at 11:00 or when the advisory database updates. Security evidence needs **subject, timestamp, and policy version**.

### Suggested Assessment Record

~~~json
{
  "assessmentId": "assessment-2042",
  "subject": {
    "kind": "container-image",
    "digest": "sha256:illustrative",
    "sourceCommit": "commit-abc123"
  },
  "policy": {
    "profile": "standard-production-service",
    "version": "security-policy-7"
  },
  "checks": [
    {"code": "SOURCE_SAST", "status": "PASS", "sourceCommit": "commit-abc123"},
    {"code": "SECRET_SCAN", "status": "PASS", "sourceCommit": "commit-abc123"},
    {"code": "SCA", "status": "PASS", "subjectDigest": "sha256:illustrative"},
    {"code": "SBOM", "status": "PASS", "subjectDigest": "sha256:illustrative"},
    {"code": "SIGNATURE", "status": "PASS", "subjectDigest": "sha256:illustrative"}
  ],
  "decision": "PASS",
  "evaluatedAt": "2026-12-01T08:10:00Z"
}
~~~

This is a **hypothetical** record; the digest is an invalid placeholder and statuses do not reflect real scan outputs. Production APIs must link verifiable evidence references, scanner/tool versions, and appropriate read permissions.

### Retention and Provenance of the Evidence Itself

- Retain evidence long enough for incidents, audits, deprecation, and migration.
- Protect assessment storage from unauthorized edits/deletions.
- Scope read access: source path details or dependencies can be sensitive.
- Never store leaking secrets/tokens/raw request payloads.
- Record scanner ruleset/advisory snapshot versions for historical reconciliation.
- Track whether the **entire artifact** or only a subset was scanned.
- When re-scanning generates a new report, never silently overwrite decision history.

## 31. Promotion and Deployment: Same Digest, Latest Policy Check

A safe deployment path uses **immutable artifacts** built/tested/scanned/signed at release time, then promotes the same digest through environments via workflow.

### Avoiding Ambiguous Rebuilds

~~~text
Source commit abc123
    |
    v
Trusted build produces digest sha256:<A>
    |
    +-- SCA/image scan for digest A
    +-- SBOM for digest A
    +-- Provenance/signature for digest A
    |
    v
Staging deploy digest A
    |
    v
Production admission verifies digest A + current policy
    |
    v
Production deploy digest A
~~~

If production rebuilds and yields digest B, evidence must be generated/verified **for B**, without borrowing A's PASS.

### Policies Can Change Before Deploy

An artifact approved yesterday may be revoked this morning due to a publisher incident. Admission must evaluate **current revocation/trust policy**. If old scan evidence needs refreshing, the platform can re-evaluate advisories/exceptions without rebuilding, depending on evidence type and policy.

### Do Not Confuse Milestones

- Artifact **built** is not **published**.
- Published is not **approved for production**.
- Approved is not **deployed**.
- Deployed is not **READY**.
- Initially READY does not guarantee runtime remains healthy.

Operation/deployment statuses in the IDP must express these milestones semantically, not just with a single `SUCCESS` label.

## 32. Runtime Inventory and Continuous Post-Release Checking

Supply chain security does not end when deployment finishes. A new CVE can affect running images, a signing key can be revoked, or a template can leave hundreds of services sharing a vulnerable dependency.

### Relationships to Maintain

- Source repository/commit → artifact digest.
- Artifact digest → SBOM, provenance, scan decision.
- Artifact digest → deployment/environment/service owner.
- Service → template ID/version and generated repository.
- Plugin release → installed IDP instances and effective permissions.
- Integration release → connected tenants/scopes/tokens.
- Finding/advisory → affected artifacts and running workloads.
- Revocation/exception → consumers and remediation state.

### When a New Risk Is Discovered

1. Identify the advisory or trust incident and certainty level.
2. Locate affected artifacts/deployments via inventory/SBOMs.
3. Prioritize by exposure, data class, environment, and privileges.
4. Notify the proper owner with resources/digests and remediation.
5. Support updates, rebuilds, redeployments, or revocations per policy.
6. Verify the new artifact and new deployment; avoid reporting completion on PR merge alone.
7. Audit remaining status and deadlines/escalations.

Do not assume uninstalling a plugin revokes all tokens, webhooks, or previously sent data. Evaluate lifecycles and side effects separately.

## 33. Templates, Plugins, and Integrations Need Permission-Specific Checks

### Templates

Beyond SAST/SCA of template source, **test-generate a sample repository** in a sandbox and check:
- Generated CI workflows and permissions.
- Base image/dependency versions and lockfiles.
- IaC policies and default IAM/network settings.
- Hooks do not download/execute scripts outside allowed sources.
- Secret references instead of plaintext.
- Build/test output produces artifacts matching the contract.

### Plugins

Beyond source/package/image checks:
- Verify publisher, digest/signature/provenance against trust policy.
- Compare **permission deltas** on upgrade.
- Assess backend vs. browser runtime, isolation, and egress.
- Test that plugins cannot exceed scopes or crash the host on failure.
- Pin versions, verify compatibility with IDP APIs.
- Maintain disable/rollback/incident workflows.

### Integrations

Beyond SCA of the connector adapter:
- OAuth/API scopes fit the task.
- Control outbound egress/SSRF and callback domains.
- Webhook signatures, replay protection, and event idempotency.
- Tenant/repo/service bindings.
- Secret rotation/revocation and handling when vendors are down.
- Check permission diffs when vendor/API versions change.

**Never treat a passing SCA scan as sufficient for a plugin reading secrets or an integration with deploy rights.** Runtime permission checks are **complementary** controls, not substitutes for vulnerability scanning.

## 34. PR Feedback: Error Codes, Subjects, and How to Fix

Developers need to see **reasons and remediation paths** right where they edit code.

A helpful check:

~~~text
Check: idp-security / BLOCKED
Service: team-commerce/orders-api
Change: PR #184, commit abc123
Policy: standard-production-service@security-policy-7

Finding: DEPENDENCY_VULNERABILITY
Dependency: example-library 1.2.0
Location: package-lock.json (resolved dependency)
Scope: runtime dependency
Status: NEW IN THIS CHANGE
Action:
  - Update to a version evaluated by the dependency policy.
  - Re-run lockfile resolution and tests.
  - If no compatible fix, request scoped risk review.

Evidence: /assessments/assessment-2042
Documentation: /docs/security/dependency-remediation
~~~

This is an **illustrative message**, not a real finding or recommendation for a specific package version.

### UX Rules

1. First label answers **PASS/WARN/BLOCK/REVIEW/UNKNOWN**.
2. Identify the **subject**: repo/commit, dependency/image digest, environment.
3. Machine-readable error codes and clear human messages.
4. Pinpoint file/path or resource, avoiding forcing users to open 10MB logs to find the first line.
5. Provide ecosystem/version-appropriate remediation and doc links.
6. For false positives, offer a report/triage workflow.
7. For exceptions, state reviewer, scope, and expiry.
8. Never leak secrets or tokens in annotations.
9. Distinguish **scanner failure** from "0 findings."
10. In multi-step scans, show both overall policy conclusion and individual check statuses.

## 35. Portal, CLI, APIs, and GitOps Must Agree on Decisions

The same artifact cannot be "allowed" in the portal yet "unchecked" when installed from the CLI.

| Channel | Appropriate Presentation | Shared Evidence/Contract |
| --- | --- | --- |
| **Portal** | Security tab, summary, policy reason, owner, and links | Assessment ID, digest, policy version |
| **Pull request** | Required checks + file/dependency annotations | Findings, change context |
| **CLI** | Exit codes, error codes, JSON, remediation | Same assessment and decision |
| **API** | Structured checks/errors, links, operation ID | Same backend policy decision |
| **GitOps/admission** | Pre-apply evaluation, events, and deployment status | Verifies digest/signature/policy |
| **Service catalog** | Inventory and scope-specific status badges | Summary with timestamp and provenance |

### Illustrative API

~~~http
GET /v1/security/assessments/assessment-2042
Authorization: Bearer <authorized-token>
Accept: application/json
~~~

~~~json
{
  "assessmentId": "assessment-2042",
  "subject": {
    "kind": "container-image",
    "digest": "sha256:illustrative"
  },
  "policy": "standard-production-service",
  "decision": "BLOCK",
  "reasonCodes": ["UNREVIEWED_HIGH_RISK_FINDING"],
  "checks": [
    {"type": "IMAGE_SCAN", "status": "FAIL"},
    {"type": "SBOM", "status": "PASS"},
    {"type": "PROVENANCE", "status": "PASS"}
  ],
  "nextActions": [
    {"type": "REMEDIATE", "label": "Update dependency and build new artifact"},
    {"type": "REQUEST_REVIEW", "label": "Request risk assessment"}
  ]
}
~~~

All values are **examples**; real APIs must guard findings, paths, evidence, and operation IDs by permissions. Only **backend/admission APIs** hold decision authority, never client-submitted `decision: PASS`.

## 36. CI Time and Resources: Good Checks Must Be Operable

A default pipeline must be **fast enough for developer loops**, yet cannot buy speed by skipping mandatory checks.

### Practical Optimizations

- Run independent source/secret/lockfile/IaC checks **in parallel** on PRs.
- Use commit-diff incremental scanning where supported, backed by periodic full scans per policy so coverage is not lost.
- Cache dependencies by **lockfile+runtime+source policy**, with integrity and isolation across trust tiers.
- Reuse **content-addressed artifacts/evidence** when subject digests and policy freshness remain valid.
- Defer heavy scans like full image/SBOM/provenance to the release stage if PRs do not produce final artifacts.
- Skip heavy DAST on README-only edits lacking behavioral changes, while retaining relevant required checks.
- Cap concurrency/worker resources to prevent org-wide slowdowns.
- Show statistical ETAs or elapsed time **when evidence-backed**, never fabricating completion estimates.
- For scanner outages, return distinct statuses and recovery paths rather than hanging jobs indefinitely.

### Cache Risks

Caches speed things up but can carry untrusted dependencies/artifacts. Never share sensitive caches between untrusted PRs and privileged signing/release jobs. Cache hits require integrity verification, and cached **scan results** apply only to the **exact subject within policy freshness limits**.

### Measuring the Right Bottlenecks

Do not measure total CI duration alone; break down:
- Runner queue time.
- Time per scan type.
- Review wait time.
- Advisory DB download time.
- Build/sign/publish time.
- Time from PR to approved/deployed artifact.

If runner queues are the bottleneck, trimming SAST rules will not help much.

## 37. When Scanners, Registries, or Advisory Feeds Are Unavailable

A connection error to a scanner does not mean code has vulnerabilities; nor does it **permit concluding PASS**.

| Situation | Honest Status | Policy Behavior |
| --- | --- | --- |
| Scan completes with zero findings in scope | `PASS` with coverage/evidence | Proceed if other checks pass |
| Scan detects blocking issue | `BLOCK` | Remediation/review |
| Scanner not run because job not yet scheduled | `PENDING` | Wait |
| Scanner crashed or timed out | `UNAVAILABLE` or `ERROR` | Retry/backoff, fail-safe per risk |
| Advisory DB outdated | `STALE_EVIDENCE` | Enforce freshness bounds; re-evaluate |
| Registry disconnected during build | `UNKNOWN/RETRYABLE` | Do not assume artifact was/was not created |
| Signature verification impossible | `VERIFICATION_UNAVAILABLE` | Do not promote high-privilege artifacts if required by policy |
| Artifact revoked | `BLOCKED/REVOKED` | Block, open incident/remediation |

### Fail Safe with a Recovery Path

For production artifacts, if mandatory signatures/provenance cannot be verified, **holding the release** is easily defensible. For lower-criticality checks, an organization can define an **approved degraded mode**, yet must never turn a scanner error into a green checkmark.

Users need to:
- Know whether the failure is in the scanner or in the code.
- See the operation/check ID, status, and last update time.
- Know whether auto-retry occurs and when to escalate.
- Not have to modify code just to work around a scanner outage.
- Not have to resubmit the entire deployment if the backend already accepted the operation.

## 38. Incident Workflow When an Artifact or Build Is Compromised

A published artifact may be suspected of tampering or build identity compromise. Defensive steps must go beyond reporting "scan failed."

~~~mermaid
flowchart TD
    Alert["Compromise signal: artifact/build/publisher"] --> Contain["Contain: pause promotion, revoke credentials as needed"]
    Contain --> Inventory["Map digests to deployed consumers"]
    Inventory --> Assess["Assess affected services, privileges, data impact"]
    Assess --> Fix["Rebuild from trusted source / patch / rotate"]
    Fix --> Verify["Re-scan + verify new provenance and signature"]
    Verify --> Deploy["Controlled rollout / rollback to trusted digest"]
    Deploy --> Observe["Monitor and confirm remediation"]
    Contain --> Audit["Preserve audit and forensic evidence"]
~~~

### Distinguishing Actions

- **Pause new installs:** stop further artifact propagation.
- **Revoke publisher/key:** block use of compromised identity, execute rotation plan.
- **Isolate plugin/runtime:** limit impact of running code.
- **Identify deployed consumers:** use digest-based inventory, not tags alone.
- **Rotate secrets:** if credential access or exposure was possible.
- **Rebuild/replace:** produce new artifacts and evidence from trusted sources.
- **Rollback:** only to a digest that is **not revoked and still meets policy**.
- **Post-check:** confirm deployments actually run the new digest and achieve expected health.

For compromised templates, generated repos/services can outlive the template itself; inventory and assess every output. Removing a template from the catalog **does not fix already-created repositories**.

## 39. Ownership: Who Fixes Which Finding?

A workflow fails when every finding is assigned to the "security team," even though security does not own the code or deployment.

| Issue Type | Initial Owner | Collaborating Roles |
| --- | --- | --- |
| Application/SAST bugs | Service owner | Security advises on risk |
| Direct/transitive dependencies | Service owner or template owner depending on source | Platform provides update tooling |
| Flawed standard base image | Platform/base image owner | Service owners bump digest/rebuild |
| Template propagating flawed workflows | Template/golden-path owner | Service owners update |
| Flawed reusable CI workflow | CI/platform owner | Security and affected users |
| Signing/provenance infrastructure | Build/publisher owner | Platform security |
| Unclear vulnerability policy | Security policy owner | Platform product owner |
| Over-broad plugin permissions | Plugin owner + runtime owner | Security reviewer |
| Integration OAuth scopes | Integration owner | IAM/security |
| Scanner outage | Platform security tooling owner | Service owners notified of status |
| Committed secret | Credential owner and service owner | Security/incident response |
| Exception approval | Authorized role per risk policy | Service owner responsible for remediation |

**IDP product owners** must monitor developer outcomes: can they self-remediate findings, how long to ready, are there unjustified blocks or ticket ping-pong? **Security owners** own risk policies and exceptions, rather than becoming the dependency-upgraders for every service.

## 40. Measuring Protection Effectiveness and Developer Experience

To keep default checks from becoming dead weight, track metrics on **coverage, decision reliability, fixability, and time to outcome**.

| Metric | Suggested Measurement | Question |
| --- | --- | --- |
| **Required-check coverage** | % of repos/builds/deployments with appropriate checks | Are there bypasses? |
| **Scan completeness** | % of scans completed, partial, skipped, or unavailable | Is PASS trustworthy? |
| **Median/p95 scan latency** | By check type and repo size | Where is CI slow? |
| **Time to actionable feedback** | From PR to error message with remediation | How long do developers wait? |
| **New high-risk finding rate** | New findings per change/commit, categorized | Are golden paths reducing defects? |
| **False-positive/appeal rate** | Triage rate confirmed erroneous or irrelevant | Are tools noisy? |
| **Mean/percentile remediation time** | From confirmed finding to new passing artifact | Is remediation tooling effective? |
| **Exception age/expiry compliance** | Active/expired/revoked exception counts | Is risk debt lingering? |
| **Artifact evidence coverage** | % of deployed digests with required SBOM/provenance/signatures | Are releases verifiable? |
| **Unpinned/mutable reference rate** | Share of builds/deploys using mutable tags/branches | What is the TOCTOU exposure? |
| **Time to approved release** | From code ready to authorized artifact | Balance of speed and risk |
| **Vulnerability exposure window** | From critical advisory to deployed remediation | How is post-release lifecycle working? |
| **Affected-consumer discovery time** | During incidents, time to find all digests/services | Is inventory effective? |
| **Security-related support tickets** | Tickets by rule and capability | Are messages clear and self-service? |

### Do Not Optimize a Single Number

- More scanning is not automatically better if redundant, noisy, or missing key coverage.
- A high PASS rate can mean tools were turned off.
- A high BLOCK rate can mean default templates are spreading issues.
- Low mean remediation time can mean false-positive closures are misused.
- Fast CI without deployment-time artifact verification leaves a control gap.
- "CVE count = 0" does not prove safety; detection depends on tools/advisories/coverage.

Analyze by **capability, template version, environment, artifact kind, check category, and team owner**; avoid using scan results to judge individual performance.

## 41. Practical Scenario A: Template Generates a Service with a Token in the CI Workflow

**Context:** a developer creates `payments-api` from `service-node-standard`. The generated CI file uses a token with repository-write permissions across all jobs, including jobs running untrusted PR code. Secret scanning finds nothing because the token is injected at runtime, not committed in source.

### Why Typical Scans Were Not Enough

- Secret scan can PASS because **no literal secret** sits in files.
- SCA can PASS because dependencies have no known advisories.
- SAST may not understand **CI job trust boundaries**.
- The flaw lies in the **CI permission model and credential issuance**.

### Remediation Design

1. Add **CI workflow policy checks** for event contexts, token permissions, and secrets.
2. Separate **read-only** PR validation jobs from release jobs holding publish rights.
3. Keep signing/deploy tokens out of jobs running unreviewed PR code.
4. Use short-lived workload identities where possible, scoped to the task.
5. Update the source template and test generated repos.
6. Record template version/digest and inventory services created from the flawed version.
7. Publish a migration guide and assist existing repositories.
8. Re-run checks and verify real CI runs use the updated permissions.

### Questions

- Why is "secret scan PASS" insufficient to permit this job?
- Does the issue belong to the template owner or the developer? Who must collaborate?
- How do you locate services generated from the flawed template?
- Should all CI be halted immediately, or should impact and actual permissions be evaluated per incident policy?

## 42. Practical Scenario B: Dependency CVE in Runtime Image

**Context:** a PR upgrades a package. Lockfile SCA detects no new issues, yet post-build image scanning flags a critical advisory in an OS library. Production release is blocked.

### Analysis

- Lockfile SCA and image scanning inspect **two distinct component sets**.
- The issue may stem from the **base image** rather than application packages.
- If the library sits in the final runtime image, assess impact/exposure per policy.
- If no fix exists, apply mitigation or a scoped, time-bound exception.
- "PR merged" does not equate to safe to deploy.

### Recovery Path

| Step | Action |
| --- | --- |
| Verify | Inspect package identity/version, image digest, advisory confidence |
| Identify owner | Platform base image vs. service layer |
| Fix | Update base image/package or remove dependency if appropriate |
| If no fix | Evaluate exposure/compensating controls and risk review |
| Rebuild | Produce new digest in a trusted build |
| Re-scan/attest | Image scan, SBOM, provenance, signature for the new digest |
| Promote | Verify current policy before staging/production |
| Runtime | Confirm deployment uses the new digest and reaches healthy state |

### Questions

- Why cannot lockfile SCA results override an image scan finding?
- If a dependency exists only in the build stage, is it completely risk-free?
- If an artifact is validly signed yet carries a CVE, can policy still BLOCK it?
- Can a staging exception be reused in production?

## 43. Practical Scenario C: Scanned Artifact Swapped Before Deployment

**Context:** a pipeline scans an image tagged `release-candidate` and records PASS. Later, another job updates the tag. A GitOps deployment still points to that tag and pulls a new, unscanned digest.

### Mistakes

- Gate checked a **tag**, failing to bind evidence to a digest.
- Deployed via a mutable reference.
- No verification at admission.
- No deployed digest inventory for reconciliation.

### Correct Design

1. Post-build, capture immutable digest A.
2. Point all scan/SBOM/provenance/signature evidence to **subject A**.
3. Promote only digest A after the policy decision.
4. GitOps manifests reference digest A or use a controlled immutable resolver.
5. Admission verifies signatures/evidence for exact digest A and current policy.
6. Runtime inventory records the deployed digest.
7. If version B is needed, run a separate assessment for B.

### Questions

- If a tag has a fixed version name like `v1.2.3`, can digest pinning be skipped?
- If a validly signed attestation names subject B, can it authorize deploying A?
- Which steps must fail safe when the registry/verifier disconnects?

## 44. End-to-End Acceptance Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Service created from standard template | CI checks appear automatically, with owner/policy |
| PR removes scanner config | Required gate still detects missing evidence |
| PR contains real credential | Blocked per policy, secret not printed, revoke/rotate guidance shown |
| PR touches only unrelated generated code | Tool scope explained, no ungrounded skip |
| Transitively vulnerable dependency | SCA identifies and traces dependency path |
| Public package shares internal name | Resolver policy blocks unauthorized source |
| Image OS package issue | Final-digest image scan detects it despite clean lockfile |
| IaC opens network access beyond policy | PR annotates field/line and fix |
| CI job runs PR code with prod-write token | Workflow policy blocks/fixes permissions |
| SBOM subject mismatches image | Release gate rejects |
| Provenance builder outside allowlist | Release/admission BLOCKS per profile |
| Artifact swapped between scan and deploy | Digest verification blocks |
| Mutable tag yet digest pinned and verified | Exact evaluated artifact is used |
| Scanner outage | `UNKNOWN/UNAVAILABLE`, never auto-PASS |
| Stale advisory DB | Evidence freshness evaluated per policy |
| New low-confidence finding | Evidence-based triage, not auto-dismissed |
| Old finding with expired exception | Gate re-evaluates and notifies owner |
| Two scanners report same issue | Deduplicated for UX while preserving evidence sources |
| Dependency fixed in source without rebuild | Do not claim production image is fixed |
| Plugin update widens scopes | Permission diff and review independent of SCA |
| Forged integration webhook | Trust/policy gateway blocks even if adapter scan PASSED |
| GitOps PR merged but admission BLOCKS | Deployment not READY, shows operation/error link |
| Signed artifact later revoked | Admission blocks under updated trust policy |
| Runtime still runs old digest post-remediation | Inventory/rollout status shows incomplete |
| User lacks permission to view finding details | API filters data while keeping support path |
| Portal and CLI submit same digest | Identical policy decision/reason codes |
| Publisher compromise incident | Locate impacted services via digest/template lineage |
| Baseline with many issues | Assigned owners and remediation roadmap, not ignored permanently |
| DAST on staging | Runs within authorized scope, with load limits |
| Scan cache hit | Guarantees matching subject/policy freshness and isolation |
| Job canceled or timed out | Does not become PASS; clear status |
| Developer retries workflow | Does not duplicate release side effects; history preserved |

### Given–When–Then

**Given** a developer creates a service from a supported golden path, **when** they open their first pull request, **then** applicable source/dependency/config checks appear without manually assembling scanners.

**Given** an image was scanned under digest A, **when** a deployment references digest B, **then** admission rejects A's evidence as proof for B.

**Given** dependency SCA detects a CVE without sufficient confidence in package identity, **when** results enter policy, **then** the system records confidence and a triage path rather than feigning certainty.

**Given** a real secret is detected in a PR, **when** the developer removes the string from the file, **then** the workflow still guides revoking/rotating the potentially exposed credential rather than treating file deletion as complete remediation.

**Given** a mandatory production scanner is unreachable, **when** the pipeline attempts promotion, **then** it never gets a false PASS; it returns `UNAVAILABLE` and safe policy behavior.

**Given** an artifact is validly signed yet the scanner detects issues above threshold, **when** policy evaluates, **then** the signature does not bypass the vulnerability decision.

**Given** a service owner fixes a dependency and builds a new image, **when** rollout finishes, **then** evidence along with deployed digest and current health confirm the real resource runs the new version.

## 45. Rollout Roadmap for Platform Teams

### Phase 1 — Pick a High-Traffic Golden Path

Choose a widely used service type with clear build artifacts, such as a containerized REST service from a template. Establish source/dependency/artifact inventories and risks to guard against.

### Phase 2 — Default Checks at PR

Integrate SAST, secrets, SCA/lockfiles, IaC/CI config checks, and feedback. Enforce required statuses with PASS/BLOCK/WARN/UNKNOWN semantics; define owners and valid skips.

### Phase 3 — Artifact Evidence and Build Separation

Move builds onto managed runners, separate PR/release jobs, scan final images, generate SBOMs/provenance/signatures, and pin digests. Store evidence per commit/digest.

### Phase 4 — Promotion and Admission Policies

Enforce policies at publish/promote/deploy points, checking subject digests, signers/builders, vulnerability decisions, revocations, and environment-specific guardrails. Update the service catalog with deployed digests.

### Phase 5 — Remediation Workflows and Signal Quality

Standardize triage, owners, exceptions, docs, PR annotations, quick fixes, and support. Track false positives, time-to-fix, scanner outages, and baseline backlogs.

### Phase 6 — Continuity and Expansion

Use SBOMs/inventories to re-evaluate new advisories and incidents. Protect templates, plugins, integrations, IaC, and build tooling per the risk model. Update reusable pipelines via versioning/compatibility processes and regression testing.

**Do not start by buying numerous scanners before asking what developers need.** Lock down **risk policies, ownership, artifact identity, and fix journeys** alongside tool selection.

## 46. Checklist for Shipping "Security Checks by Default"

- [ ] Golden paths maintain inventories of sources, dependencies, artifacts, runtimes, and owners.
- [ ] Required checks bind to capabilities/environments from a trusted policy source.
- [ ] Source scans, secret scans, SCA/lockfiles, and IaC/config checks run at appropriate stages.
- [ ] Checks are enforced in CI/backend; local hooks are never the sole boundary.
- [ ] Secret findings never re-expose credentials; revoke/rotate guidance is provided.
- [ ] Dependency policies cover direct, transitive, build/runtime, and exact resolved versions.
- [ ] Registry, namespace, and resolver policies mitigate dependency confusion.
- [ ] License/compliance findings have owners and appropriate review workflows.
- [ ] Image scans bind to exact final image digests, not merely Dockerfiles/base tags.
- [ ] Reusable CI workflows and action dependencies are governed and reviewed.
- [ ] Build runners separate untrusted inputs from signing/publish/deploy privileges.
- [ ] Artifacts carry SBOMs, provenance/signatures per profile with matching subject digests.
- [ ] Promotions never implicitly reuse scan results from another artifact.
- [ ] GitOps/admission verify current trust policies and exact deployed digests.
- [ ] Runtime inventory links digest, service, environment, owner, and version.
- [ ] Sufficient data exists to re-evaluate when advisories or signing trust change.
- [ ] Findings include code, severity, confidence, subject, timestamp, and remediation.
- [ ] Policy decisions distinguish PASS/WARN/BLOCK/REVIEW/UNKNOWN.
- [ ] Scanner SKIP/ERROR/UNAVAILABLE are never counted as PASS.
- [ ] Baselines and new advisories have governing rules without masking regressions.
- [ ] Exceptions have scopes, owners, approvers, expirations, audits, and reviews.
- [ ] Permission/config checks cover templates/plugins/integrations per risk.
- [ ] PR/portal/CLI/API/Git share policy decisions and link to evidence.
- [ ] Developers see the affected file/dependency/step and how to remediate.
- [ ] Logs/assessments exclude secrets, tokens, or out-of-scope data.
- [ ] Scan caches have integrity, isolation, and freshness contracts.
- [ ] Tests cover scanner outages, tag mutation, missing evidence, policy bypass, and replay.
- [ ] Incident runbooks and consumer-discovery exist for artifact revocation.
- [ ] Owners exist for scanners, policies, golden paths, base images, dependencies, and remediation.
- [ ] Track coverage, quality, latency, time-to-fix, exception age, and deployed risk.
- [ ] Never use "0 CVEs" or "signed" as claims of absolute safety.

## 47. Conclusion

**Checking code, dependencies, and artifacts in the default workflow** turns supply chain security into a **built-in capability** of an Internal Developer Platform. Rather than asking every developer to remember to install scanners, configure registries, sign images, and reconcile pipelines, the IDP embeds appropriate assurances into golden paths, CI/CD, artifact registries, and admission policies.

For those checks to have real value, the platform must know **which exact source revision**, **which dependency graph**, **which artifact digest**, **which policy at what time**, and **which environment** are being evaluated. Together with signatures, provenance, SBOMs, least privilege, and post-release risk detection, this forms the foundation to prevent scanned releases from being swapped before deployment or outdated dependencies from silently spreading.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the desired outcome is not merely more green checkmarks. It is a self-service journey where developers **receive timely feedback, understand why something is blocked, have a fix path, and carry the exact evaluated artifact into production**, while platform teams hold the evidence, ownership, auditability, and response capabilities when risks change. When security and developer experience are designed together, **the default path becomes both safe and easy to use**.

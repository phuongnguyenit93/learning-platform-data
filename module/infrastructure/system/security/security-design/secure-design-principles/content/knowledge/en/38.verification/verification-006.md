# Verifying Dependency Trust

## Learning Objectives

After this lesson, learners can:

1. Explain **dependency trust** in software architecture and distinguish verification of integrity, provenance, publisher identity, usage privileges, known vulnerabilities, and actual runtime behavioral safety.
2. Build a **trust policy** for direct, transitive, build-time, and runtime dependencies, container base images, plugins, and CI tools based on trust boundaries and reachable privilege levels.
3. Verify the right component, version, digest, distribution source, signature/attestation, and build provenance; understand the limits of **lockfiles, checksums, SBOMs, signatures, SLSA**, and CVE scanning alone.
4. Design verification gates for adding dependencies, building, signing/publishing artifacts, and deploying, while distinguishing **PASS, FAIL, UNKNOWN** when evidence is missing.
5. Identify and test scenarios such as **dependency confusion, typosquatting, package takeover, compromised maintainer, artifact substitution, poisoned build tools**, and insecure registry configurations.
6. Prove controls aligned with **least privilege, secure defaults, defense in depth, fail-secure error handling**, attack surface reduction, and time-bounded exception handling.

## 1. Why Is "Using a Popular Dependency" Insufficient for Trust?

A team developing an internal banking application uses a library named `ledger-utils`. Initially, the dependency resides in a private registry. A CI configuration change allows the package manager to search for packages of the same name on a public registry. An attacker publishes a package with a higher version number on the public registry, exploiting source-selection rules to make the build pull the wrong package.

Later, a scanning tool reports **no known CVEs**. That result does not protect the team from the package containing malicious code or not being the component they intended to use.

This is the essence of **dependency trust**: deciding **which components the system should trust, from which identities/sources, under what assumptions and privileges**, backed by **verifiable evidence** at every boundary where external software enters. Trust is not a binary property of "good library" vs. "bad library"; it is a **decision scoped by context, time, and evidence**.

In the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, "Verifying Dependency Trust" belongs to the **Verification** layer: proving security assumptions truly hold in real artifacts and environments under the principles of least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction.

### 1.1. Distinct Questions Should Not Be Collapsed Into One "Scan Passed"

| Question | What Must Be Verified | Example Evidence | What That Evidence Does **Not** Prove on Its Own |
| --- | --- | --- | --- |
| **Right component?** | Name, namespace, ecosystem, download source, and intended version | Manifest/lockfile, registry mapping, package identity | That the package has no malicious code |
| **Right content?** | Artifact bytes were not altered between verification and use | Digest, checksum, verification at destination | That the artifact's origin is trustworthy |
| **Who published it?** | Valid signature and signer belongs to trust policy | Signature/attestation with approved identity or key | That the signer was not compromised |
| **How was it built?** | Process, workflow, source code, and build parameters per provenance | Attestation with verified subject and digest | That the build pipeline has no bugs or risky dependencies |
| **Known vulnerabilities?** | Advisories matching package/version and affected conditions | Vulnerability scan, vendor advisory | That no undisclosed vulnerabilities exist |
| **Appropriate privileges?** | What the dependency can do at build/runtime | CI token/IAM policy, sandbox, egress controls | That code cannot cause harm within granted privileges |
| **Right version deployed?** | Verified artifact is the deployed artifact | Image digest, digest-bound SBOM, deployment inventory | That the system lacks bypass routes or other misconfigurations |

**Multiple independent pieces of evidence must be combined.** A valid hash only proves bytes match an expected hash value; if the hash itself was altered from the same untrusted source, it does not verify provenance.

### 1.2. A Dependency Is a Trust Relationship

When introducing a library into an application, you also introduce:

- **Executable code:** functions able to run in-process with the application's privileges.
- **Transitive dependencies:** packages pulled in by that library.
- **Install/build behavior:** scripts, plugins, compiler hooks, or code generation running in CI.
- **Update channels:** registry, maintainers, repository, mirrors, signing keys, and versioning policies.
- **Accessible data and systems:** inputs, secrets, filesystem, network, IAM, memory, audits.

A small package executing during a pipeline's `install` step with access to release secrets can pose a severer risk than a large library reading public data inside a networkless sandbox.

## 2. Threat Modeling Along the Dependency Path

### 2.1. Flow from Source to Production

```mermaid
flowchart LR
    D["Developer / dependency request"] --> M["Manifest + lockfile"]
    R["Registry / Git / vendor release"] --> DL["Download / mirror"]
    M --> DL
    DL --> B["Isolated build"]
    B --> A["Artifact + SBOM + provenance"]
    A --> K["Sign / publish"]
    K --> C["Deploy admission"]
    C --> P["Running workload"]
    V["Advisory / policy / trust roots"] --> DL
    V --> K
    V --> C
    P --> I["Runtime inventory"]
```

Place **trust boundaries** where developers select sources, build machines download dependencies, CI executes external code, artifacts move to registries, clusters admit images, and applications load libraries at runtime. Every edge is a place where an assumption can break.

### 2.2. Actors and Scenarios to Examine

| Scenario | Common Condition | What Must Be Prevented or Detected |
| --- | --- | --- |
| **Dependency confusion** | Internal and public package names collide, resolver prefers wrong source | Never fetch internal packages from public sources |
| **Typosquatting / name impersonation** | Name resembles official package, namespace unchecked | Recognize component identity differs from intended |
| **Package or maintainer takeover** | Publish/maintainer rights compromised | Do not blindly trust a new artifact just by name |
| **Registry/mirror artifact tampering** | Bytes mismatch digest or signature | Detect substitution and halt usage |
| **Poisoned dependency update** | Overly broad constraints, unreviewed auto-updates | Do not accept unapproved versions |
| **Build-script execution** | Package runs post-install scripts or plugins in CI | Limit privileges, secrets, and network access |
| **Compromised CI** | Pipeline uses broad release tokens, untrusted workflows | Reject provenance from unapproved workflows |
| **Post-check artifact swap** | Scan checks tag while deploy tag points to different digest | Verify identical digest at build, publish, and deploy |
| **Runtime dynamic loading** | App loads plugins/modules outside scanned artifact | Control source allowlists and verify at load time |
| **Missing or stale advisories** | Scan failed to run, stale feeds, or missing ecosystem support | Never turn missing data into "safe" |

You need not assume every dependency is compromised. Threat modeling helps pick controls proportionate to **assets, privileges, and exploitability**, avoiding performative security.

### 2.3. Sample Security Invariants

For a payment service:

1. Only dependencies from **approved ecosystems, namespaces, and registries** may resolve for production builds.
2. Artifacts running in production must match the **inspected and approved digest**, never using mutable tags after checks.
3. Build tools from external PRs must not read release signing secrets or hold production deploy rights.
4. New dependencies or high-risk upgrades must undergo review and never silently bypass policy when scanners fail.
5. Runtime operations remain bound by authorization, least privilege, and network isolation, even when a library is deemed trusted.
6. A running workload must be traceable back to its corresponding artifact, build, and dependency inventory.

These are **conditions that must hold**, not merely "installed a scanner."

## 3. Dependency Identity Inventory and Verification Coverage

### 3.1. Reading Three Distinct Layers: Declared, Built, Deployed

| Layer | Common Sources | What to Verify |
| --- | --- | --- |
| **Source declaration** | Manifest, lockfile, dependency graph | Name, ecosystem, direct/transitive, constraints, download source |
| **Built artifact** | Binary, package archive, container image, SBOM | Actual packaged components, CPU arch, build inputs, digest |
| **Deployed workload** | Deployment manifest, image digest, runtime inventory | Exact running artifact, environment/region/owner |

A proper lockfile can pin versions and checksums, yet **does not prove the running container was built from that lockfile**. An SBOM with many entries may still be incomplete if packaging injects extra binaries or runtime plugins are loaded dynamically.

### 3.2. Direct, Transitive, Build-Time, Runtime, and Dynamic

- **Direct dependencies:** declared directly; easier to review yet still pull in transitive packages.
- **Transitive dependencies:** require reading the full dependency graph to trace upgrade origins and blast radius.
- **Build-time tools/plugins:** often execute in CI environments holding credentials, network access, and release privileges; permissions must be separated.
- **Runtime libraries/OS packages:** live inside images; distro-patched packages differ from upstream and affect production.
- **Dynamic dependencies/plugins:** loaded at startup or runtime; do not necessarily appear in the base image SBOM.
- **Vendored/bundled code:** copied or embedded into binaries; manifest-based scanners may miss it.

**Verification criterion:** measure the ratio of production artifacts with inventories containing verifiable identifiers and sources, alongside the list of **unidentified** components. "Unscannable" must display `UNKNOWN`, not `PASS`.

### 3.3. Package Identity Is More Than Display Name

When matching against an allowlist, include sufficient metadata:

```text
component_identity = {
  ecosystem: "maven",
  namespace: "org.example",
  name: "report-client",
  version: "2.4.1",
  registry: "https://packages.example.invalid/maven",
  artifact_digest: "sha256:...exact-content..."
}
```

This record is an example, not a real package or registry. **Namespace and registry** must be interpreted per ecosystem semantics. For instance, two packages sharing a name in two different registries are not necessarily from the same publisher.

PURL (Package URL) is useful for representing component identities across ecosystems, yet **PURL does not authenticate the publisher**. Separate policies for source and signer are required. For OS packages, use actual distro, release, and revision info rather than inferring from upstream versions.

## 4. Verifying Distribution Sources and Permitted Dependencies

### 4.1. Trust Policies Must Be Concrete and Testable

Application-level policy example:

| Component | Allowed Sources | Additional Conditions |
| --- | --- | --- |
| Internal package `org.example:*` | Authenticated private registry | No fallback to public registries |
| External package | Approved registry or mirror | Review name/namespace; lockfile; risk assessment |
| Build plugin | Reviewed plugin allowlist, pinned version/digest | CI sandbox, no broad release tokens |
| Container base image | Permitted registry and verified digest | OS scan, provenance and update policies |
| Runtime plugin | Approved load/download channel, verified | Signature/digest policy at load time |

An `allow all public packages` rule does nothing to reduce name-spoofing risks. Yet an allowlist of "popular packages only" is also insufficient: popular packages can be hijacked or ship malicious releases.

### 4.2. Preventing Dependency Confusion at the Source

For internal packages:

1. Bind **namespace/scope** to the organizational registry so resolvers never look up identically named packages on the Internet.
2. Explicitly configure registry precedence and **no-fallback** behavior when the internal registry is down.
3. Restrict publishing in internal registries by identity and authorization; audit package changes.
4. Pin versions/digests in lockfiles where the ecosystem supports it and verify integrity metadata.
5. Simulation test: when the private registry fails to respond, the build **fails with an alert** rather than silently pulling from another source.

Pre-registering similar package names on public registries can serve as an extra layer, yet **does not replace proper source configuration and fail-safe policy**.

### 4.3. Caution With Automated Updates

A dependency-bump pull request opened by a bot is not inherently more trustworthy than a manual PR. Inspect:

- Whether package name, namespace, registry, maintainer, or publisher changed.
- Whether the release adds install scripts, native binaries, network privileges, or new dependencies.
- Dependency tree deltas and potential ABI/API impacts.
- Advisories and anomalies in the version/release.
- Artifact digests, signatures/provenance, and test status.

Many steps can be automated to lower review cost; however, **auto-merge must not skip risk-blocking rules** or grant release privileges simply because a bot proposed it.

## 5. Verifying Integrity: Checksums, Lockfiles, Digests

### 5.1. Checksums Answer a Narrow Question

Suppose an archive is expected to have digest `H_expected`. Upon download, the system computes `H_downloaded` and compares. If equal under a suitable hash function, the archive bytes match the expected value.

```text
verify_integrity(downloaded_artifact, expected_digest):
    actual = SHA256(downloaded_artifact)
    return constant_time_equal(actual, expected_digest)
```

This is illustrative pseudocode. **Where `expected_digest` comes from must be trustworthy**: if an attacker alters both the archive and the checksum hosted on the same compromised site, the comparison still passes without proving legitimate publisher or benign code.

A digest also does not tell **who created** the artifact, **which build workflow** ran, or **whether the package behaves safely**. It is the foundation for binding evidence to exact bytes, not the final word on safety.

### 5.2. Lockfiles Must Be Checked and Actually Used

A trustworthy build needs:

- A lockfile and an install mode that **does not overwrite the lockfile** during release jobs, where the ecosystem supports it.
- Controls on PRs modifying lockfiles; spotting new packages, versions, download sources, and new transitive deps.
- Package manager integrity checks enabled per ecosystem capabilities.
- Cache hygiene: never skip verification due to cache hits; bind cache keys/metadata to exact artifacts.
- Inspecting post-build binaries or images, not only trusting manifests and lockfiles.
- Protecting source revisions, build configs, and dependency resolution inputs from unauthorized edits.

Exact install commands depend on the ecosystem. Systems vary in version ranges and lockfile formats; processes must verify resolver behavior rather than assuming all package managers act identically.

### 5.3. Tags and Mutable References Create TOCTOU

**Time-of-check-to-time-of-use (TOCTOU)** occurs when an artifact is inspected at time A yet the system uses different content at time B.

```text
INSUFFICIENT:
  scan image "registry.example/app:stable"      # stable currently points to digest A
  deploy image "registry.example/app:stable"    # stable might now point to digest B

BETTER:
  resolve image tag -> digest A
  verify SBOM/signature/provenance/scan for digest A
  deploy image by digest A
  verify running workload uses digest A
```

Do not use illustrative syntax as literal deploy commands. When artifacts replicate across registries, ensure digests/identifiers remain bound across transfers and are re-verified at destination.

## 6. Signatures and Attestations: Right Signer, Right Artifact, Right Policy

### 6.1. Signature Verification Has Three Parts

A cryptographic signature provides proof that a key/identity signed the referenced content. To decide trust, the system must check:

1. **Signature verification:** valid signature over the exact bytes or digest using appropriate algorithm/verification mode.
2. **Signer identity / trust root:** the key/certificate/identity belongs to parties authorized to publish that artifact type.
3. **Policy binding:** that signer is authorized to sign **this artifact, this repository, this workflow, this environment**.

For instance, a "valid signature" using an attacker-generated key is insufficient. A valid certificate belonging to an account lacking production release rights also fails policy.

### 6.2. Provenance and Attestations Answer Different Questions

**Build provenance** records build inputs, process, and outputs in a structured format. An attestation can contain subject digest, builder identity, source revision, workflow, and relevant parameters.

Reference policy data example:

```yaml
# YAML pseudocode expressing criteria, not standard SLSA/in-toto format.
artifact:
  digest: "sha256:APPROVED_DIGEST"
required_provenance:
  subject_digest_equals_deployed_digest: true
  builder_identity: "approved-ci-builder"
  source_repository: "org.example/report-service"
  source_revision_verified: true
  workflow_reference: "release-workflow"
required_signature:
  identity_in_release_allowlist: true
decision_on_missing_attestation: "UNKNOWN_BLOCK_FOR_PRODUCTION"
```

**SLSA** provides a model and requirements to assess assurance levels of source/build/provenance. Claims of "SLSA compliance" must state scope and evidence-backed levels; never treat a self-asserted string field as certification. Formats and workflows evolve across tool versions; during implementation, use official schemas and verifiers for the chosen system.

**In-toto** and similar attestation frameworks attach structured claims to artifacts and supply-chain steps, yet assurance depends on who generates the evidence, signing keys/identities, and verification policies.

### 6.3. Important Limitations

- Signatures only hold if the **root of trust** and signer privileges are controlled; stolen keys or compromised release accounts still produce valid signatures.
- Self-asserted provenance from the **same untrusted process** has limited value unless protected by required attestation controls.
- An SBOM stating "contains component X" does not prove **build outputs actually contain those exact verified bytes** without digest binding.
- Transparency logs can aid signing/publishing auditability when properly integrated and verified, yet do not guarantee code is benign.
- A library from the right source, with a valid signature and zero CVEs, can still contain a backdoor from a compromised maintainer or undisclosed vulnerability.

**Practical takeaway:** verify identity + artifact + build provenance, then **constrain runtime privileges and test behavior** so a signature never becomes a single absolute point of trust.

## 7. SBOM, Vulnerabilities, and "Trustworthiness" Are Three Separate Layers

### 7.1. Role of SBOM

An SBOM is a **component inventory** answering what software is made of. Formats like SPDX and CycloneDX serve inventory and supply-chain sharing needs.

When using SBOMs to verify dependency trust, confirm:

- The SBOM binds to the **exact artifact digest** released/deployed.
- SBOM generation covers runtime, transitive, base image, plugins, and significant vendored components.
- Component identities include ecosystem, version, and source for policy matching.
- The SBOM's integrity is protected and it is produced by a sufficiently trusted process.
- **Unidentifiable** portions are surfaced rather than hidden from coverage metrics.

A structurally complete SBOM can still be inaccurate or incomplete if the generator reads only manifests while build steps add extra binaries into the image.

### 7.2. Vulnerability Scanning Is One Step, Not Complete Verification

CVE/advisory scanning identifies **disclosed vulnerabilities** tied to components and versions. It does not automatically detect:

- Spoofed packages under different names without advisories.
- Swapped build artifacts or unauthorized signers.
- Newly published malicious install scripts lacking CVEs.
- Overly broad CI privileges or secret-reading paths.
- Logic vulnerabilities in how the application uses a library.
- Components absent from inventory or unsupported by the scanner.

Thus, vulnerability scanning and dependency trust verification **complement each other**: vulnerability scanning catches one class of risks; trust verification verifies source, integrity, publisher identity, build path, and allowed privileges.

### 7.3. When Advisories Exist, Assess Real Impact Scope

Do not conclude "affected" solely by package name. Cross-check ecosystem, affected version range, distro backports, configuration, enabled features, reachability, and the running artifact. Conversely, not seeing vulnerable code in a trace does not prove it can never be called.

VEX/"not affected" results may be used when backed by solid evidence and re-evaluated when conditions change; never treat VEX as a permanent exemption label.

## 8. Controlling Dependency Privileges in Build and Runtime

### 8.1. Build-Time Dependencies Often Hold Strong Privileges

Many package managers and build tools run install hooks, codegen, or plugins. When CI runs with access to secrets and artifact publishing, dependencies executed in CI can impact the entire supply chain.

Critical controls:

1. **Separate untrusted builds from trusted releases:** external PRs have no access to release secrets or production credentials.
2. **Restrict network egress** during build/scan steps to actual requirements.
3. **Short-lived, least-scoped tokens**, separating registry read privileges from publish and signing rights.
4. **Disable unnecessary install scripts** automatically; if required, review, sandbox, and log side effects.
5. **Minimal runner and filesystem permissions**, avoiding mounting private keys or full secret workspaces.
6. **Isolation and cleanup** between jobs, preventing untrusted caches or artifacts from feeding downstream release steps.
7. **Trusted provenance** may only be issued by authorized workflows with protected configurations.

A package executing only during build and absent from production images can still trigger a supply-chain compromise.

### 8.2. Runtime Dependencies: Limiting Blast Radius

Even when a dependency comes from the right source, processes can be exploited via user-supplied input. Therefore:

| Privilege / Asset | Defense Measure |
| --- | --- |
| Secrets | Inject only required credentials; avoid exposing unrelated secrets to helper libraries |
| Filesystem | Read-only root filesystem where appropriate; task-scoped file/volume permissions |
| Network | Egress allowlists or scoped denies; prevent free workload access to control plane |
| Data access | Least-privilege service accounts; resource/tenant-level authentication and authorization |
| Executable surface | Disable unused plugins/features, restrict dynamic loading |
| Resource limits | CPU/memory/timeouts/quotas bound impact when dependencies fail or are abused |
| Audit | Record appropriate reason codes/operation IDs without logging credentials or sensitive payloads |

**Defense in depth** means that if a dependency becomes untrustworthy, remaining barriers still bound access and consequences.

## 9. Dependency Trust Verification Gates in CI/CD

### 9.1. Gates at Four Moments

| Stage | Verification Focus | Example Stop Conditions |
| --- | --- | --- |
| **Add/upgrade dependency** | Right source/namespace, lockfile, maintainer/source changes, transitive impact | New package from unapproved registry |
| **Build** | Pinning/integrity resolution, install script rights, SBOM, dependency/OS scan | Cannot verify package bytes or identity within required scope |
| **Publish/release** | Provenance, signer, digest, signing rights, artifact-bound scans | Signature or attestation mismatches release digest |
| **Deploy/runtime** | Approved image digest, admission policy, workload inventory | Tag points to different digest than verified, or missing mandatory evidence |

Gates should link via **digest**. If one step scans package version A while the image contains version B, "scanned" no longer applies to the released artifact.

### 9.2. PASS / FAIL / UNKNOWN Result Model

A good verifier distinguishes:

- **PASS:** valid evidence proves stated policy conditions hold.
- **FAIL:** evidence shows a condition failed; e.g., digest mismatch or unauthorized signer.
- **UNKNOWN:** evidence missing or unverifiable; e.g., registry timeout, stale feed, unsupported artifact type, or attestation service down.

**UNKNOWN is not PASS.** For dependencies able to run in production or high-privilege builds, safe behavior typically blocks the gate / limits functionality and requires investigation or approved exceptions. In lower-risk environments, a limited step may proceed while recording the condition rather than falsely marking "verified."

### 9.3. Tool-Neutral Verification Policy Example

```text
verify_dependency_or_artifact(candidate, context):
    identity = resolve_package_or_image_identity(candidate)
    if identity is UNKNOWN:
        return UNKNOWN("Unable to determine source/identity")

    if not source_allowlisted(identity, context):
        return FAIL("Unapproved registry/namespace")

    if not pinned_and_integrity_verified(candidate):
        return FAIL("Digest mismatch or missing required pinning control")

    if context.requires_signed_provenance:
        attestation = fetch_and_verify_attestation(candidate.digest)
        if attestation is UNAVAILABLE:
            return UNKNOWN("Unable to verify provenance")
        if not signer_and_builder_authorized(attestation, context):
            return FAIL("Signer/builder violates policy")
        if attestation.subject_digest != candidate.digest:
            return FAIL("Attestation does not belong to this artifact")

    inventory = identify_components_in_artifact(candidate)
    if inventory.required_coverage_incomplete:
        return UNKNOWN("Insufficient component coverage")

    risk = evaluate_known_findings_and_runtime_privileges(candidate, context)
    if risk.violates_release_policy:
        return FAIL("Unresolved risk exceeds release gate")

    return PASS("Conditions verified within defined scope")
```

This is pseudocode and **does not define a universal policy for every organization**. Some dependencies may not support signatures/provenance; policy must specify acceptable alternative evidence and decision authority.

### 9.4. Never Let CI Bypass Gates When Verifiers Fail

Scenarios to design upfront:

- Package registry fails to respond.
- Scan lacks data or advisory feed is stale.
- Signing key / trust root service unavailable.
- Tool fails to parse SBOM or attestation.
- CI runner errors yet script exits with code 0.
- A check job has `continue-on-error` or is non-required.
- Untrusted branch modifies pipeline/policy files to disable verification.

**Protect pipeline and policy files themselves**, restrict edit privileges, require appropriate reviews, and log every gate result. Never conflate "scanner did not run" with "scanner found no issues."

## 10. Step-by-Step Verification Example for a Sensitive Dependency

### 10.1. Context

Service `payment-api` is about to add `pay-gateway-sdk` from an external source. The SDK is invoked with payment provider credentials and processes transaction data. The team proposes "it has 10,000 stars on the repo and CVE scans are clean, so allow auto-merge."

This is insufficient evidence, because the component holds critical access and depends on its publisher, update channel, and transitive packages.

### 10.2. Verification Plan

| Step | Action | Evidence to Retain |
| --- | --- | --- |
| **1. Identity** | Confirm ecosystem, namespace, maintainers, and expected registry | Package identity, repository/vendor reference |
| **2. Source** | Check registry mapping, publish rights, and publisher changes | Source policy and relevant release history |
| **3. Version** | Pick explicit version, update lockfile and dependency graph | Manifest/lockfile diff, transitive inventory |
| **4. Integrity** | Verify checksum/digest on downloaded artifact | Expected digest and artifact digest |
| **5. Provenance** | Verify signature/attestation where policy requires and ecosystem supports | Signer/builder identity, subject digest |
| **6. Content/capabilities** | Review install scripts, network endpoints, privileges/secrets | Behavior review, CI sandbox policy, permission map |
| **7. Vulnerability** | Match advisories and affected conditions, not just CVSS | Version/artifact-bound scan results |
| **8. Build** | Build with least-privileged runner, emit digest-bound SBOM | Artifact digest, SBOM, check logs |
| **9. Test** | Test authz policies, SDK error handling, timeouts, sensitive data | Positive/negative/failure tests |
| **10. Release** | Verify image is signed/approved and runs exact digest | Admission result, deployment inventory |

### 10.3. Constraining SDK Privileges

Even if the SDK is legitimate, it executes in the service's process. Design:

- Do not grant system-admin credentials if only service-scoped transactions are needed.
- Prevent raw tokens or card data from entering SDK-generated logs.
- Restrict network egress to required endpoints over verified connections.
- Use safe defaults and verify retry behavior does not duplicate payments.
- Test timeouts and indeterminate responses; never auto-allow or create new side effects when data is missing.
- Monitor abnormal access behavior and update dependencies under control.

**Example takeaway:** dependency trust verification lowers the odds of introducing the wrong or tampered component; **runtime authorization and least privilege** limit damage if the SDK still contains bugs.

## 11. Test Matrix to Prove Trust Policy Enforcement

### 11.1. Negative Tests Must Deliberately Break Assumptions

| Test Scenario | Expectation |
| --- | --- |
| Internal package absent from private registry while same-named package exists on public registry | Build fails; no public fallback |
| Lookalike package name appears in manifest | Review/policy detects different identity |
| Archive modified by one byte after lockfile recorded checksum | Integrity verification FAILS |
| Valid signature yet signer outside allowlist | Trust policy FAILS |
| Signature signs digest A yet digest B is deployed | Admission FAILS |
| Provenance missing required subject digest or source revision | UNKNOWN/FAIL per gate; never PASS |
| Self-asserted attestation from unauthorized builder | Rejected as untrusted provenance |
| Unapproved install script runs during build | Blocked/isolated; cannot access release secrets |
| New transitive package pulled in | Detected in dependency graph/SBOM |
| Image contains vendored library absent from manifest | Inventory flags missing item or artifact analyzer detects it |
| Dependency has no advisories yet source registry changed | Triggers source trust review rather than checking CVEs only |
| Scanner times out or feed is stale | Status UNKNOWN, alerts, never auto-passes mandatory gate |
| CI policy edited from untrusted PR | Workflow/policy protections block unauthorized change |
| Image tag retargeted after scan | Deploy uses approved digest; mismatch detected |
| Runtime loads plugin absent from image | Identity/digest verified at load point or denied |
| Service privileges expand after dependency upgrade | Permission diff reviewed and tested |
| Production rolls back to older image | Re-evaluated against current advisories/policy rather than blindly trusting old build |
| Release job cannot verify root of trust | Blocks signing/publishing or follows approved exception |

### 11.2. Fault Injection and Process Resilience

Test in a controlled environment using **synthetic packages, keys, digests, and mock registries**:

1. Make the private registry return transient errors; observe whether the resolver falls back to another source.
2. Create a synthetic artifact with a mismatched digest; verify both build and deploy gates reject it.
3. Alter signer identity or drop a mandatory attestation field.
4. Cut off the advisory feed; verify freshness alerts and `UNKNOWN` status.
5. Simulate an untrusted PR workflow; verify no publish/release secrets are accessible.
6. Update a tag post-scan; verify admission still deploys the approved artifact digest.
7. Run a canary with minimal service privileges; probe out-of-scope filesystem and network actions.

Never use real malware or malicious packages in production to "prove" policies. Use benign, clearly scoped synthetic artifacts.

### 11.3. PASS Criteria Must Match Scope

A verdict can record:

```yaml
# Illustrative record, not a mandatory policy engine format.
verification_id: deptrust-006-demo
decision: PASS
scope:
  service: payment-api
  environment: staging
  artifact_digest: "sha256:EXAMPLE_ONLY"
verified_controls:
  - package_source_policy
  - lockfile_integrity
  - approved_builder_identity
  - artifact_bound_sbom
  - dependency_advisory_check
  - ci_least_privilege
limitations:
  - "Dynamic external plugins not yet tested"
  - "Production failover path not yet verified"
next_gate:
  production_release_requires: ["plugin_policy", "production_admission"]
```

**PASS in staging** does not automatically prove **PASS in production**, especially when production uses different builders, registries, credentials, base images, or plugin-loading paths. Where material limitations remain, never record `PASS` for a scope wider than existing evidence.

## 12. When Checks Fail: Mitigation and Controlled Exceptions

### 12.1. Distinguishing Three Incident Classes

| Type | Example | Handling Direction |
| --- | --- | --- |
| **Proven FAIL** | Digest mismatch, wrong registry, unauthorized signer | Do not use artifact; investigate source/supply change |
| **UNKNOWN Evidence** | Registry/attestation service down, incomplete SBOM | Halt or limit release per policy, investigate source, gather evidence |
| **Known Unfixed Risk** | Needed dependency unmaintained or lacks patch | Assess exposure/impact, compensating controls, owner, deadline, replacement plan |

Never treat "installs fine" or "functional tests PASS" as sufficient to override a provenance or release-check failure.

### 12.2. Targeted Compensating Controls, Not Blank Checks

If an SDK lacks build provenance meeting policy yet is required by business needs:

- Verify source and signature/digest via alternative verifiable methods.
- Constrain CI/runtime permissions, lock down network egress, and isolate execution where appropriate.
- Mirror/vendor the package into a managed registry after inspection and pin its digest.
- Continuously monitor maintainer/source changes and advisories.
- Maintain a migration plan toward a policy-compliant source/release with a review milestone.

**Never** add a flag disabling verification across the entire pipeline just to admit one package. If risk cannot be reduced within acceptable bounds, defer the feature or adopt an alternative.

### 12.3. Exception Record

| Field | Required Content |
| --- | --- |
| `exception_id` and owner | Who owns remediation and who accepts risk |
| Package/artifact | Ecosystem, namespace, version, digest, service/environment |
| Control gap | Missing signature/provenance, unclear publisher, or policy failure |
| Residual risk | Remaining feasible attack paths, severity, blast radius |
| Compensating controls | Configurations, scope, evidence currently enforced |
| Deadline/review date | Expiration date and re-evaluation milestone |
| Remediation plan | Steps to eliminate exception, replace package, or fix pipeline |
| Reopen trigger | New advisory, publisher change, broken source, altered artifact, real incident |

Anyone with merge rights does not automatically hold authority to **accept security risk for the entire system**. Exception approval requires proper organizational authority.

## 13. Practical Scenario: A Dependency Changes Distribution Source

### 13.1. Problem Statement

An online learning platform uses an internal package `grading-core` for score calculation. Stable releases publish to a private registry; CI builds read manifests and lockfiles. Recently, the development team added a public mirror "to improve availability."

At the same time, the repo began pulling an install script from a transitive package during builds. CVE scanners still PASS. A newly published package on the public registry shares the name `grading-core` with a higher version. CI just attempted an automatic dependency upgrade.

Answer:

1. Which **trust boundaries** changed?
2. List at least four pieces of evidence to collect verifying the package came from the right source.
3. How to test whether the system is vulnerable to dependency confusion.
4. What conditions allow marking the verification PASS?
5. How to handle a private registry outage during release under pressure to "just enable fallback"?
6. How to test that install scripts cannot read release secrets?

### 13.2. Reference Analysis

**Changed boundaries:** from "internal package controlled by organization" to "resolver may select public sources," raising substitution/spoofing risk. Install scripts introduce an indirect code-execution boundary inside CI, where privileges and secrets reside.

**Required evidence:**

- Namespace/scope mapped to the private registry per policy.
- Lockfile records exact source, version, and integrity metadata; builds strictly enforce the lockfile.
- Artifact/package digest matches approved release; SBOM/binaries bind to that exact digest.
- Publisher identity and build path verified per ecosystem capabilities.
- Dependency graph identifies which transitive packages supply install scripts, their privileges, and actual sources.
- CI execution policy proves untrusted scripts lack access to release secrets.

**Testing:** temporarily make the private registry unavailable in a controlled environment; stage a synthetic same-named package on an isolated test registry (never the live public Internet); verify the resolver **does not** pull from the public source. Inspect resolver network traffic and build attestations. Never upload real malicious packages to public registries for testing.

**PASS criteria:** only when source, digest, dependency graph, script policy, artifact, and build/deploy evidence all pass review scope. A clean CVE scan is **one** piece of evidence, not sufficient alone.

**If private registry fails:** hold release or use a **managed cache/mirror with verified digests and explicit provenance**, never falling back to same-named packages on external registries. If an alternative is unavoidable, perform risk review and time/scope-bounded exception approval rather than weakening global policy.

**Protecting secrets:** separate jobs running untrusted scripts from signing/publishing jobs, use minimal read tokens, guard permissions and environment variables, restrict network/FS, and test with worthless dummy credentials.

### 13.3. Follow-Up Question

A library has a matching checksum, valid signature, and zero CVEs, yet its signer identity just changed to an account outside the release allowlist. Should production deployment proceed?

**Hint:** do not treat the first three signals as enough. Verify the ownership and identity change via an approved process; a new signer's signature may be cryptographically valid yet **unauthorized** under trust policy. Until verified, record `UNKNOWN` or `FAIL` per criteria and never silently approve.

## 14. Verification Record Template and Closure Criteria

### 14.1. Minimum Evidence to Retain

A dependency trust verification result should link:

- **Artifact:** digest, package set, source revision, build ID, environment, and owner.
- **Source:** registry/namespace, keys/trust roots, signer/builder identity per policy.
- **Verification path:** logs/attestations, SBOM, lockfile diff, scan results, and policy version.
- **Tests:** positive/negative tests, specifically wrong source, digest mismatch, unauthorized signer, and scanner errors.
- **Classification:** PASS/FAIL/UNKNOWN with rationale, limitations, and re-evaluation conditions.
- **Decision:** reviewer, risk acceptor if any, deadline, and release criteria.
- **Post-deploy:** which workloads run which digests; whether any uninventoried components exist.

Avoid placing credentials, private keys, or unnecessary sensitive source content into scan and audit reports.

### 14.2. Pre-Acceptance Dependency Trust Checklist

- [ ] Inventory covers direct, transitive, build-time, runtime, OS, and plugin dependencies bound to exact artifacts.
- [ ] Ecosystem, namespace, registry, version, digest, and owner identified for critical dependencies.
- [ ] Internal package names cannot resolve to public sources when private registries fail.
- [ ] Lockfiles/integrity metadata reviewed and strictly enforced in CI.
- [ ] Artifact bytes match expected digests from approved sources; no TOCTOU gap between check and deploy.
- [ ] Signatures/attestations, where policy requires, verified against exact digests and authorized signers/builders.
- [ ] SBOM bound to exact artifact with inventory gaps assessed.
- [ ] Vulnerabilities/advisories matched by package/version/affected conditions.
- [ ] Install scripts and build plugins lack unneeded access to release secrets; untrusted builds isolated.
- [ ] Runtime dependencies receive least privilege across filesystem, network, secrets, and data.
- [ ] CI/release policies protected against unauthorized edits; scanner/verifier failures never turn into PASS.
- [ ] Negative tests cover wrong source, bad digest, unauthorized signer, missing provenance, stale feed, and swapped image.
- [ ] Deployment systems verify exact approved image digests, not tag names alone.
- [ ] Dynamic loading is controlled or carries documented risks and separate verification paths.
- [ ] Findings and exceptions have owners, scopes, deadlines, evidence, residual risks, and reopen triggers.
- [ ] Production workloads trace back cleanly to artifacts, SBOMs, builds, and verification decisions.

## 15. Common Mistakes

| Mistake | Why Insufficient | Fix |
| --- | --- | --- |
| "Package has many users so it's trusted" | Popularity neither authenticates origin nor prevents takeovers | Verify publisher/source and change history |
| "Clean CVE scan means clean supply chain" | New malware and spoofed packages may lack advisories | Verify source, digest, signer, privileges, and behavior |
| "Checksum matches so code is safe" | Digests do not prove origin/intent or absence of malware | Bind digests to trusted sources and provenance |
| "Valid signature means permitted" | Unauthorized signers can still sign validly | Match signer/builder against policy, subject, and scope |
| "SBOM exists so components are complete" | SBOM may miss vendored/dynamic/OS components | Check coverage and digest binding |
| "Scanned the `stable` tag" | Tags can mutate prior to deployment | Verify and deploy by digest |
| "Private registry failed so fall back to public" | Risks pulling malicious same-named public package | Pin scoped registries, fail-safe |
| "Build-time deps aren't in production so harmless" | Scripts can steal CI secrets and tamper with artifacts | Sandbox jobs, least privilege, separate releases |
| "Has provenance so build cannot be compromised" | Builders or signers can be compromised | Harden builders, roots, workflow reviews, and audits |
| "Verifier timed out, pass to avoid blocking release" | Drops controls right when sources are untrusted | Mark UNKNOWN and enforce explicit conditional gates |
| "PR build reviewed yet prod deploys different build" | Breaks link between evidence and artifact | Bind evidence to digests, verify deployments |
| "Trusted-source dep needs no runtime isolation" | Trusted code still has bugs or gets exploited | Least privilege, network controls, authz, and observability |
| "One-time signed exception lasts forever" | Risks/publishers/advisories evolve | Expiry, periodic review, and reopen triggers |

## Conclusion

**Verifying dependency trust** is the process of proving components entering the system have the **right identity, right source, right content, right build/release process, and right trust scope**, while continuously tracking what is actually deployed. Lockfiles, checksums, SBOMs, signatures, provenance, and vulnerability scans are all useful, yet **no single tool replaces the remaining controls**. By combining digest-bound verification, source/identity policies, least privilege in CI and runtime, negative tests for bad sources/signatures, and fail-safe handling of `UNKNOWN`, engineering teams reduce supply-chain risk without turning "approved dependency" into blank privilege. This is how secure defaults, defense in depth, attack surface reduction, and trust boundary management are practically verified in software architecture.

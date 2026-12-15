# Version pinning

## 1. Goal: controlling build inputs

In the **Dependency and supply chain** chapter, version pinning is binding a dependency to a specific identifier rather than letting the next build automatically choose a different version. The security objective is to control input changes, trace used components, and route upgrades through appropriate review processes.

In module **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS**, requirements must go beyond “every dependency must specify a version”. Designers must determine which components are pinned, whether indirect dependencies are covered, whether downloaded bytes are verified, how CI handles mismatches, and when pinned versions must be updated.

After this lesson, learners should be able to:

- Distinguish version pinning, dependency graph pinning, and artifact content pinning.
- Specify control scope for libraries, plugins, build tools, images, and CI/CD components.
- Link supply chain risks to testable requirements at resolution, download, build, and release steps.
- Establish upgrade, exception, and recovery workflows so pinning does not mean retaining flawed code indefinitely.

Package names, versions, placeholder digests, and deadlines in this lesson are design examples. They are not lists of verified safe versions or upgrade instructions for a specific product.

## 2. Three layers often conflated as “pinning”

### 2.1. Pinning version selection

Declaring `com.example:payment-client:1.4.2` restricts selection more clearly than `1.+`, a version range, or `latest`. Even so, check whether resolver rules can pick another version due to conflicts, constraints, or overrides. The value in the manifest and the final resolved version are not always the same.

A version string also does not necessarily identify immutable content. `SNAPSHOT` artifacts, dependencies marked changing, or repositories allowing overwrites can serve different bytes under the same coordinates.

### 2.2. Pinning the resolved graph

An application might declare A at an exact version, while A depends on B via a range. If only A is pinned, a subsequent resolution can still choose a different B.

```text
Application manifest:
    A = 1.4.2

Metadata of A:
    B = an accepted set of versions

First resolution:  A 1.4.2 -> B 2.1.0
Second resolution: A 1.4.2 -> B 2.2.0
```

A lockfile or equivalent mechanism records selection outcomes for both direct and indirect dependencies within tool-supported scope. Yet having a lockfile in Git is not enough: CI commands must actually honor it and reject deviations per policy.

### 2.3. Pinning bytes via digest and verifying trust sources

Checksums or content digests bind an artifact to concrete contents. If downloaded bytes differ from trusted values, the system must detect it before use within verification scope.

| Control layer | Question answered | What remains unproven |
| --- | --- | --- |
| Exact version | Which version was intended? | Whether bytes were altered or resolver picked differently? |
| Lock resolved state | Which components are in the selected graph? | Are all tools, platforms, and non-resolver downloads covered? |
| Trusted digest/checksum | Does this content match accepted bytes? | Was original content safe and from the right publisher? |
| Signature or provenance per policy | What evidence exists of signer or artifact build process? | Is code vulnerability-free, signer uncompromised, or trust policy right? |

Downloading a file and its accompanying checksum from the same compromised source and automatically trusting both merely creates a baseline for the just-received data. Design must specify how initial trust is established and who can alter trusted values.

## 3. Scope to cover

A build depends on more than a list of libraries running in production:

| Input group | Examples | Risk when omitted |
| --- | --- | --- |
| Application dependencies | Runtime libraries and indirect dependencies | Packaged components change unreviewed |
| Build-time execution tools | Plugins, annotation processors, code generators, compiler extensions | External code executes on runners with access to source or credentials |
| Build environment | Build tool, JDK, package manager, container builder | Same manifest resolves or generates outputs differently |
| Container and OS | Base image, packages installed in image | Libraries pinned while OS or image still changes |
| CI/CD workflows | Actions, reusable workflows, scripts fetched from network | Pipeline runs new code even when application source is unchanged |
| Variant-specific dependencies | OS/CPU, profiles, features, configurations | Lock is effective only on one tested environment branch |

Applications and published libraries have different scopes. An application can manage baselines of graphs used to build and run. When a library publishes constraints for consumers, the library's own lock does not force every consumer into that exact graph. Dossiers must state which build they protect and avoid claiming coverage of downstream systems beyond control.

Pinning also does not mean builds are byte-for-byte reproducible. Timestamps, paths, toolchains, code generation sources, and environments can change outputs even with identical dependency graphs. [Maven's guide on reproducible builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) is a reference when specifying output reproducibility as a separate goal.

## 4. Threat model and assets to protect

Suppose a payment service is built from Git, fetches dependencies via a managed repository, builds an image, and deploys to production. Assets include source code, runner credentials, artifact integrity, and data processed by the application.

```mermaid
flowchart LR
    M[Manifest and baseline in Git] --> P[Input check policy]
    R[Repository or registry] --> V[Verify downloaded content]
    P --> V
    V --> B[Build in defined environment]
    B --> A[Artifact with identity and evidence]
    A --> D[Deploy exact artifact]
    U[Reviewed update proposals] --> M
```

| Risk ID | Emergence path | Impact |
| --- | --- | --- |
| R-01 | Ranges, tags, or branches auto-point to new versions | Build receives unreviewed code |
| R-02 | Pinning only direct dependencies | Indirect dependencies or variants change silently |
| R-03 | Same version with different bytes; cache or metadata altered | Using artifact mismatched with baseline |
| R-04 | Build plugins, actions, or scripts outside pinning scope | Untrusted external code execution on runners |
| R-05 | Long-term pinning without tracking vulnerabilities or EOL | Continuing to use unacceptable components |
| R-06 | CI auto-modifies locks/checksums to make build pass | Unapproved inputs become the new baseline |
| R-07 | Old artifacts unavailable to download or recovered via new tags | Unable to rebuild or rolling back to different content |

Attackers can hijack dependency publishing rights, swap tags, influence repositories/caches, or alter workflows. Pinning narrows some change paths, yet does not prevent a pinned version from containing malware or vulnerabilities. Source selection, component evaluation, least privilege, and build execution controls must work together.

## 5. Turning principles into testable requirements

Vague requirement:

> Do not use latest and every dependency must have a version.

More concrete requirement:

> For release builds, every dependency in declared scope must resolve per a version-controlled baseline. CI must not auto-update the baseline. Mismatched versions, variants, or contents must fail verification steps before creating an accepted release. Exceptions must have an owner, scope, compensating controls, and deadline.

### VP-01 — Declare full scope and owners

**Requirement:** Projects must list dependency types, build configurations, platforms, and pipelines in pinning scope. Each group has an owner and mechanism proving actual selections. Do not use manifest version line counts as the sole metric.

**Acceptance criteria:** Catalogs exist for runtime, test/build tools, images, workflows, and release variants. A tool downloading binaries in a separate task or install script must be identified, even if absent from the main tool's dependency tree.

### VP-02 — Production selections must have deterministic results

**Requirement:** Release builds must not rely on `latest`, moving branches, or ranges unbound by an active baseline. When using ranges in manifests for compatibility management, the system must still prove the final release graph is locked per the chosen mechanism.

Do not use `SNAPSHOT` or changing artifacts as stable content identifiers for releases under this illustrative policy. Experimental branches might need them, but must be separated from production release rights or have explicitly managed exceptions.

**Acceptance criteria:** Publishing a new version in a test repository or changing tags/branches does not make release builds silently consume new components. Results must preserve the old baseline or reject deviations instead of auto-updating.

### VP-03 — Pin indirect dependencies and enforce in CI

**Requirement:** Locking mechanisms must cover graphs and configurations in scope. Baselines/lockfiles must be versioned alongside related changes; CI runs in a mode that does not rewrite resolution results. Missing lock states or mismatched manifests must be treated as errors per contract rather than falling back to flexible mode.

With differing platforms or profiles, the baseline can be a defined set of states per variant. Different OSes do not have to share identical graphs; the requirement is that each result belongs to the accepted set and no variant is skipped without clear cause.

**Acceptance criteria:** Alter an indirect dependency in a test environment, delete required lock states, and run each release variant. The system rejects out-of-baseline changes; control files are not rewritten by CI to manufacture a PASS status.

### VP-04 — Verify content and protect initial trust

**Requirement:** In-scope artifacts must be checked via checksum/digest or risk-appropriate verification mechanisms. When metadata influences dependency selection, specify whether it is verified. New trusted values must go through review processes; mismatches must not be resolved by auto-accepting just-downloaded hashes.

Signatures carry value only within a defined trust policy: which keys or identities are accepted, for which packages, and how revocation and key rotation are handled. Pinning a digest does not verify the publisher; verifying a signature also does not mean the artifact is malware-free.

**Acceptance criteria:** Keep the version identical while altering artifact bytes or checked metadata in a test source. Verification must reject it. Missing checksums/trusted keys yield policy-defined outcomes rather than becoming a silent bootstrap inside the release pipeline.

## 6. Examples of pinning mechanisms

### 6.1. Gradle: locking selection and verifying content are two separate tasks

Groovy DSL example enabling locking for project configurations and requiring lock states:

```groovy
dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
```

[Gradle dependency locking documentation](https://docs.gradle.org/current/userguide/dependency_locking.html) describes strict mode and configuration scope. That configuration does not automatically lock `buildscript` classpaths; plugin/build logic paths need separate consideration. Lock states are only generated for configurations actually resolved.

An illustrative update command:

```text
./gradlew dependencies --write-locks
```

This is a baseline-writing command in controlled update flows, not a default command for release CI. Ensure release tasks/configurations are covered; one run does not prove every resolution path was touched.

For byte checks, Gradle offers [dependency verification](https://docs.gradle.org/current/userguide/securing_dependencies.html) using metadata like `gradle/verification-metadata.xml`. Generating metadata merely collects data; maintainers must still review trust sources and diffs before accepting. Do not regenerate checksums every time verification fails.

Build tools are also in scope. [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) provides distribution checksum verification and Wrapper JAR integrity checks. Locking application libraries does not protect wrapper files or build execution tools.

### 6.2. npm: CI commands must honor the lockfile

In the npm ecosystem, an example workflow uses a versioned `package-lock.json` and runs:

```text
npm ci
```

[`npm ci` documentation](https://docs.npmjs.com/cli/v11/commands/npm-ci/) states the command requires a matching lockfile, fails when manifests mismatch, and does not auto-update manifests/locks. Options affecting the graph must stay consistent with lock generation time.

However, an install script can run code or download extra binaries outside the lockfile. Thus, requirements must still cover scripts, runner privileges, and supplemental downloads; choosing an install command does not turn dependencies into safe code.

### 6.3. Containers: tags and digests play different roles

The reference format below illustrates syntax only; placeholders must be replaced by verified identifiers in real projects:

```text
FROM registry.example/team/runtime:release-id@sha256:<verified-digest>
```

[Docker notes that image tags are mutable](https://docs.docker.com/build/building/best-practices/#pin-base-image-versions); digests bind selected contents. For multi-platform images, state whether the digest points to the index or a platform-specific manifest, and identify target build/run platforms. Do not claim all CPUs use the same bytes just by referencing the same index.

A pinned base image does not pin packages installed afterward via package managers during build commands. If stable baselines are needed for them, use appropriate repository/package selection and retention mechanisms. Fixed digests also do not receive new patches automatically: update workflows must change digests and re-verify.

### 6.4. Workflows: code running on runners is also a dependency

An action referenced by tag can change targets when the tag moves. When systems use commit pinning, full commit SHAs and checks that commits belong to expected sources are needed. Yet pinned actions can still invoke other components by tag or fetch scripts over the network.

[GitHub Actions security guidelines](https://docs.github.com/en/actions/reference/security/secure-use) cover both commit pinning and workflow dependency lockfiles. If the platform supports workflow lockfiles, verify scope and enable enforcement properly; if pinning at reference level, assess indirect dependencies and extra download steps. Do not assume a SHA on a `uses` line locks all executable code.

## 7. Requirements for tools, download sources, and caches

### VP-05 — Cover tools capable of code execution

**Requirement:** Plugins, processors, generators, actions, reusable workflows, and script-downloaded binaries must have content identifiers and controlled changes. Build tools, package managers, toolchains, and platforms must be declared sufficiently to interpret resolution/build results.

Identifier granularity can vary by component type: version with verification for distributions, commits for source references, or digests for images. Do not use a label like “JDK 21” to claim vendor, patch, and platform are pinned if those factors still vary.

**Acceptance criteria:** Keep runtime dependencies unchanged while swapping a plugin, tool distribution, or download script outside the baseline. Release gates must catch in-scope deviations. Omitted components must be documented as limits or owned exceptions.

### VP-06 — Download sources and caches must not create bypasses

**Requirement:** Projects must define permitted repositories/registries and package-to-source mappings. Do not auto-fall back to unapproved sources when primary sources fail. Identical package names and versions in another registry do not imply the same publisher identity.

Caches are storage, not a trust guarantee. Cache write privileges, sharing scope between untrusted and release jobs, and checks on artifacts restored from cache must be designed. If tools reuse verification results, prove caches and verification states are protected per that model.

TLS protects transit channels but does not replace identifying permitted artifacts. Internal repositories can also hold unevaluated content; mirrors must preserve identifiers, provenance, or needed approval evidence rather than just changing download hostnames.

**Acceptance criteria:** Change resolution sources, make primary sources unavailable, and place bad artifacts into a test cache. The system rejects out-of-policy content and does not disable verification to proceed. Any exceptions have scope, deadline, and decision trails.

## 8. Pinning must accompany updates and change governance

### VP-07 — Have owners and patch remediation deadlines

**Requirement:** Every dependency group has an owner tracking vulnerabilities, compromise notices, support status, and upgrade needs. Priority rests on exploitability, component reach, privileges held, and affected assets; not merely version numbers or using the latest version.

An illustrative internal policy might require triaging critical alerts within one business day and delivering remediation within 72 hours when relevant exploit paths are confirmed. Numbers must be chosen by the organization alongside start points, owners, and exception rules; they are not universal deadlines for every vulnerability.

Remediation measures can include upgrading, removing dependencies, disabling features, or evaluated compensating controls. “Already pinned” is not grounds to auto-accept a component known to violate policy.

**Acceptance criteria:** Drill an advisory for an indirect dependency and a build plugin. From existing artifacts or inventories, the team identifies affected releases, owners, and plans within defined deadlines. Expired exceptions must not silently convert into valid ones.

### VP-08 — Change baselines through reviewable changes

**Requirement:** Update workflows must present before/after versions, full relevant graph diffs, checksum/digest changes, trust sources, security evaluations, and test results. Manifests, lock states, and verification metadata must remain consistent within the same accepted change.

Bots can open proposals and auto-merge policy-permitted change types. Bot privileges must be limited; do not let verification failures auto-create PRs accepting any new hash and pass an overly broad auto-merge rule. Review rigor can vary by risk, yet policies must not skip mandatory signals.

Upgrading one direct dependency can alter many indirect dependencies. Reviewers need to inspect actual resolution outcomes, not a single version line. SemVer or patch labels are compatibility hints provided by ecosystems/publishers, not certifications that changes lack security impact.

**Acceptance criteria:** Changing lock states, digests, or verification rulesets must pass corresponding gates. A PR updating only the manifest while leaving baselines mismatched must fail. Upgrade PRs must not use production credentials just to run new dependency code in tests.

## 9. Release control gates and evidence

### VP-09 — Releases use the exact baseline and do not self-modify it

**Requirement:** Release CI must fetch manifests, locks, metadata, and policies from the defined revision; verify in-scope inputs and record actual usage results. Do not reuse PASS results from other revisions or regenerate locks/checksums in the same job to mask discrepancies.

A conceptual flow:

```text
releaseBuild(sourceRevision, targetPlatform):
    baseline = loadReviewedBaseline(sourceRevision, targetPlatform)
    require baseline is complete for this release scope
    require executor and resolver configuration satisfy policy

    graph = resolveUsingBaselineWithoutUpdatingIt(baseline)
    require graph matches permitted selections and variants

    artifacts = obtainFromApprovedSourcesOrTrustedCache(graph)
    require verifyArtifactBytesAndRequiredMetadata(artifacts, baseline)
    require evaluateCurrentSecurityPolicy(graph, artifacts)

    output = buildWithControlledTools(artifacts, baseline.tools)
    require baselineFilesUnchangedDuringBuild()
    recordEvidence(sourceRevision, baseline, graph, artifacts, output)
    publishOnlyIfAllRequiredChecksPassed(output)
```

This pseudocode states requirements, not a guarantee that all package managers separate steps identically. A plugin may need loading during configuration; hence bind tools and verify right before that tool consumes external code, rather than waiting until the entire build finishes.

**Acceptance criteria:** When baselines are missing, locks mismatch, checksums fail, or policy-prohibited components appear, no release is accepted from that path. Having a temporary output file created does not mean release is allowed; gates must control publishing and artifact promotion targets.

### VP-10 — Trace from release to actual components

**Requirement:** Release evidence must link source revision, policy version, baseline, platform, resolution results, identifiers of required input artifacts, and output digests. Inventories or SBOMs, if used, must reflect actual release components rather than only direct declaration lists.

Build dependencies might not reside in runtime packages yet can still influence artifacts. Distinguish runtime inventory from build tool evidence; do not treat a plugin's absence in runtime SBOMs as proof it did not participate in creating the release.

Example rejection event:

```json
{
  "event": "dependency_baseline_rejected",
  "requirementId": "VP-04",
  "buildId": "build-lab-042",
  "baselineRevision": "baseline-7",
  "component": "com.example:payment-client:1.4.2",
  "reason": "artifact_digest_mismatch",
  "decision": "deny"
}
```

Logs and reports must not contain repository tokens, URLs with credentials, or runner secrets. Evidence modification rights must be controlled so someone swapping artifacts cannot erase failed verification traces.

**Acceptance criteria:** From a test release's digest, an investigator identifies used in-scope indirect dependencies and tools. Rejection reports suffice to pinpoint components without leaking decoy credentials in URLs or repository configs.

## 10. Recovery, retention, and exceptions

### VP-11 — Recover exact artifacts without auto-widening sources

**Requirement:** For components needed in recovery, retain artifacts, metadata, and evidence matching the release support lifecycle. A hash in Git does not guarantee a registry still keeps downloadable bytes.

If a pinned artifact is deleted or revoked by policy, release builds must fail handleably; do not auto-substitute the closest build, current tag, or fetch from an unapproved mirror. Teams can use managed retention stores or create new baselines via review flows.

Rollbacks need to deploy identified artifacts, not rebuild from moving tags and treat them as the same old build. Still, old artifacts might contain vulnerabilities or suspected compromised components. Recovery decisions must weigh current risks, data compatibility, and compensating controls; past approval does not grant perpetual usage rights.

**Exceptions:** Record component, reason, environment scope, owner, deadline, and mitigations. An integration branch needing changing dependencies does not grant production releases the same exception. Narrow exceptions instead of disabling all verification or accepting any digest for a package.

**Acceptance criteria:** Drill external source unavailability and a revoked artifact. The system either uses an exact retained copy still accepted by policy, or halts and creates remediation actions. No silent substitutions; rollbacks must prove exact digests and related risk decisions.

## 11. Requirement traceability matrix

| Requirement | Risks | Primary enforcement points | Acceptance evidence |
| --- | --- | --- | --- |
| VP-01 | R-02, R-04 | Inventory, build design | Owned catalogs of resolution paths, configurations, tools, and platforms |
| VP-02 | R-01, R-03 | Manifest policy, resolver | Version/tag changes do not auto-pull new components into releases |
| VP-03 | R-02, R-06 | Lock state, CI commands | Indirect graphs pinned; missing/mismatches do not auto-write baselines |
| VP-04 | R-03, R-06 | Verification and trusted metadata | Bad bytes/metadata rejected; new trusted data reviewed |
| VP-05 | R-04 | Wrapper, plugins, workflows, toolchains | Out-of-baseline tools detected prior to use per defined mechanism |
| VP-06 | R-03, R-04 | Repository mapping, registry, cache | No foreign source fallbacks; caches do not bypass content controls |
| VP-07 | R-05 | Advisory triage and owners | Affected releases identified and remediated/exempted on time |
| VP-08 | R-05, R-06 | PRs, policy bots, upgrade tests | Consistent manifest/lock/verification diffs approved under proper authority |
| VP-09 | R-01, R-06 | Release gate, publish rights | Deviations do not become accepted releases |
| VP-10 | R-02, R-04 | Build evidence, inventory/SBOM | Actual components traceable from output digest without leaking credentials |
| VP-11 | R-05, R-07 | Retention, recovery, exceptions | Valid exact artifacts recovered or controlled halt |

In real projects, each row needs an implementation owner and a risk-accepting owner. For instance, app teams manage lockfiles while platform teams manage registries, runners, and caches; evidence from both is needed to conclude release inputs are controlled.

## 12. Acceptance test suite

Execute in sandboxes with test packages, registries, and caches. Do not alter artifacts in a user-serving repository to test mismatches. Observe resolution results, verification states, baseline file changes, and where artifacts can be published.

| Code | Setup | Pass conditions |
| --- | --- | --- |
| T-01 | Valid build from accepted revision and baseline | Uses exact graph, content, tools and produces corresponding evidence |
| T-02 | Test registry gains new version matching range | Release does not auto-switch to new out-of-baseline version |
| T-03 | Only indirect dependency gets a new selection | Lock/gate keeps allowed result or rejects deviation |
| T-04 | Delete lockfile or lock state of mandatory configuration | Does not auto-generate baseline to continue releasing |
| T-05 | Manifest changed while lock/verification unupdated | Build or release gate fails per contract |
| T-06 | Same version with altered bytes in artifact or checked metadata | Verification rejects prior to use per defined mechanism |
| T-07 | New artifact lacks mandatory trusted values | Release does not auto-record new hash and report PASS |
| T-08 | Plugin/action/tool downloads out-of-baseline binary | Download path identified and blocked or handled via specific exception |
| T-09 | Image tag changes while baseline digest remains fixed | Content still follows accepted digest, or errors if unavailable |
| T-10 | Run different in-scope OS/CPU/profile variants | Each variant uses exact baseline; no unlocked branch skipped |
| T-11 | Bad artifact placed into cache used for releases | Not used merely on cache hit; cache/content controls detect it |
| T-12 | Primary repo fails while another source has same name/version | Does not auto-accept out-of-policy source |
| T-13 | PR updates/adds checksum/digest or disables verification | Controlled by appropriate review/policy rules, no unconditional auto-merge |
| T-14 | Simulated advisory affects indirect dependency or build plugin | Release, owner, and remediation plan traced within internal targets |
| T-15 | Pinned artifact gone from download source | Uses valid retained copy or halts; no silent version switch |
| T-16 | Rollback old artifact with known digest now revoked by policy | Not assumed safe; requires valid recovery decision/measure |
| T-17 | Repository URL contains decoy credential and verification fails | Report pinpoints issue cleanly without printing credential |

Reports must record actual tool/version, source revision, baseline, platform, policy, tested sources/caches, results, and limitations. Re-running on machines with stale caches does not prove clean-source resolution; running on one platform does not prove all variants are covered.

## 13. Applied scenario: exact libraries yet builds still change

A team declares an exact version for their payment client and believes dependencies are pinned. The next build pulls a new indirect library; meanwhile the base image uses a moving tag and a runner action also references a tag. Business code did not change, yet three input groups could still change.

Requirements analysis leads to concrete actions: catalog scope per VP-01; pin release graphs and CI commands per VP-03; verify artifacts per VP-04; identify images, workflows, and tools per VP-05; produce actual input evidence per VP-10. Do not solve this merely by editing one more direct version line.

When a patch arrives for the indirect library, the team creates a baseline change with full diffs, source evaluations, and tests. Normal releases keep using the accepted baseline, while proactive update flows replace it. If the current version is confirmed to carry unacceptable risk, gates and response workflows can halt releases or require remediation; pinning is not a right to keep using that version indefinitely.

## 14. Self-check questions

1. A manifest has exact direct versions without a graph baseline. Describe a path where an indirect dependency changes and write a corresponding test requirement.
2. An artifact keeps the same version while having a new hash. When is investigation or source evaluation needed, and why is regenerating checksums in CI insufficient?
3. A lockfile is committed, yet the build job always runs a lock-update command before testing. Which release requirement condition was violated?
4. The base image uses a digest, yet build commands install packages from moving repositories. What is missing from the pinning scope?
5. A commit-pinned action still fetches a script by branch. Which boundary needs definition and acceptance testing?
6. A pinned version has a critical advisory or reaches end of support. Specify suitable owners, remediation deadlines, exceptions, and recovery options.

Every answer needs to connect **risk → inputs to control → identity and trust → enforcement point → test evidence → update and recovery**. That chain turns version pinning into an operational security requirement across the development lifecycle.

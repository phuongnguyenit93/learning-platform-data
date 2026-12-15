# Dependency Snapshot: Locking In Dependency Evidence for Every Release

## 1. What Is a Dependency Snapshot?

In **Release assurance**, an organization must prove that a release satisfies security requirements based on the **exact components packaged into the artifact and actually deployed**. Scanning source code for vulnerabilities or reading a dependency list at test time is insufficient if a subsequent build can select different versions, pull packages from another source, or introduce new components.

A **dependency snapshot** is a point-in-time record of the dependencies and dependency relationships of **a specific release unit**. The snapshot must identify components, versions, origins, and—where possible—immutable content identifiers (digests), while linking to the corresponding source revision, build, artifact, and verification evidence.

For example, source code declares the library `auth-client:2.x`, yet in build A the system resolves it to `2.4.1`, while in build B it resolves to `2.5.0`. If only the `2.x` declaration is saved, the assurance team cannot be certain which version reached production. Each build/release snapshot must capture the **actual resolved version** and bind it to the deployed artifact.

In the **SECURITY_SECURITY_ASSURANCE** service, a dependency snapshot is a form of evidence in the *requirements → security control → build/release → verification → operations → audit* chain. It helps answer:

- Which releases currently contain a component with a newly disclosed vulnerability?
- Did a patch remove the exploitable dependency from the **running artifact**, or only from the declaration file?
- Why did two releases from the same source revision produce different sets of libraries?
- Which versions, packages, or repository sources changed between release A and release B?
- When an incident occurs, can we prove **what the system was running at that time** and who authorized deployment?

### 1.1. How a Snapshot Differs from Related Artifacts

| Document/Data | What It Contains | Limitations When Used Alone |
| --- | --- | --- |
| Manifest such as `pom.xml`, `package.json` | Declared dependency intent, version constraints, and plugins | Does not necessarily show transitive dependencies or resolved versions |
| Lockfile such as `package-lock.json` or `gradle.lockfile` | Resolved versions within the supported tool/ecosystem context | May omit OS packages, containers, dynamic plugins, or runtime-loaded components |
| Dependency tree | Direct and transitive relationships seen by the dependency resolver | Depends on modules, scopes, profiles, platforms, and tool state |
| SBOM (Software Bill of Materials) | Software component inventory, identifiers, relationships, and metadata in standard formats like CycloneDX/SPDX | Quality depends on the generator tool and scope; does not by itself prove every component was deployed |
| Artifact digest | Content-based identifier of a file, container image, or release object | Proves a specific artifact, yet the digest alone does not describe internal libraries |
| Provenance/build attestation | Source code, builder/environment, build steps, subject artifact, and declared/verified metadata | Requires verifying the signer, trust rules, and relationship to the artifact |
| **Dependency snapshot** | **Evidence package binding dependency resolution/SBOM to the release, artifact, timestamp, and assurance outcomes** | Requires synchronized processes, completeness checks, and trustworthy storage |

A dependency snapshot can **use an SBOM as core data**, but a snapshot for release assurance must also include **release identity, artifact identity, generator source, timestamp, policy gate outcomes, and deployment linkage**.

## 2. Objectives and Boundaries of a Dependency Snapshot

A trustworthy snapshot must satisfy six objectives:

1. **Right subject:** the dependency set belongs to a specific artifact or set of artifacts of a release, not the general state of a repository.
2. **Exact versions:** records the actual resolved versions, including direct, transitive, and other critical package layers.
3. **Sufficient identifiers:** uses stable package identifiers; adds checksums/digests and download origins where possible to detect content substitution under the same name/version.
4. **Origin linkage:** identifies commit, pipeline run, build configuration, tool version, environment, artifact, and release actor/process.
5. **Assurance state:** stores risk check outcomes, policies, exceptions, approvals, and known limitations at release time.
6. **Re-queryability:** when a new CVE emerges or during a historical audit, affected releases can be found without depending on the branch's latest state.

### 2.1. Build, Release, and Runtime Snapshots Are Not the Same Thing

A **build snapshot** describes dependencies resolved or collected during a specific build. A **release snapshot** binds that information to an artifact approved for release. **Runtime/deployment observation** records the image/artifact and components actually present or loaded in the execution environment.

These three perspectives can diverge because:

- The runtime container has OS packages or native libraries unrecognized by the application build process.
- `dev`, `test`, and `runtime` profiles differ; some libraries exist only during packaging.
- The application loads plugins, drivers, scripts, or dynamic dependencies post-deployment.
- An image tag can be repointed to another digest unless pinned by digest.
- An artifact may run across multiple regions or CPU architectures with different base images.

Therefore, declare the snapshot's **coverage scope**. If runtime dependencies are not scanned, the report must not claim full knowledge of all running components.

### 2.2. Unit of Snapshot Management

The recommended management unit is **one snapshot per immutable artifact within a build/release context**, or a manifest set linked to individually identified artifacts.

For example, a release comprising:

- Backend container image: `sha256:...`
- Frontend static bundle: separate digest
- Released migration artifact or script: separate checksum
- Deployed Helm chart/IaC module: separate version and digest/reference

The overall release must point to **each individual artifact**. A single backend snapshot is insufficient to conclude the whole system is safe if the frontend, base image, or migration has independent dependencies.

## 3. Components and Metadata to Capture

A minimal record model:

| Group | Suggested Fields | Assurance Purpose |
| --- | --- | --- |
| Snapshot identity | `snapshot_id`, `schema_version`, `generated_at` | Traceability and accurate schema parsing |
| Release | `release_id`, version, target environment, release candidate | Identifies the release target |
| Source | Repository, `commit_sha`, reference branch/tag, submodule commits | Verifies the source code used |
| Build | `build_id`, pipeline run, tool version, build profile, OS/architecture | Identifies dependency resolution context |
| Artifact | Name, type, `artifact_digest`, registry URI | Binds snapshot to actual bytes |
| Component | Name, ecosystem, version, PURL, checksum/digest if available | Matches advisories and supply-chain sources |
| Relationships | Parent/child dependencies, dependency paths, runtime/build/test scope | Clarifies introduction paths and impact |
| Dependency source | Registry/repository, download origin, lockfile or resolver output | Investigates package substitution and provenance |
| Check results | SBOM completeness, vulnerability/license/policy scans, timestamp and analyzer DB version | Proves what the gate ran against |
| Approvals/exceptions | Policy verdict, approver, exception ID, expiration date | Governs release decisions |
| Deployment | Deployment ID, timestamp, observed image/artifact digest | Proves what components were actually released |
| Integrity | Snapshot hash, signature or attestation, storage ref | Detects post-approval tampering |

**Package URL (PURL)** helps identify packages by ecosystem, such as `pkg:maven/org.example/payment-client@2.4.1`. However, PURL is primarily a logical identifier; it does not automatically prove bytes from two sources are identical. Digests, provenance, and download origins are used when actual content comparison is needed.

Package names can collide, change, or lack normalization. Retain **native tool identifiers**, PURL where supported, and a stable internal key; do not infer “same library” solely by matching display names.

### 3.1. Dependency Graph Instead of a Flat List

**Direct** dependencies are declared by the project; **transitive** dependencies are pulled in by other packages. A flat list aids search, while a **relationship graph** reveals why a package is present and its usage paths.

```mermaid
flowchart TD
    R["Release artifact A, fixed digest"]
    R --> App["Application payment-service"]
    App --> D1["payment-client 2.4.1<br/>direct"]
    App --> D2["audit-sdk 1.8.0<br/>direct"]
    D1 --> T1["http-core 5.2.0<br/>transitive"]
    D2 --> T1
    R --> Base["Container base image, fixed digest"]
    Base --> OS["OS packages and native libraries"]
```

A transitive package may be reached via multiple paths; avoid double-counting it as multiple components in unique-identifier totals, yet preserve **each relationship edge** when analyzing blast radius.

### 3.2. Dependency Categories to Evaluate

- **Application:** Maven/Gradle, npm, PyPI, NuGet, Go modules, plugin packages.
- **OS and native:** apt/rpm/apk packages, shared libraries, JVM/Node/Python runtimes, base images.
- **Build and delivery:** plugins, compilers, build actions, fetched scripts, image builders, IaC modules.
- **Dynamic runtime:** drivers, plugins, runtime-loaded libraries, sidecars, and monitoring agents.
- **External services:** APIs/SaaS and network dependencies are **service dependencies**, not necessarily packages in an SBOM. Manage them separately via inventory/contract/interface evidence.

**Scope** needs consistent definitions. A `test`-only dependency should not by default be interpreted as code running in production; however, a build tool can still pose a supply-chain risk even if absent from the final artifact.

## 4. Data Sources and Reliability

No single command guarantees finding every dependency. Choose multiple sources suited to your architecture:

| Source | Strengths | Limitations / Additional Checks Needed |
| --- | --- | --- |
| Manifest and dependency lockfile | Captures intent, constraints, and resolved versions within managed scope | Verify the lockfile is actually enforced in builds and kept consistent |
| Build tool dependency graph | Reflects resolver output per profile, module, and platform | Can miss components outside the resolver or at runtime |
| Source/build-generated SBOM | Standardizes identifiers and graph | Must know generator tool, mode, time, and generation scope |
| Artifact-scanned SBOM/image scanner | Inspects real packages inside image/bundle, including OS packages | May miss vendored code, packed files, runtime downloads, or stripped metadata |
| Registry metadata and checksums | Traces packages and byte identifiers | Registries/tags can be mutable; verify origin and signatures/provenance if available |
| CI/CD provenance | Binds commit, builder, parameters, and artifact output | Must verify attestation issuer and claims |
| Runtime discovery | Compares actual deployment, sidecars/plugins, and drift | Runtime snapshots can shift and miss transient dynamic loads |

**Cross-check at least two viewpoints when risk warrants it**, such as a build-time SBOM against an artifact image scan, or manifests/lockfiles against the resolved dependency graph. A discrepancy is not automatically tampering: it may stem from OS packages, shaded JARs, build caches, plugins, architecture differences, or mismatched artifact versions.

When coverage gaps are found, record **`completeness_status`** and the reason, rather than silently treating “not observed” as “not present”.

## 5. When Should the Snapshot Be Captured?

The most critical moment is **after dependencies are resolved and the final artifact is built, before deciding to promote/release**. The workflow should lock both the build process outputs and artifact-derived evidence.

```mermaid
flowchart TD
    A["Commit and build config identified"] --> B["Lock dependency sources and resolve versions"]
    B --> C["Build and test artifact"]
    C --> D["Generate dependency graph and SBOM"]
    C --> E["Record artifact digest"]
    D --> F["Reconcile SBOM with artifact and lockfile"]
    E --> F
    F --> G["Scan vulnerabilities, policies, licenses, and provenance"]
    G --> H{"Gate and approvals passed?"}
    H -->|"No"| I["Block, remediate, or authorized exception"]
    I --> G
    H -->|"Yes"| J["Lock snapshot and sign/attach attestation"]
    J --> K["Promote exact artifact digest"]
    K --> L["Verify deployed digest and archive release evidence"]
    L --> M["Monitor new CVEs, drift, and runtime changes"]
```

### 5.1. Why Not Capture Only Before the Build?

Declaration files read from the repository can differ from the final output because:

- Constraints allow version updates during the build.
- Transitive dependencies are chosen by resolver rules or alternate repositories.
- Profile/architecture-specific builds pull packages absent in the test environment.
- Plugins or scripts download extra content.
- A base image tag changed its digest since the prior build.

Hence, a pre-build snapshot is a **baseline** for comparison, not a substitute for a snapshot bound to the actual output.

### 5.2. Why Must Promotion Preserve the Exact Artifact?

If a `release-candidate` was scanned and then the same source is rebuilt for production, resolved dependencies can change over time or across environments. Best practice is **build once, promote the verified artifact**, checking its digest at every step.

When a rebuild is unavoidable, treat it as a new artifact: generate a new snapshot and re-evaluate accordingly. Never reuse a verdict from another build solely because the version or tag matches.

## 6. Immutable Identifiers, Reproducibility, and Provenance

### 6.1. Hashes and Signatures Answer Different Questions

- **Digest** (e.g., SHA-256) confirms a file/artifact's bytes have not changed between comparisons.
- **Verified signature or attestation** confirms a trusted actor committed to specific content under a trust policy.
- **Provenance** describes how the artifact was formed (source, builder, parameters, input materials, and outputs), but requires verifying evidence of the entity/builder generating the provenance.

An artifact with a SHA-256 digest can still be malicious if the build process was compromised. A valid signature from an untrusted entity likewise does not prove a safe release.

In supply-chain assurance, formats/concepts such as **SLSA provenance**, **in-toto attestations**, **SPDX**, or **CycloneDX** can be used depending on ecosystem and policy. Explicitly record schema versions and generator tools; snapshots should not assume every format carries the same fields.

### 6.2. Reproducible Builds and Dependency Snapshots

**Reproducible builds** aim to yield identical outputs from identical inputs and controlled conditions. A dependency snapshot is a key input/evidence piece, yet **does not guarantee reproducible builds**. Builds also depend on compilers, timestamps, OS, locale, plugins, caches, environment variables, and dynamic inputs.

Helpful practices:

1. Pin dependencies to exact versions/commits; use lockfiles and ecosystem checksum verification.
2. Pin container images by digest; for multi-platform images, distinguish the index/manifest-list digest from the platform-specific image digest deployed.
3. Pin build actions, IaC modules, and plugins with adequate stability; restrict to trusted repositories/registries.
4. Record toolchain, OS/arch, resolver settings, repository URLs, and builder identity.
5. Verify dependency checksums/signatures where supported; block packages from out-of-policy registries.
6. Store build results, dependency graphs, SBOMs, and attestations in controlled storage.

**Operational goal:** be able to explain any dependency change using recorded data, even when byte-for-byte build reproduction is infeasible.

## 7. Practical Workflow with a Java/Maven Project

Consider a Java application built with Maven and packaged as a container image. The process must capture both Java application components and underlying OS libraries in the image.

### 7.1. Collection and Reconciliation Steps

1. Lock `commit_sha` and `build_id`. Verify Maven profiles, modules, and runtime targets.
2. Within the **exact same build context** used for the release artifact, export the resolved dependency tree.
3. Generate an SBOM using a build-team-managed tool; if supported, record both the graph and package identifiers.
4. Build the final artifact and container image; obtain JAR/image digests from the official repository/registry.
5. Scan the image or artifact to detect OS/native packages and reconcile against the source-derived SBOM.
6. Run the policy gate on the artifact-bound dependency set: vulnerabilities, package origins, checksums, licenses, exceptions, and organizational rules.
7. Lock the immutable snapshot, publish alongside the artifact, and verify the digest upon deployment.

Example exporting a dependency tree using a specific version of the Maven Dependency Plugin (**illustrative** command, executed in a Maven project with appropriate plugin/resolution setup):

```bash
mvn -B -ntp \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree \
  -DoutputType=json \
  -DoutputFile=target/dependency-tree.json
```

The dependency tree mainly describes what the Maven resolver sees per project/profile; it does **not** replace a container image SBOM, final JAR inspection, or dynamic runtime downloads. Do not treat that JSON file alone as sufficient release evidence when other dependency layers exist.

For Java, also account for `dependencyManagement`/BOMs, Maven profiles, `runtime`/`provided`/`test` scopes, multi-module setups, shaded/fat JARs, and libraries baked into the base image. With Gradle, you can inspect dependency resolution/lockfiles per configuration, checking each relevant configuration rather than relying on one default graph.

### 7.2. Data-Model-Level Snapshot Example

The JSON below is a **simplified lesson-built model**, not a full CycloneDX/SPDX schema, and **contains no real digests**. Production systems must replace references with computed and verified values:

```json
{
  "snapshot_id": "SNAP-PAY-20261128-017",
  "schema_version": "example-1",
  "release_id": "payment-service-3.8.0",
  "source_revision": "GIT-COMMIT-REF",
  "build_id": "CI-RUN-2048",
  "builder_ref": "TRUSTED-BUILDER-ID",
  "generated_at": "2026-11-28T10:40:00+07:00",
  "artifact": {
    "type": "container-image",
    "registry_ref": "registry.example.invalid/payment-service:3.8.0",
    "digest_ref": "VERIFIED-IMAGE-SHA256-REF",
    "platform": "linux/amd64"
  },
  "sbom": {
    "format": "CycloneDX",
    "version": "1.6",
    "file_ref": "SBOM-CI-RUN-2048",
    "digest_ref": "VERIFIED-SBOM-SHA256-REF"
  },
  "components": [
    {
      "purl": "pkg:maven/org.example/payment-client@2.4.1",
      "version": "2.4.1",
      "scope": "runtime",
      "direct": true,
      "digest_ref": "VERIFIED-PACKAGE-SHA256-REF"
    },
    {
      "purl": "pkg:maven/org.example/http-core@5.2.0",
      "version": "5.2.0",
      "scope": "runtime",
      "direct": false,
      "introduced_by": "pkg:maven/org.example/payment-client@2.4.1",
      "digest_ref": "VERIFIED-PACKAGE-SHA256-REF-2"
    }
  ],
  "verification": {
    "policy_result": "PASS",
    "vulnerability_database_as_of": "2026-11-28T10:30:00+07:00",
    "sbom_artifact_link_checked": true,
    "provenance_ref": "ATTESTATION-CI-RUN-2048"
  },
  "evidence_ref": "RELEASE-EVIDENCE-017"
}
```

The `example.invalid` domain and `*-REF` codes are placeholder data. Real records must use unique internal keys per component and thoroughly record dependency relationships, scopes, download origins, reconciliation outcomes, quality controls, and required signatures/attestations.

### 7.3. How to Verify a Snapshot Matches the Exact Artifact

Reference verification chain:

- CI produces artifact A and computes digest `D_A`.
- The SBOM tool scans/reads artifact A or produces data reliably bound to `D_A`.
- The release pipeline saves snapshot S containing `D_A`, SBOM digest, and provenance ref.
- The gate evaluates S and records a verdict bound to `D_A`, not merely “pipeline green”.
- At deployment, the system reads the running artifact, determines digest `D_DEPLOYED`, and compares it to `D_A`.
- If `D_DEPLOYED ≠ D_A`, investigate before concluding that S's verdict applies to runtime.

For Kubernetes, inspect the actual image digest on the running workload/pod rather than reading only the tag in YAML. In multi-replica/multi-architecture environments, collect digests across all relevant groups.

## 8. Pre-Release Risk Assessment from the Snapshot

A dependency snapshot supports **software supply-chain risk management** without assessing risk by itself. Apply policy based on components, deployment context, and evidence.

| Risk / Question | Signal from Snapshot | Control Action |
| --- | --- | --- |
| Package contains known vulnerability | Package/version/digest matches advisory data, impact rating | Verify applicability and exposure; patch, mitigate, or process exception |
| Substituted dependency | Same coordinates but unexpected checksum change | Inspect repository, provenance, integrity; block if unexplained |
| Typosquatting/dependency confusion | Unfamiliar package name, public origin for internal package, namespace change | Verify allowed origins, ownership, and registry policy |
| Mutable tag/base image | Same image tag but digest changed | Pin by digest; regenerate snapshot/gate for new artifact |
| Unapproved new dependency | Delta adds component or plugin | Review license, origin, maintenance, runtime scope, and necessity |
| Vulnerable transitive dependency | Graph shows indirect introduction path | Identify parent; test upgrade/override path |
| Unmaintained package | Release metadata, support status, or version age | Assess operational risk; plan replacement |
| Missing data/relationships | Missing digest, scope, PURL, or component unlinked to artifact | Flag coverage gap; require supplementary generation or manual review |
| Compromised build tool | Plugin, action, compiler, builder in build inputs | Verify provenance, build isolation, and tool origin |

A scanner result rated “Critical” must be evaluated alongside **exploitability, attack path, runtime scope, and business impact**. An SBOM listing a package does not prove the application invokes the vulnerable code path. Conversely, finding zero CVEs at scan time does not prove absolute safety.

### 8.1. Vulnerability Evidence Is Point-in-Time

CVE databases and exploit intelligence evolve over time. Store:

- `scan_timestamp`, advisory feed source, and database version at assessment time.
- Scanner version, component/snapshot set, and policy configuration.
- Results, confidence/exceptions, and suppression rationale if any.
- Remediation decisions or authorized residual risk approvals.
- Rescan outcomes when new data arrives or the artifact changes.

Consequently, an unchanged snapshot can still surface new risks later. **The snapshot is a locked component record; vulnerability evaluation is a result computed at a specific point in time.** Never overwrite an old snapshot to erase results; create a new analysis record linked to the immutable snapshot.

If using VEX (Vulnerability Exploitability eXchange) or a `not affected` assessment, provide justification applying to the exact artifact, version, code path, and actual runtime, with an accountable owner and assessment date. VEX is not an indefinite “CVE-hiding” mechanism.

## 9. Policy Gate, Exceptions, and Release Decisions

A reference rule set:

| Control / Gate | Example Condition | Response |
| --- | --- | --- |
| Artifact binding | Snapshot/SBOM cannot be bound to the release candidate's digest | **Block** to re-establish artifact identity |
| Integrity and provenance | Critical package comes from an untrusted source or invalid provenance | **Block/investigate** per policy |
| Coverage | Missing OS/native components on a critical production image | Require supplemental SBOM/scan, or authorized risk decision |
| Vulnerability | Vulnerability exceeds permitted risk threshold with no treatment plan | Block release or time-bound exception |
| License/compliance | Unapproved license or legal obligation | Route for appropriate review |
| Release delta | New dependency or changed origin lacks review | Require additional review before promotion |
| Policy exception | Exception exists but wrong scope/expired/insufficient authority | Do not apply exception; enforce corresponding gate |

**Separate three entities:** the snapshot describes components; scans/policies record check outcomes; release approval authorizes deployment within a defined scope. An `APPROVED` decision does not change snapshot contents, and a risk exception does not make a dependency “vulnerability-free”.

If an emergency requires urgent release, the emergency change process may adjust verification steps and authority per policy, while still recording artifact digest, snapshot or coverage gaps, residual risk, mitigations, and post-release actions with owners and deadlines.

## 10. Comparing Snapshots Between Two Releases

Snapshots allow evidence-based detection of **dependency drift**.

Suppose two releases of `payment-service`:

| Component | Release 3.7.9 | Release 3.8.0 | Interpretation |
| --- | --- | --- | --- |
| `payment-client` | `2.4.0` | `2.4.1` | **CHANGED**: direct version upgrade |
| `http-core` | `5.1.8` | `5.2.0` | **CHANGED**: transitive dependency also changed |
| `trace-agent` | Absent | `1.3.0` | **ADDED**: must evaluate permissions/data collection |
| `legacy-logging` | `1.9.0` | Absent | **REMOVED**: verify no longer packaged or dynamically loaded |

Compare by **stable package key, version, scope, digest, and relationships**; a component can share a version number while its content changes. That case must still be flagged as changed when checksums/digests differ.

### 10.1. Example SQL Query for a Normalized Snapshot Table

Suppose `release_dependencies` holds `snapshot_id`, `component_key` (package identifier across versions), `resolved_version`, `artifact_sha256` (package checksum), and `dependency_scope`. Illustrative PostgreSQL query:

```sql
WITH old_snapshot AS (
    SELECT component_key, resolved_version, artifact_sha256, dependency_scope
    FROM release_dependencies
    WHERE snapshot_id = 'SNAP-PAY-3.7.9'
),
new_snapshot AS (
    SELECT component_key, resolved_version, artifact_sha256, dependency_scope
    FROM release_dependencies
    WHERE snapshot_id = 'SNAP-PAY-3.8.0'
),
delta AS (
    SELECT
        COALESCE(o.component_key, n.component_key) AS component_key,
        o.resolved_version AS old_version,
        n.resolved_version AS new_version,
        CASE
            WHEN o.component_key IS NULL THEN 'ADDED'
            WHEN n.component_key IS NULL THEN 'REMOVED'
            WHEN o.resolved_version IS DISTINCT FROM n.resolved_version
              OR o.artifact_sha256 IS DISTINCT FROM n.artifact_sha256
              OR o.dependency_scope IS DISTINCT FROM n.dependency_scope
            THEN 'CHANGED'
            ELSE 'UNCHANGED'
        END AS change_type
    FROM old_snapshot AS o
    FULL OUTER JOIN new_snapshot AS n
      ON o.component_key = n.component_key
)
SELECT component_key, old_version, new_version, change_type
FROM delta
WHERE change_type <> 'UNCHANGED'
ORDER BY component_key;
```

This compares **field values**; to see shifts in dependency paths, also compare the parent/child relationship table. Reusing the same `component_key` across versions must follow PURL/ecosystem normalization rules; if two distinct versions coexist within one release, keys and relationships must represent both rather than overwriting into a single row.

When two releases target different environments/architectures, delta output should surface scope and platform differences. Do not conclude abnormal dependency drift merely from comparing two inherently different targets.

## 11. Tracing Exposure When a New Vulnerability Emerges

Suppose a security advisory confirms an issue in a version range of `http-core`. The assurance team must identify **which releases and deployments may be affected**.

Investigation workflow:

1. Normalize the affected package identity, version/constraint range, repackaging variants, and aliases.
2. Query stored snapshots to locate matching components, including transitive dependencies.
3. Map from snapshots to artifact digests, releases, and deployment inventory; identify which live environments run which digests.
4. Assess applicability against runtime usage, exposure, mitigations, and evidence.
5. Open findings/remediation or incidents by severity; prioritize critical and public-facing systems.
6. After fixing, build a new artifact, create a new snapshot, rerun the security gate, and verify the digest on deployment.
7. Retain evidence that old releases were replaced or isolated; confirm no affected instances remain in target scope.

Scanning only the current code branch easily misses **older versions still running** in production, DR, on-prem, or infrequently updated regions. Deployment inventory paired with per-artifact snapshots closes this gap.

### 11.1. Audit Response Scenario

An auditor asks: “On November 20, did application X use vulnerable package Y?”

The answer must rely on:

- Deployment records identifying the exact artifact digest running on November 20, by environment/region.
- The snapshot/SBOM bound to that digest and its component set.
- The package identification method and affected version range.
- If exploitation risk claims are needed: applicability evaluation in that operational context, logs, and protective controls.
- Post-discovery decisions/actions and remediation evidence.

Never use the latest SBOM to extrapolate backward to the state of an earlier deployed release.

## 12. Retention, Access Control, and Evidence Traceability

A dependency snapshot has audit value only when **preserved alongside the decision process**.

### 12.1. Storage Rules

- Retain original snapshots/SBOMs, checksums, schema versions, tools, and verification statuses.
- Link unambiguously to source revision, builder, artifact digest, gate outcomes, and deployment.
- Strengthen immutability using object versioning, write-once storage, or appropriate edit/delete controls.
- Protect signatures/attestations and verification policies; prevent the same actor from arbitrarily altering records and verification logs.
- Align retention with product lifecycle, audit needs, legal requirements, and legacy-release support windows.
- Support queries by artifact digest, package/PURL, release, service, environment, and timestamp.

An SBOM can expose system architecture, dependencies, versions, and weaknesses; enforce need-to-know access controls, even when contractual obligations require sharing with partners.

### 12.2. Evidence Cannot Prove Trustworthiness If the Source Is Untrusted

For example, a compromised pipeline could emit a forged SBOM claiming no risky components are present. Therefore protect **builder identity, artifact write permissions, dependency origins, attestations, and promotion privileges**. Independent reviews or scans on released artifacts help uncover discrepancies.

Track events such as `SNAPSHOT_CREATED`, `SBOM_VALIDATED`, `POLICY_EVALUATED`, `EXCEPTION_APPROVED`, `ARTIFACT_PROMOTED`, `DEPLOYMENT_VERIFIED`, and `NEW_VULNERABILITY_REASSESSED`. Each event should log actor/builder identity, timestamp, referenced digest, outcome, and evidence ref.

## 13. Release Assurance Dashboards and Metrics

| Metric | Calculation / Meaning | Notes |
| --- | --- | --- |
| Snapshot coverage | Release artifacts with valid snapshot / total artifacts requiring snapshots | Count per artifact, not only per release |
| Artifact binding coverage | Snapshots verified bound to exact digest / total evaluated snapshots | Existing snapshot with wrong digest does not count |
| SBOM completeness | Coverage of app/OS/runtime packages per control criteria | Do not claim 100% without a reliable measurement method |
| Unpinned dependency count | Dependencies/base images/build inputs using uncontrolled mutable refs | Track by source, scope, and risk level |
| Critical/High release exposure | Deployed releases containing dependencies rated high risk | Separate technical finding from exploitability status |
| Unexpected dependency delta | Unexplained or unapproved package/scope/digest changes | Aids detection of supply-chain drift |
| Policy gate pass rate | Artifacts/release candidates passing gate / total evaluated artifacts | Explicitly report exceptions and calculation method |
| Evidence integrity | Share of snapshots, SBOMs, and attestations with verified digests/signatures | Record signer identity and trust policy too |
| Time to identify exposure | Time from relevant advisory to locating all affected releases/deployments | Measures readiness to respond to new vulnerabilities |
| Remediation verification | Share of deployments replaced with cleaner artifacts and digest-verified | Do not count closed tickets alone |

Metrics must record `as_of`, the managed release set, policy coverage, and environment types. A dashboard full of SBOMs lacking linkage to live deployments still cannot answer “which version is the system actually running?”.

## 14. Common Mistakes and How to Prevent Them

**1. Storing only `pom.xml` or manifests.** Declaring version ranges does not guarantee fixed resolution; transitive dependencies can shift. Capture resolved dependencies from the actual build and reconcile with outputs.

**2. Generating SBOMs later from the latest source.** Once a branch advances, the SBOM no longer represents the older artifact. Generate and lock evidence at build time and bind it to the artifact digest.

**3. Using image tags instead of digests.** Tags can be repointed to another image. Verify the manifest/image digest for the exact target architecture at promotion and deployment.

**4. Scanning only application packages.** OS packages, native libraries, base images, and sidecars can be missed. Declare scope, run supplemental scans, and manage coverage gaps.

**5. Omitting package origin and checksum.** Same name/version from different repositories may differ in content. Retain origins and byte identifiers where feasible.

**6. Treating a PASS scan as forever safe.** New vulnerability intelligence emerges post-release. Keep snapshots immutable and re-evaluate upon relevant advisories.

**7. Reusing verdicts after a rebuild.** Same source does not guarantee the same artifact. A rebuild requires a new digest, new snapshot, and new checks.

**8. Ignoring runtime dependencies.** Dynamically loaded plugins or base-image updates may be absent from the initial SBOM. Combine deployment inventory and runtime observation based on risk.

**9. Treating an SBOM as a CVE list.** An SBOM is an inventory; CVEs, VEX, exploitability, impact, and risk decisions form a separate analytical layer.

**10. Deleting old snapshots after upgrades.** This destroys incident investigation and historical audit capability. Enforce retention aligned with lifecycle and organizational obligations.

## 15. Hands-On Exercise

A team releases the Java application `order-api` version `4.2.0`. The pipeline builds at 08:00 and scans the SBOM at 08:30; the dashboard shows “PASS”. At 10:00, the deployment team reruns the build command from the same commit and pushes the image under tag `order-api:4.2.0`. The build does not lock a plugin version, and the base image tag is mutable. No digest was saved from the first scan. The next day, a vulnerability advisory cites a transitive package that the Maven tree on the current branch no longer lists.

**Questions:**

1. Why is the 08:30 “PASS” status insufficient to prove the image deployed at 10:00 is safe?
2. Which data must be collected to determine accurately which release contains the transitive package?
3. How should the workflow be fixed to prevent recurrence?
4. If the package is indeed present in the running image and affected, what evidence must be produced after remediation?

**Suggested Solutions:**

1. There were **two separate builds**, so they could produce two different artifacts; the unpinned plugin and mutable base image create resolution/drift risk. The old verdict was never bound to the deployed image's digest.
2. Retrieve CI runs, commit and build configuration, artifact registry digests, deployment/pod digests, per-artifact SBOMs/scans, Maven dependency graphs, and OS package inventories. If the 10:00 build lacks records, scan the stored or running image directly and note evidence limitations.
3. Pin dependencies and build inputs where possible, generate snapshot/SBOM from the final build actually promoted, record digest and provenance, run the gate on that artifact, promote the **exact digest**, and verify at deploy time. Block silent rebuilds after approval.
4. Open a finding or incident per risk level; verify applicability, decide remediation/mitigation, build a new artifact and snapshot, rerun the gate, record the deployed digest, confirm removal of the affected component, and retain the handling history.

---

**Key Takeaway:** A dependency snapshot is not merely a table listing libraries. It is **per-release evidence** connecting real dependencies to source, build, immutable artifacts, security gates, and deployment environments. When components are locked at the right time and reliably traced, organizations can assess supply-chain risk, respond to new vulnerabilities, and substantiate release decisions across the Security Assurance program.

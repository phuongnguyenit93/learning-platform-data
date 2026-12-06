# Verifying Contents, Dependencies, and Policies Before Publication

> **Chapter:** Release Management
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Establishing release readiness gates for artifacts in Sonatype Nexus Repository: verifying contents, dependency graphs, versions, checksums, SBOMs, license/security policies, staging, promotion, and release evidence.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Identify which components, assets, and dependencies comprise a release candidate.
2. Verify metadata, versions, repositories, checksums, signatures, and provenance before publication.
3. Evaluate dependency graphs, lockfiles, transitive dependencies, SNAPSHOTs, and upstream sources.
4. Enforce security, license, vulnerability, and policy gates.
5. Organize staging repositories, build tagging, approvals, and promotion.
6. Distinguish publish, stage, promote, release, and rollback.
7. Protect release immutability and prevent unauthorized redeployments.
8. Generate release manifests/evidence for traceability from source commit to artifact digest.
9. Design rejection, waiver, cleanup, and recovery procedures after detecting defects.

**Principle:** publish only verified candidates with a clear dependency list and integrity evidence. A successful upload to Nexus does not prove an artifact is eligible for release.

## 2. What Is Release Readiness?

Release readiness is the set of conditions that must be met before an artifact is delivered to broader consumers or production. Nexus manages artifacts and repository flows; CI/CD executes builds/tests; security/license analysis systems assess risk; and release owners decide promotion per policy.

### 2.1. Verification Layers

| Layer | Question to answer | Evidence example |
| --- | --- | --- |
| Identity | Which project/build does the artifact belong to? | Commit, tag, pipeline ID, build ID |
| Content | Are the files, components, manifest, and metadata accurate? | Coordinates, asset list, package manifest |
| Version | Does the version follow release conventions? | Maven GAV, npm semver, Docker tag/digest |
| Dependency | Is the dependency graph locked and approved? | Lockfile, SBOM, dependency report |
| Integrity | Do bytes match checksums/signatures? | SHA-256, signature verification |
| Provenance | Can how it was built be traced? | Build attestation, source, toolchain |
| Security | Are there vulnerabilities/malware/policy violations? | SCA/IQ report, scan status |
| License | Are licenses permitted for distribution/use? | License inventory and approval |
| Quality | Did tests and quality gates pass? | Unit/integration/test reports |
| Publication | Is it in the right repository with verified readback? | Nexus component/asset reference |

Do not use a single scan result to substitute for all layers. For example, SCA does not prove the published file matches the scanned file if the pipeline rebuilds between those two steps; a checksum does not prove licenses are approved.

### 2.2. Release Candidate and Release

- **Candidate:** concrete output from a CI run, not yet broadly published or decided for release.
- **Staging:** an isolated hosted area to assemble candidates and run validation/approval.
- **Promotion:** moving an approved component/build to the next hosted repository or stage.
- **Release:** an accepted version delivered to consumers/production per procedure.
- **Rejected/dropped:** a candidate that failed criteria or was cancelled; reason and evidence must be recorded.

Do not call a snapshot or temporary build a release simply because it resides in a hosted repository.

## 3. Designing Repositories for the Release Lifecycle

### 3.1. Separating Dependency Sources from Publication Targets

Maven example:

```text
maven-public
  group: consumer endpoint combining appropriate proxy + hosted repos

maven-incoming
  hosted: CI uploads candidates

maven-staging
  hosted: candidates assembled for verification

maven-releases
  hosted: approved artifacts

maven-snapshots
  hosted: snapshots for development
```

This is an illustrative model; Nexus Staging/build promotion capabilities and repository layout depend on edition/license, format, and organizational architecture.

### 3.2. Role of Each Repository

| Repository | Who writes? | Who reads? | Purpose |
| --- | --- | --- | --- |
| Proxy | Nexus fetches upstream | Developers/CI via group or directly per policy | Cache external dependencies |
| Group | Usually not a publish target | Authorized consumers | Aggregate read sources |
| Incoming hosted | CI publisher | Release automation/reviewers | Receive uncertified candidates |
| Staging hosted | Authorized release automation | QA/security/release owners | Inspect candidates under controlled scope |
| Release hosted | Promotion/release identity | Consumers/deployments | Distribute approved versions |
| Snapshot hosted | CI snapshot publisher | Developers/tests | Dependencies that are not immutable releases |

Do not allow developers or CI to publish directly into release hosted if the workflow requires approval/promotion.

### 3.3. Groups and Promotion

Consumers can use groups to read dependencies from proxy and hosted repositories. Group membership determines which sources can be resolved; changing members can alter which version gets selected.

Promotion typically moves/publishes components from one hosted repository to another per the staging workflow. Do not simulate promotion by manually downloading and re-uploading files if doing so loses tags, metadata, checksums, or provenance.

### 3.4. Entitlement and Format Support

Nexus Repository Pro/Pro+ includes Staging and Build Promotion per Sonatype entitlements/documentation. Verify edition, license, version, and repository format before designing workflows reliant on staging endpoints. Do not assume Community Edition has the same features or that every format supports identical operations.

## 4. Defining Release Policy Before Building

Release policy must be agreed upon before the pipeline runs. Each condition must have an owner, data source, threshold, and failure handling.

| Policy area | Condition example | Owner |
| --- | --- | --- |
| Branch/tag | Only protected tags may release | SCM/release owner |
| Version | No SNAPSHOTs used for releases | Build/release owner |
| Dependency | No unlocked dependencies or sources outside allowlist | Team lead/AppSec |
| Vulnerability | No unaccepted critical/high vulnerabilities | AppSec |
| License | No prohibited licenses or unhandled obligations | Legal/compliance |
| Integrity | Valid checksums/signatures | Release engineering |
| Test | Unit/integration/security tests pass | Engineering/QA |
| Provenance | Source commit, build ID, toolchain present | CI/platform team |
| Repository | Candidate in incoming/staging; correct release target | Repository owner |
| Approval | Authorized reviewer approves | Release manager |

Policy must clearly specify which outcomes are FAIL, WARN, WAIVER, or NOT APPLICABLE. Never interpret "scan found no issues" as "fully scanned" if the scanner could not process the format/dependencies.

## 5. Verifying Artifact Metadata and Contents

### 5.1. Confirming Coordinates and Assets

For each component, record format-appropriate identifying fields:

| Format | Identification | Contents to inspect |
| --- | --- | --- |
| Maven | groupId, artifactId, version, classifier, extension | POM, JAR/WAR, sources/javadoc, metadata |
| npm | scope/name, version, dist tag | package.json, tarball, integrity, dependency metadata |
| Docker | registry, namespace, image, tag, manifest digest | Manifest, config, layers, platform variants |
| PyPI | project name, version, wheel/sdist | METADATA, wheel tags, dependency declarations |
| NuGet | package ID, version | nuspec, package content, dependency groups |
| Raw | Repository/path, filename, release manifest | File inventory, checksums, owner, provenance |

Do not merely check that a component appears in the Browse UI. Compare the asset list in the candidate against the generated build manifest.

### 5.2. Checking for Unexpected Files

Verify:

- No stray debug/test/internal config files inside the package;
- No `.env`, private keys, tokens, credentials, or sensitive source maps;
- No undeclared dependency archives;
- No out-of-scope executables/scripts;
- No artifacts for the wrong architecture/platform;
- No metadata exposing internal repository URLs or sensitive details unintended for publication;
- Required License/NOTICE/source offers are properly packaged.

Scan candidate archives for secrets after building and before publishing. Do not scan only the source repository, since credentials can be embedded during packaging.

### 5.3. Checking Maven Metadata

For Maven:

- POM has accurate GAV and packaging;
- Parent/BOM versions are locked;
- Dependency scopes and optional dependencies are accurate;
- No SNAPSHOTs or version ranges published to releases if prohibited by policy;
- Sources/javadoc/signatures/checksums meet release requirements;
- POM does not point to unauthorized repositories;
- Classifiers/platform artifacts match the release manifest.

Run `mvn help:effective-pom` in CI if inherited configuration needs review; do not treat the effective POM as sole evidence of the actual resolved dependency graph.

### 5.4. Checking npm Metadata

For npm:

- `name` and `version` match the release namespace/version;
- `dependencies`, `optionalDependencies`, `peerDependencies` are appropriate;
- Lockfile is updated and committed;
- `dist.tarball` points to the right registry/URL after publish;
- `integrity` matches the re-downloaded tarball;
- No development files or secrets packaged;
- The `latest` dist-tag is updated only after approval.

Never use `npm publish` to overwrite an already published version when registry/policy disallows it. Create a new version for any modification.

### 5.5. Checking Docker Images

For container images:

- Image tag has an explicit version;
- Record the immutable manifest digest;
- Base image is pinned by digest per policy;
- No secrets in layers/history;
- Scan OS packages and application dependencies;
- Check SBOM per platform for multi-arch manifests;
- Verify entrypoint, non-root user, ports, and runtime configuration;
- Confirm image labels/source revision/build metadata.

Tags can be moved depending on registry permissions; digests are a far better content identifier for deploy/release evidence.

## 6. Checking Dependencies and Supply Sources

### 6.1. Dependency Graph

Evaluate direct and transitive dependencies:

1. Is there an ecosystem-appropriate lockfile or dependency resolution snapshot?
2. Are there uncontrolled open version ranges?
3. Are there unauthorized SNAPSHOT/dev/alpha/RC dependencies?
4. Are there packages from registries outside the allowlist?
5. Are there internal packages sharing names with public packages?
6. Are there unmaintained or yanked/revoked dependencies?
7. Are there incorrect binary/platform variants?
8. Have dependencies/licenses changed compared to the previous release?

The dependency graph must bind to the exact artifact being released. Results from another branch or an earlier build are insufficient.

### 6.2. Lockfiles and Reproducibility

| Ecosystem | Typical evidence | Checks |
| --- | --- | --- |
| Maven | Effective POM, dependency tree, versions/plugin config | Parent/BOM, ranges, snapshots, repository sources |
| npm | package-lock.json/npm-shrinkwrap.json | Resolved versions, integrity, registry URLs |
| Gradle | Dependency lockfiles, verification metadata | Version locking, dependency verification, repository configuration |
| Python | requirements lock/constraints/lock format | Version/hash pinning, wheel/sdist, index source |
| Docker | Image digest and build metadata | Base image digest, platforms, manifest |

Not every ecosystem uses a single standard lockfile. Identify the toolchain and reproducibility mechanisms adopted by the project.

### 6.3. Source Control

- Developers/CI resolve through approved Nexus groups/proxies;
- Block direct public registry access if policy mandates centralized egress;
- Check source URLs in lockfiles/metadata;
- Detect dependency confusion and namespace collisions;
- Isolate internal/private packages from risky public namespaces;
- Record upstream source and timestamp when a dependency is first fetched;
- Never silently swap a dependency for a same-named package from another registry.

### 6.4. Vetting New Dependencies

When a new dependency appears:

1. Identify owner and intended usage.
2. Inspect project/source, maintainers, and release history.
3. Assess CVEs, malware, typosquatting, and namespace confusion.
4. Assess licenses and obligations.
5. Check integrity/signatures/provenance if provided upstream.
6. Record exception/approval if risk is accepted.

## 7. Security, Vulnerability, and License Gates

### 7.1. SCA and Vulnerabilities

Release policy should distinguish:

- Critical/high vulnerabilities by severity and reachability if tooling supports it;
- Exploitable/known exploited vulnerabilities;
- Components with malware or integrity warnings;
- End-of-life/unsupported components;
- Prohibited licenses or unmet obligations;
- Components lacking sufficient metadata/unrecognized by scanners.

Severity thresholds must follow the organization's risk model. Do not copy thresholds from another project without reviewing context, exposure, exploitability, and runtime usage.

### 7.2. Lifecycle Evaluation

Sonatype Lifecycle can evaluate dependencies/applications at CI stages and return policy results. When integrating:

1. Identify application ID and stage.
2. Submit the exact project/build artifact or dependency data per supported integration.
3. Inspect policy results, violations, components, and versions.
4. Enforce quality gates per approved policy.
5. Store the report/evaluation ID alongside commit/build.
6. Manage waivers with explicit scope, owner, rationale, and expiry.

Lifecycle evaluation is an application-level policy gate. It differs from Repository Firewall, which controls components passing through proxy repositories.

### 7.3. Repository Firewall

Repository Firewall can audit/quarantine new components when clients download through protected proxies. Check before release:

- Were dependencies pulled through protected proxies?
- Are any components quarantined or awaiting review?
- Do waivers apply to the exact component/version/scope and remain unexpired?
- Are there no direct bypass paths to upstream?
- Are previously cached components handled per rollout policy?

Firewall does not replace final candidate scanning; the candidate still requires appropriate dependency/application evaluation.

### 7.4. License Compliance

License review should record:

- License identifier/SPDX where available;
- Relevant direct and transitive dependencies;
- Copyleft/notice/source offer/attribution obligations;
- Approved license exceptions;
- Legal/compliance owner and evidence;
- Binary/source distribution conditions.

Do not conclude compliance solely from package names or SPDX fields if scanners/sources have not confirmed the license.

### 7.5. Waivers and Exceptions

A waiver needs:

- Specific component/version or policy scope;
- Risk rationale and impact;
- Requestor and authorized approver;
- Mitigating controls;
- Expiry date and review owner;
- Supporting evidence.

Do not create permanent waivers merely to make pipelines pass. Whenever versions/components change, re-verify whether the waiver remains valid.

## 8. Integrity, Signatures, Provenance, and SBOMs

### 8.1. Checksums

Checksums identify exact bytes:

```bash
sha256sum target/*.jar
sha256sum release-bundle.tar.gz
```

On Windows runners or other clients, use equivalent hashing tools. Store digests in a release manifest independent of the artifact repository.

A checksum downloaded from the same repository endpoint does not independently prove a trusted publisher if both artifact and checksum could be altered using the same credentials.

### 8.2. Signatures

If the organization requires signing:

- Sign artifacts or release manifests using keys in a signing service/HSM/secure runner;
- Never store private keys in source repositories or images;
- Verify certificate/key trust and revocation policies;
- Bind signatures to exact digests/versions;
- Preserve signature metadata with evidence across promotion;
- Separate signer identity from publisher if required by the threat model.

The fact that Nexus can store signature files does not prove consumer clients actually verify signatures.

### 8.3. SBOMs

An SBOM describes components contained in an artifact/release. SPDX or CycloneDX may be used per policy. An SBOM must bind to:

- Artifact digest or immutable release identity;
- Source commit/build ID;
- Toolchain and generator tool version;
- Dependency graph/versions;
- Platform/architecture if the artifact is multi-platform.

Verify the SBOM covers direct/transitive dependencies and matches the published package. Do not attach an SBOM from another build or rely solely on a source manifest if the build performs dynamic dependency resolution.

### 8.4. Provenance

Provenance traces which source, builder, and process produced an artifact. A sound release record includes source URL/commit, protected tag, pipeline/job ID, builder identity, dependency snapshot, test/scan results, artifact digest, signer, and approval.

Do not confuse CI logs with cryptographic attestations. If signed provenance is required, use organization-approved standards/tooling and verify signatures/identities.

## 9. Versions, Immutability, and Redeploy Policies

### 9.1. Hosted Repository Deployment Policies

Nexus hosted repositories have a deployment policy controlling component redeployment. Per Sonatype documentation, common options include:

| Policy | Behavior | When to use |
| --- | --- | --- |
| Disable redeploy | Clients can deploy a component only once; redeploying the same coordinates is rejected; documented as default | Immutable releases |
| Allow redeploy | Allows redeploying and overwriting the same component | Snapshots/dev or specially controlled workflows |
| Read-only | Disallows deployments | Frozen/consumer-only repositories |

### 9.2. Why Should Releases Be Immutable?

Suppose `com.acme:payments-api:2.4.0` was tested and deployed to production. If the same GAV could be overwritten with different bytes, the coordinates would no longer identify the tested artifact. This destroys reproducibility and undermines incident investigation.

For releases:

- Use a new version for any change;
- Block redeploys where format/repository policies support it;
- Use digests to identify bytes;
- Restrict delete/edit on release repositories;
- Log audits for any exceptional action;
- Promote only candidates that passed gates.

Snapshots may allow redeploys for development needs, but still require retention and naming policies to avoid breaking builds.

## 10. Staging and Build Promotion

### 10.1. What Does Staging Solve?

Staging allows assembling release candidates in an isolated hosted repository, inspecting them, and then promoting or dropping them. Sonatype documentation describes capabilities including:

- Grouping components/assets into a logical build;
- Tagging components to identify batches;
- Tracking build status across repository stages;
- Enforcing rules on builds, such as disallowing SNAPSHOT dependencies;
- Limiting visibility by status;
- Promoting/moving components between hosted repositories or dropping failed candidates.

Staging/build promotion is an entitled capability in Nexus Repository; check edition/license and supported formats before designing.

### 10.2. Typical Staging Flow

```mermaid
flowchart LR
    SRC[Source commit/tag] --> CI[CI build and test]
    CI --> IN[Incoming hosted]
    IN --> TAG[Tag components with build ID]
    TAG --> STAGE[Staging/UAT hosted]
    STAGE --> VALIDATE[QA, SCA, license, approval]
    VALIDATE -->|Pass| REL[Release hosted]
    VALIDATE -->|Fail| DROP[Drop candidate]
    REL --> CONSUME[Consumer group/deployment]
```

Build IDs should be unique and traceable to pipeline runs and commits, e.g., `payments-api-build-1842`.

### 10.3. Build Phase

1. CI checks out a protected source commit/tag.
2. Resolves dependencies via an approved Nexus group.
3. Builds and runs tests.
4. Generates release manifest, checksums, SBOM, and provenance if required by policy.
5. Publishes all components/assets to incoming hosted.
6. Tags them with the build ID or equivalent metadata.
7. Reconciles candidate counts/coordinates against the manifest.

Do not publish missing a mandatory asset and still mark the build complete.

### 10.4. Test and Validation Phase

1. Promote the build from incoming to staging/UAT using a supported Nexus workflow.
2. QA runs smoke/integration/acceptance tests.
3. Security checks Lifecycle/Firewall/SCA results.
4. License owners review exceptions/obligations.
5. Release manager verifies manifest, digests, tags, and approvals.
6. Record the pass/fail decision.

### 10.5. Release Phase

When approved:

1. Promote the exact validated build ID.
2. Confirm all components arrived in release hosted.
3. Read back using a consumer identity from the expected endpoint.
4. Compare checksums/digests against the candidate manifest.
5. Publish release notes/versions/coordinates.
6. Save promotion record, approver, and timestamp.

If a candidate fails, drop the build per workflow rather than leaving partial components exposed as an official release.

### 10.6. Promotion Is Not Rebuilding

The promoted artifact must be the exact artifact that was tested. Do not run a second build in the release stage and upload new bytes under the old version. If a rebuild is unavoidable, repeat validation and compare digests/provenance.

## 11. Searching and Verifying Components in Nexus

Nexus Search UI/API supports finding components and assets. Search APIs are paginated; process all pages rather than assuming the first response is complete.

### 11.1. Searching by Coordinates

For each candidate, search by repository, format, name/group/version, or format-specific attributes. Search APIs provide endpoints for components/assets and asset downloads; check your instance's OpenAPI for exact schemas and permissions.

Example downloading the spec:

```bash
curl --fail --silent --show-error \
  https://nexus.example.internal/service/rest/swagger.json \
  -o nexus-openapi.json
```

Do not hard-code schemas from another version. Starting in Nexus 3.88, Search moved completely to SQL and some legacy wildcard patterns no longer work; check search behavior on your active version.

### 11.2. Asset Inventory

Cross-check:

- Component count and asset count;
- Asset names/extensions/classifiers;
- Repository containing the component;
- Version and build metadata;
- Blob/checksum/hashes if exposed by API/UI;
- Tag/build ID if using a staging workflow;
- Quarantine or availability status if integrations exist.

### 11.3. Post-Publish Readback

Read back the component using a consumer identity or clean client. If the artifact is only downloadable with publisher/admin credentials, consumer permissions or group endpoints may be misconfigured.

Do not treat an HTTP 201/204 upload response as sole proof. Verify the asset actually exists, metadata is valid, and clients can install/pull it.

## 12. Managing Post-Release Cleanup and Retention

Cleanup governs storage lifecycles and is not a substitute for release validation.

### 12.1. Cleanup Policies

Nexus Cleanup Policies apply to hosted and proxy repositories. Criteria are combined per policy logic; candidates are flagged only when meeting all configured conditions.

Criteria examples may include component age, last usage, release type, or number of versions to retain if supported by format/version/edition. Verify cleanup criteria per format; do not assume identical criteria exist for all repositories.

### 12.2. Preview Before Running

Before applying a policy to production:

1. Inspect the target repository.
2. Select sufficiently narrow criteria.
3. Preview cleanup results or export CSV if supported by UI/version.
4. Review sample components with owners.
5. Back up per policy and verify restore paths.
6. Apply first to a test repository or narrow scope.
7. Monitor task logs and audits after execution.

Sonatype notes that preview is not an audit guarantee: preview results may differ from actual execution.

### 12.3. Soft Delete and Blob Cleanup

Cleanup Policies soft-delete component metadata first. A separate task cleans up unused asset blobs, and additional compaction tasks may be needed to reclaim actual disk storage. Therefore, components disappearing from browse/search does not mean disk space immediately decreases.

Never manually delete blob files from the filesystem to free space; operating outside Nexus can corrupt database/blob consistency.

### 12.4. Release Retention

Release repositories should have dedicated retention:

- Retain versions actively used in production;
- Retain versions required for rollback/support windows;
- Retain legal hold/compliance artifacts;
- Do not clean up releases purely by age if consumers remain;
- Retain SBOMs/signatures/provenance and release manifests per policy;
- Periodically verify restore/readback.

### 12.5. Retain Selected Versions

Current Sonatype documentation notes retaining a number of latest versions is subject to conditions on format, UI/version, Nexus Pro, and PostgreSQL. Do not enable policies based on another format's example; verify supported lists and version-specific behavior.

## 13. Automating Release Gates

### 13.1. Pipeline Phases

```text
1. Checkout protected source
2. Resolve dependencies through approved Nexus group
3. Build candidate once
4. Run unit/integration/quality tests
5. Generate dependency report and SBOM
6. Evaluate security/license policy
7. Sign and hash candidate
8. Publish to incoming/staging hosted
9. Verify components/assets and build tag
10. Obtain QA/security/release approval
11. Promote to release hosted
12. Read back as consumer and compare digest
13. Save release manifest and audit references
```

### 13.2. Idempotency

Release automation must avoid:

- Publishing the same version multiple times;
- Promoting the wrong build tag;
- Missing components when pagination is incomplete;
- Retrying delete/promote on response timeout without checking side effects;
- Sharing release coordinates across multiple branches;
- Marking a release as passed before readback.

Before retrying a write operation, query component/build state to determine whether the previous operation succeeded.

### 13.3. Approval and Separation of Duties

Separate who creates candidates, who reviews security/licenses, and who approves releases when risk/compliance requires. CI service accounts may upload to incoming but must not self-grant waivers or modify policies.

Approval records must reference build ID, commit, digest, and target repository. A generic approve button without candidate details is insufficient for auditing.

## 14. Handling Failed Releases or Post-Publication Issues

### 14.1. Candidate Fails Before Release

1. Stop promotion.
2. Record violations/test failures and candidate build ID.
3. Preserve evidence/reports for investigation.
4. Fix source/dependencies/policy exceptions under control.
5. Build a new candidate with a distinct version/ID.
6. Re-run all release gates.
7. Drop the old candidate once confident evidence is no longer needed.

### 14.2. Faulty Artifact Discovered After Release

1. Identify affected coordinates/tags/digests.
2. Halt further promotions/deployments.
3. Identify consumers/builds/deployments using that artifact.
4. Revoke credentials if unauthorized publication is suspected.
5. Never overwrite release coordinates to hide defects; release a replacement version per incident policy.
6. Consider quarantining/blocking distribution using supported mechanisms.
7. Notify downstream owners with instructions to pin/upgrade/rollback.
8. Save incident timeline, digests, audits, and remediation evidence.

### 14.3. Rollback

Software rollback typically means redeploying a known-good previous version, not necessarily deleting the new artifact. Keep older artifacts within the retention window and ensure versions/digests remain downloadable.

### 14.4. Compromised Artifact

If artifact tampering or signing credential exposure is suspected:

- Halt pipelines and promotions;
- Preserve logs, digests, and build provenance;
- Revoke/rotate publishing/signing credentials;
- Audit other releases from the same identity/time window;
- Assess malware/vulnerability and downstream exposure;
- Release a replacement with a new version/digest;
- Execute incident response per organizational policy.

## 15. Lab Exercise: Verifying and Promoting a Release Candidate

### Lab Prerequisites

- Lab Nexus Repository with incoming, staging, and release hosted repositories;
- Staging/Build Promotion capability and license if the lab requires this feature;
- Small Maven project with a reproducible dependency graph;
- CI pipeline generating unique build IDs;
- Separate consumer, publisher, and release approver identities;
- Test artifacts containing no real/sensitive data.

Do not run promotions, deletes, or redeploys on production during the lab.

### Step A — Define Release Policy

Fill in conditions:

| Policy | Lab value |
| --- | --- |
| Source branch/tag | Protected tag |
| Release version | Must not contain SNAPSHOT |
| Dependency source | Approved Nexus group |
| Vulnerability threshold | Per lab policy |
| License | No prohibited licenses |
| Tests | Unit + integration pass |
| Integrity | SHA-256 recorded |
| Approval | Separate release approver |
| Target repository | maven-releases-lab |

### Step B — Build Candidate

1. Check out commit/tag.
2. Resolve dependencies through the lab group.
3. Run `clean verify`.
4. Create a release manifest with coordinates, build ID, commit, and dependency snapshot.
5. Compute checksums and generate an SBOM if configured in the lab.
6. Publish the candidate to incoming hosted.
7. Tag components by build ID.

### Step C — Verify Candidate

1. Search components/assets in Nexus.
2. Compare asset inventory against the release manifest.
3. Inspect version, POM, and dependency snapshot.
4. Verify checksums/signatures.
5. Review test/SCA/license results.
6. Ensure no SNAPSHOTs/secrets/out-of-scope files exist.
7. Record PASS/FAIL for each gate.

### Step D — Staging and QA

1. Promote the candidate build ID to staging hosted using a supported workflow.
2. Run smoke/integration tests from the staging endpoint.
3. Review violations/waivers if any.
4. Obtain approval and record the approver.

### Step E — Promote Release

1. Promote the exact build ID to release hosted.
2. Inspect components/assets in the release repository.
3. Read back with a consumer identity.
4. Recompute checksums and compare with the candidate manifest.
5. Record build/promotion ID and timestamp.

### Step F — Negative Tests

| Test | Expected result |
| --- | --- |
| Candidate has failing test | Do not promote |
| Dependency contains SNAPSHOT when policy forbids | Gate fails |
| Readback checksum mismatch | Gate fails/incident |
| Publisher lacks release hosted permission | Rejected |
| Same release coordinates uploaded twice with disable redeploy | Rejected |
| Candidate lacks approval | Do not promote |

### Step G — Cleanup and Rollback

1. Retain the promoted release candidate per retention policy.
2. Drop a failing candidate per workflow and save evidence.
3. Preview cleanup policy on a lab repository.
4. Run cleanup task in the lab and observe soft-delete/blob cleanup.
5. Ensure the previous version remains downloadable for rollback.

### Acceptance Sheet

| Item | Result | Evidence |
| --- | --- | --- |
| Build ID and source commit | PASS/FAIL | Manifest |
| Dependency/lockfile | PASS/FAIL | Dependency report |
| Tests | PASS/FAIL | Test report |
| Security/license | PASS/FAIL | Scan/evaluation |
| Asset inventory | PASS/FAIL | Nexus search/readback |
| Checksum/signature | PASS/FAIL | Digest/signature record |
| Staging tests | PASS/FAIL | QA result |
| Approval | PASS/FAIL | Approval record |
| Promotion | PASS/FAIL | Repository/build tag |
| Consumer readback | PASS/FAIL | Client output |
| Retention/cleanup | PASS/FAIL | Preview/task logs |

**Pass criteria:** the exact candidate was verified and promoted; all policy gates passed or hold valid waivers; release hosted contains all assets; consumers read back the exact digest; and rollback versions remain available.

## 16. Release Readiness Checklist

- [ ] Source commit/tag is protected and traceable.
- [ ] Build ID is unique and linked to pipeline.
- [ ] Artifact inventory is complete with no out-of-scope files/secrets.
- [ ] Coordinates/version/platform are accurate.
- [ ] Lockfile/dependency graph reviewed.
- [ ] Dependency sources reside within allowlist/Nexus group.
- [ ] No unauthorized SNAPSHOT/dev dependencies.
- [ ] Unit/integration/quality tests pass.
- [ ] Vulnerability/malware/license gates pass or hold unexpired waivers.
- [ ] SBOM, provenance, and signatures generated/verified per policy.
- [ ] Checksums bind to the exact published bytes.
- [ ] Candidate sits in incoming/staging, never bypassing to release.
- [ ] Build tag/component batch thoroughly verified.
- [ ] Independent release approver confirmed.
- [ ] Promotion moves the exact build ID.
- [ ] Deployment policy blocks accidental release redeploys.
- [ ] Readback with consumer identity succeeds.
- [ ] Post-promotion digest matches manifest.
- [ ] Release notes/coordinates/deployment references saved.
- [ ] Retention and rollback windows defined.
- [ ] Cleanup policies previewed without deleting active artifacts.
- [ ] Audit evidence, approvals, and exceptions are traceable.

## 17. References

Cross-check Sonatype and build tool documentation for your active version:

1. [Sonatype — Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, build validation, promotion, and drop.
2. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): deployment policies and redeploy behavior.
3. [Sonatype — Nexus Repository Pro Features](https://help.sonatype.com/en/nexus-repository-pro-features.html): staging/build promotion entitlement.
4. [Sonatype — Search API](https://help.sonatype.com/en/search-api.html): component/asset search and pagination.
5. [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html): API schemas per Nexus instance.
6. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): criteria, preview, soft delete, and cleanup tasks.
7. [Sonatype — Automation](https://help.sonatype.com/en/automation.html): REST APIs, OpenAPI, and automation behavior.
8. [CycloneDX](https://cyclonedx.org/): SBOM specification.
9. [SPDX](https://spdx.dev/): software package data exchange specification.
10. [SLSA](https://slsa.dev/): software supply chain provenance framework.

## 18. Summary

Release readiness is an evidence-based decision for a specific candidate. Verification must cover content/metadata, versions, dependency graphs, package sources, tests, vulnerabilities/licenses, integrity, signatures/provenance, and publication permissions. CI should build one candidate, attach a build ID, publish to incoming/staging, verify, and promote only after approval.

Nexus staging/build promotion helps isolate candidates, group components by tag, validate rules, and promote or drop across hosted repositories per entitlement. The default Disable redeploy policy protects release coordinates from overwrites; cleanup policies manage subsequent retention and soft-delete before blob cleanup reclaims storage. Finally, read back with a consumer identity, compare digests against the manifest, and retain prior versions long enough for rollback. Only when artifacts are downloaded byte-for-byte and all evidence binds to the same source/build can a release be published with confidence.

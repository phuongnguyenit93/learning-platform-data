# Avoiding Modifying Release Contents to Fix a Deployment Failure

## 1. Separating Releases from Deployments

A published artifact must preserve its identity and bytes so every environment can verify it is running the exact same build. When a deployment fails, directly editing the JAR, package, archive, or container image bound to an already released version causes a single version to represent multiple different contents.

That destroys traceability: you can no longer be certain whether staging, production, customers, or rollback targets are running the same artifact. Old checksums, SBOMs, signatures, scan reports, and release approvals may no longer describe the modified bytes.

This lesson belongs to the **Release Management** chapter in the module on operating Sonatype Nexus Repository. The goal is to organize immutable releases and address deployment failures by changing deployment state, configuration, or releasing a new version in a controlled manner.

After this lesson, you will be able to:

1. Distinguish release artifacts, release metadata, and deployment configuration.
2. Explain why the same release identity must not be redeployed/overwritten.
3. Configure appropriate deployment policies for hosted repositories.
4. Organize release candidates, tags, staging, and promotion.
5. Roll back deployments to known-good versions/digests.
6. Distinguish rollback from forward-fix and hotfix releases.
7. Inspect environment configuration, secrets, traffic, and database migrations when deployments fail.
8. Prevent CI/CD from accidentally altering published artifacts.
9. Preserve evidence of releases, deployments, approvals, and rollbacks.
10. Handle conflicts when the same coordinates/version/path already hold different bytes.

> **Principle:** One release identity must point to one verified set of bytes. When a deployment fails, change deployment configuration or revert to a known-good release; if software code needs fixing, build, test, and publish a new artifact with a new version/digest.

## 2. Release Artifacts and Deployments Are Distinct Objects

A **release artifact** is a build product stored in Nexus: a Maven component, npm package, Docker image, Raw archive, or another package format. It carries version/coordinates, assets, checksums/digests, and provenance.

A **deployment** is the act of placing a release artifact into a specific environment with environment-specific configuration/runtime. A deployment can fail due to:
- Wrong endpoint configuration or feature flags.
- Missing or expired secrets/environment variables.
- Network policies, DNS, TLS, or firewalls blocking connections.
- Misconfigured resource limits, autoscaling, or readiness/liveness probes.
- Incompatible dependencies/runtime in the target environment.
- Database migrations or schemas not yet in the expected state.
- Traffic routing, ingress, or load balancers misdirecting requests.
- An actual defect in the artifact requiring a source-code fix.

Not every deployment failure calls for replacing the artifact. For example, if a valid release fails because of a wrong environment variable, replacing the JAR file only introduces extra variables and breaks traceability.

### 2.1. Fault Classification Matrix

| Symptom | Potential fault layer | Priority action |
|---|---|---|
| Cannot pull image/container | Repository auth, network, registry routing | Fix credentials/route and retry with same digest |
| App cannot connect to database | Config, secrets, network, TLS | Fix configuration and test connectivity |
| Readiness probe fails | Runtime config, port, startup time, or code | Collect logs and determine root cause |
| Service runs but errors post-release | Code/config/data compatibility | Roll back or forward-fix based on blast radius |
| Artifact hash differs from manifest | Integrity or publication | Halt deploy, preserve evidence, and investigate |
| Version exists with different file | Redeploy/overwrite or identity conflict | Never overwrite; quarantine and verify |
| Migration incompatible with old build | Database state | Follow separate migration/rollback plan |
| Only one region/cluster fails | Environment, routing, or capacity | Isolate region and compare config/runtime |

Before acting, identify whether the fault lies in the artifact, deployment configuration, environment, infrastructure, or data. Never alter release bytes when evidence points to one of the other layers.

## 3. Why Must the Same Version Be Immutable?

Consider the Maven coordinates:

~~~text
com.acme.payments:payment-api:4.8.1
~~~

If the initial publish contains a JAR with SHA-256 A, but a hotfix overwrites the same coordinates with SHA-256 B, then:
- Developers may still have JAR A in local caches.
- Different CI runners may download JAR B.
- Proxies or mirrors may cache stale metadata/assets.
- SBOMs, signatures, scan reports, and release manifests may reference A.
- Production nodes might run A while staging runs B.
- Rolling back to version 4.8.1 no longer defines which bytes should run.

One identity with differing bytes renders the version unreliable as an identifier.

### 3.1. Immutable Release Identity

Bind each release to the following records:

| Field | Example | Role |
|---|---|---|
| Product | payment-api | Product |
| Version | 4.8.1 | Release version |
| Source commit | FULL_COMMIT_SHA | Source code |
| Build run | pipeline-84271 | Build execution |
| Repository | maven-releases | Storage location |
| Coordinates/path | groupId/artifactId/version | Artifact identity |
| SHA-256 | HASH_OF_BYTES | Integrity |
| Image digest | sha256:... | Container identity |
| SBOM | evidence URL/ref | Software components |
| Provenance | attestation reference | Who/which build produced it |
| Approval | release ticket/change ID | Release authorization |

A single version may have multiple deployments, but must never have multiple distinct artifact contents under the same release identity.

## 4. Hosted Repository Deployment Policies

Nexus hosted repositories have a Deployment Policy controlling how components can be deployed/redeployed.

| Policy | Behavior | When to use |
|---|---|---|
| Disable redeploy | A component can be deployed only once; redeploying the same identity is rejected | Release repositories and artifacts needing immutability |
| Allow redeploy | Clients can overwrite existing components | Internal repositories with explicit mutable use cases |
| Read-only | Disallows deployments | Frozen or consumer-only repositories |

Sonatype documents Disable redeploy as the default for hosted repositories. For published releases, it is the right choice to block accidental overwrites.

### 4.1. Separating Repositories by Lifecycle

Example:

~~~text
maven-snapshots
maven-incoming
maven-uat
maven-releases
~~~

| Repository | Objective | Suggested policy |
|---|---|---|
| snapshots | Builds in development | Allow redeploy per snapshot convention |
| incoming | Newly uploaded candidates | Per CI workflow; restrict consumers |
| uat | Candidates under test | Restrict writes, controlled promotion |
| releases | Approved releases | Disable redeploy; can switch to read-only if needed |

Not every repository requires all four stages. Choose a topology suited to format, entitlement, team structure, retention, and consumer endpoints.

### 4.2. When the Same Identity Cannot Be Redeployed

If Nexus rejects a redeploy due to Disable redeploy:
1. Never enable Allow redeploy merely so a pipeline can rerun.
2. Inspect the existing component/version.
3. Compare hashes and provenance against the release manifest.
4. If the artifact is already correct, mark the publish operation complete.
5. If the artifact is defective, release a new version.
6. If the existing artifact holds unknown bytes, isolate it and open an incident rather than overwriting.

If repository policy configuration must change, the change requires an owner, rationale, scope, and audit. Never alter production policy to mask a build pipeline flaw.

## 5. Build Candidates, Tags, and Release Identity

Nexus Staging uses hosted repositories, component tags, and REST endpoints to group artifacts into builds and move them across stages. Tags identify a set of components/assets belonging to a single logical build.

Tag examples:

~~~text
payment-api-build-84271
payment-api-rc-4.8.1-2
payment-api-release-4.8.1
~~~

Tag names should:
- Follow a consistent naming convention.
- Be unique or namespaced by project/build.
- Contain no secrets or personal data.
- Avoid excessive length.
- Trace back to CI runs and release manifests.

Tags are labels for grouping components; metadata attributes can store commits, build URLs, SBOMs, scan reports, and owners. Do not treat a tag itself as a signature or proof that bytes have not changed.

### 5.1. Staging Workflow

~~~mermaid
flowchart LR
  A["Build"] --> B["incoming hosted"]
  B --> C["Verify identity / checksum / SBOM"]
  C --> D{"Quality gates"}
  D -->|Fail| E["Hold / discard candidate"]
  D -->|Pass| F["uat hosted"]
  F --> G["Integration / approval"]
  G --> H{"Release approval"}
  H -->|Reject| E
  H -->|Approve| I["releases hosted"]
  I --> J["Production consumer group"]
~~~

A typical flow includes:
1. CI uploads candidates to the hosted incoming repository.
2. Applies a shared tag to the build's components/assets.
3. Verifies versions, dependencies, checksums, SBOM, and policies.
4. Moves/promotes the build to the UAT repository.
5. Runs integration tests and obtains approval.
6. Moves/promotes to the release repository.
7. Consumers download from the production group/endpoint.

Per Sonatype documentation, Staging is available only in appropriately licensed Nexus entitlements such as Pro, Pro+, Enterprise Sonatype Cloud, and corresponding self-hosted editions. Confirm license/version before designing pipelines reliant on this feature.

### 5.2. Staging Move Is Not a Copy

Staging REST APIs move components between hosted repositories; this model does not create an independent duplicate simply by promoting. Tags/build identities select which components to move.

This means:
- Carefully verify tags before moving or deleting.
- Do not assume the source still retains components after promotion.
- Reconcile source and destination if an API call times out.
- Store release manifests outside the repository lifecycle so evidence survives moves.
- Verify move/delete APIs for your exact version and format.

### 5.3. Limitations to Know

Current Sonatype documentation lists Staging support for hosted formats such as Apt, Docker, Helm, Maven, npm, NuGet, PyPI, Raw, and Yum. However:
- Move only between repositories with the same version policy.
- Never move from a snapshot repository to a release repository.
- Staging move is unsupported for hosted repositories configured as writable members of a Docker group repository.
- Other topologies and formats must be verified against version-specific API references.

Do not build a release design on the assumption that any repository can be moved freely.

## 6. Release Gates Before Promotion

Never admit components to the production release repository merely because a build is green. Gates should check:

| Gate | Question |
|---|---|
| Build | Did unit/integration tests pass? |
| Identity | Do version/coordinates/tag match the release plan? |
| Integrity | Were checksums/digests computed from built bytes? |
| Completeness | Are all mandatory assets present? |
| Dependency | No snapshot/unapproved dependencies? |
| Security | Scans/policies passed or holding valid waivers? |
| License | Dependency/license policies approved? |
| Provenance | Are source commit and builder identity traceable? |
| SBOM | Does the SBOM match the published artifact? |
| Consumer | Does download/resolve succeed via the endpoint used in the target environment? |
| Approval | Has an authorized person approved? |

If a gate fails, the candidate stays at the current stage. Never edit published files and rerun promotion; fix the source, build a new candidate, and rerun all gates.

## 7. When Deployment Fails: Decision Process

### 7.1. Halt Rollout Before Changing the Release

When a deployment encounters errors:
1. Pause expanding the rollout/canary.
2. Preserve logs, deployment manifests, and running artifact digests.
3. Record release/version, environment, region/cluster, and timestamp.
4. Classify the error under artifact, config, environment, infrastructure, or data.
5. Assess blast radius and decide between rollback or forward-fix.

Do not let controllers keep replacing instances before understanding the fault. In Kubernetes, you can pause the rollout or hold traffic on the stable version per deployment strategy.

### 7.2. Decision Matrix

| Situation | Resolution |
|---|---|
| Wrong environment variable/secret, artifact valid | Fix config/secret and redeploy same digest |
| Wrong ingress/TLS/network | Fix routing/trust/firewall, keep artifact |
| Insufficient capacity/resource limits | Adjust resources/autoscaling, controlled rollout |
| Artifact has defect impacting production | Roll back to prior release digest/version or forward-fix as new release |
| Incomplete database migration | Follow migration recovery/compatibility plan; do not merely roll back binary |
| Artifact checksum mismatch | Halt deploy, isolate, investigate integrity; do not proceed |
| Image tag points to wrong digest | Pin right digest and investigate tag mutation |
| Unapproved release candidate | Block promotion, keep in staging |

## 8. Rollback: Reverting to a Known-Good Release

Rollback means returning a deployment to a previously verified artifact/version/digest. It is not modifying the current release to resemble the old one.

Example:

~~~text
Current deployment:
  payment-api:4.8.2
  digest: sha256:BAD_OR_FAILED_DIGEST

Known-good release:
  payment-api:4.8.1
  digest: sha256:KNOWN_GOOD_DIGEST
~~~

Procedure:
1. Identify the latest stable release and recorded digest.
2. Verify the old artifact still exists in Nexus and consumers can read it.
3. Ensure config/runtime are compatible with the old release.
4. Verify database/schema compatibility.
5. Redeploy the exact old version/digest.
6. Run health checks and smoke tests.
7. Shift traffic gradually per rollback strategy.
8. Record the rollback event, cause, approver, and outcome.

For Docker, deploy by digest instead of tag when exact pinning is required:

~~~text
registry.example.org/team-a/payment-api@sha256:KNOWN_GOOD_DIGEST
~~~

For Maven/npm/Raw, select the exact published version/path and verify checksums before use.

### 8.1. Rollback Is Not Always Safe

Rolling back application binaries may not undo:
- Database migrations that dropped/altered data.
- Messages/events already emitted under a new schema.
- Files written to storage in a new format.
- External APIs or side effects that already occurred.
- User sessions/caches holding new state.

Use backward-compatible migrations (expand/contract), planned data backups/restores, and rehearsed rollback procedures. If schemas cannot roll back, a forward-fix may be necessary instead of reverting to old binaries.

## 9. Forward-Fix and Hotfixes

When a defect lies in source/artifacts and rollback cannot resolve it or data constraints apply, create a new release:

1. Fix the source code.
2. Increment the version or release identifier per policy.
3. Build from the new commit.
4. Produce a new artifact and new digest.
5. Regenerate SBOM, provenance, and signatures.
6. Scan/test and run release gates.
7. Publish to incoming/staging.
8. Promote after approval.
9. Deploy via canary/rolling strategy.
10. Monitor post-release.

Example:

~~~text
4.8.1  -> known-good release
4.8.2  -> faulty release, artifact preserved untouched
4.8.3  -> new hotfix, built from new commit
~~~

Never publish hotfix bytes under version 4.8.2 just to keep the same version string. Even if an ecosystem provides metadata/alias/manifest mechanisms, keep real identities and digests unambiguous.

## 10. Fixing Deployment Configuration While Keeping the Artifact Unchanged

When a fault is environmental, the artifact can be redeployed with the same digest after updating configuration:

~~~yaml
deployment:
  image: "registry.example.org/team-a/payment-api@sha256:VERIFIED_DIGEST"
  replicas: 4
  environment:
    LOG_LEVEL: "info"
    DB_HOST: "payments-db.internal"
    FEATURE_NEW_CHECKOUT: "false"
~~~

The example illustrates deployment configuration. Never embed passwords/tokens in YAML stored in source control; reference secrets from a secret manager/platform.

When changing config:
- Record config version/revision.
- Review changes and approvers.
- Keep the artifact digest unchanged.
- Redeploy the same digest.
- Log deployment ID and config checksum/version.
- Monitor health metrics and roll back config if needed.

This cleanly separates "same release, different config" from "new release artifact."

## 11. Separating Release Permissions from Deployment Permissions

Deployment workloads must not have permission to alter release contents.

| Identity | Recommended permissions |
|---|---|
| Build publisher | Add/edit in incoming/snapshot hosted repositories |
| Release promoter | Move/promote within approved workflow and scope |
| Production deployer | Read/pull from release repository/group |
| Incident operator | Read evidence, authorized to block/roll back per workflow |
| Repository admin | Configure repositories/privileges; never used in routine pipelines |

Production deployers do not need upload/redeploy permissions. Publishers do not necessarily need delete permissions on releases. Separating identities reveals who created an artifact, who approved it, and who deployed it.

If deployment pipelines only have read/pull access, rollout bugs cannot accidentally alter bytes in Nexus. This is a vital control for safeguarding release immutability.

## 12. Release Manifests and Deployment Records

Keep two separate yet linked records.

### 12.1. Release Manifest

~~~yaml
release:
  application: "payment-api"
  version: "4.8.1"
  sourceCommit: "FULL_COMMIT_SHA"
  buildRun: "84271"
  nexusRepository: "maven-releases"
  coordinates:
    groupId: "com.acme.payments"
    artifactId: "payment-api"
    version: "4.8.1"
  artifacts:
    - name: "payment-api-4.8.1.jar"
      sha256: "ACTUAL_SHA256"
    - name: "payment-api-4.8.1.pom"
      sha256: "ACTUAL_SHA256"
  sbom: "evidence/payment-api-4.8.1/sbom.json"
  provenance: "evidence/payment-api-4.8.1/attestation.json"
  approval: "CHG-2026-00421"
~~~

### 12.2. Deployment Record

~~~yaml
deployment:
  id: "prod-vn-2026-1130-01"
  application: "payment-api"
  environment: "production"
  releaseVersion: "4.8.1"
  artifactDigest: "ACTUAL_DIGEST"
  configRevision: "payments-prod-119"
  deployedAt: "2026-11-30T10:35:00+07:00"
  deployedBy: "release-deployer"
  result: "healthy"
~~~

Deployment records should also capture:
- Cluster/region/namespace or host group.
- Replica count/traffic weight.
- Health check and smoke test results.
- Change/approval ID.
- Rollback target.
- Incident reference if deployment failed.

Release manifests describe the published artifact. Deployment records describe where and with what configuration that artifact was deployed.

## 13. Tagging, Metadata, and Lifecycle Traceability

Nexus tagging allows grouping components and storing supplementary metadata. A tag can represent a build or release candidate; attributes can store:
- Source commit.
- CI build/run ID.
- Build URL.
- SBOM and scan report URLs.
- Approval/change ticket.
- Release owner.
- Created timestamp or provenance reference.

Example:

~~~json
{
  "sourceCommit": "FULL_COMMIT_SHA",
  "buildRun": "84271",
  "releaseVersion": "4.8.1",
  "approval": "CHG-2026-00421",
  "sbom": "https://evidence.example.org/payment-api/4.8.1/sbom.json"
}
~~~

Use short tag naming conventions and prevent collisions. Tags/metadata are not content permissions; never use metadata to replace RBAC or Content Selectors. Protect tag edit/delete permissions and store release manifests in an evidence system with suitable retention.

## 14. Cleanup Without Deleting Active Releases

Nexus Cleanup Policies manage storage by deleting components matching criteria. Across the release lifecycle, apply differentiated retention:

| Repository/stage | Suggested retention |
|---|---|
| Snapshot/dev | Short, purge old builds frequently |
| Incoming/failed candidate | Keep long enough for investigation and recovery, then clean up |
| UAT | Keep candidates under test and recent releases |
| Production releases | Per support, rollback, and audit policies |
| Proxy cache | Per cache policy and upstream re-fetchability |
| Evidence/SBOM/signature | Per compliance/security retention |

Do not base production cleanup policies solely on component age. Identify:
- Which releases remain deployed in any environment.
- Which releases are needed for rollback.
- Which releases are actively used by customers/partners.
- Which releases are under legal/audit holds.
- Which artifacts remain referenced in manifests or deployment records.

Use a lifecycle inventory to avoid deleting releases that deployments still depend on. Test cleanup in lab repositories, review previews/criteria, and document excluded artifacts.

### 14.1. Tag Cleanup

Nexus has a task to clean up old/unused tags. Before deleting:
- Confirm the tag is no longer queried by promotion pipelines or audits.
- Export/preserve needed release metadata.
- Never delete the sole tag mapping to a CI run unless saved elsewhere.
- Use naming conventions that distinguish old builds/tags.

Tag cleanup does not delete components; manage both lifecycles independently.

## 15. Troubleshooting Release/Deployment Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Publishing same version rejected | Disable redeploy | Inspect existing artifact; use new version if bytes must change |
| Release has same version but different hash | Identity conflict or prior overwrite | Halt, preserve evidence, and verify provenance |
| UAT passes but production fails | Config/environment/data drift | Compare config, secrets, routes, and runtime |
| Rollback cannot download old artifact | Cleanup/repository/group access | Check retention, group membership, and read permissions |
| Docker tag points to new digest | Mutable tag or re-pushed | Pin digest, cross-check release manifest |
| Promotion cannot find tag | Wrong tag naming/scope or component untagged | Query tag/build metadata before moving |
| Promotion fails version policy | Incompatible snapshot/release policies | Align stages with the same version policy |
| Docker staging move errors | Repository is a writable member of a Docker group | Adjust topology per Staging limitations |
| Binary rolled back but app still fails | Incompatible database/data migration | Follow migration recovery plan or forward-fix |
| Hotfix confused with old release | Reused version/path | Increment version/identity and generate new manifest |
| Cleanup deleted rollback target | Retention lacks inventory | Restore backup or update retention and test |
| Deployment uses unknown artifact | Deployed via mutable tag/version without digest pin | Pin immutable identity and reconcile |

### 15.1. Investigation Procedure

1. Record release version, artifact coordinates/path/digest, and deployment ID.
2. Verify bytes in Nexus against the release manifest.
3. Identify the endpoint consumers used to pull the artifact.
4. Collect logs, health checks, config revisions, and environment diffs.
5. Check database migrations, external dependencies, and traffic routing.
6. Decide between config correction, rollback, or forward-fix.
7. For rollback, verify the old artifact still exists and its digest matches.
8. For forward-fix, issue a new version through full gates.
9. Update deployment records, incident logs, and release metadata.
10. Review retention/permissions so no one overwrites or cleans up by mistake.

## 16. Lab Exercise: Handling Deployment Failures Without Altering Releases

### Exercise A — Hosted Repository Disallowing Redeploys

1. Create a lab release artifact version 1.0.0.
2. Configure Disable redeploy.
3. Upload the artifact and record SHA-256.
4. Attempt to re-upload the same identity with different bytes.
5. Confirm Nexus rejects the redeploy.
6. Release version 1.0.1 for the fix.
7. Compare manifests/digests of both versions.

**Outcome:** version 1.0.0 keeps its bytes intact; the fix produces release 1.0.1.

### Exercise B — Deployment Rollback

1. Publish releases 1.0.0 and 1.0.1 to the lab.
2. Deploy 1.0.0 and save digest/config revision.
3. Deploy 1.0.1 and simulate failure.
4. Halt rollout.
5. Redeploy 1.0.0 using the exact same digest.
6. Run smoke tests/health checks.
7. Record rollback event and root cause.

**Outcome:** rollback only changes the deployment target; Nexus artifacts remain untouched.

### Exercise C — Configuration Fix

1. Deploy an artifact with the right digest but wrong DB endpoint.
2. Confirm connection failure.
3. Fix config in the secret/config store.
4. Redeploy the same digest.
5. Prove the artifact checksum is unchanged.
6. Record the new config revision.

**Outcome:** a release can be redeployed with corrected configuration without altering bytes.

### Exercise D — Staging and Promotion

1. Upload candidate to incoming hosted.
2. Apply build tag containing run ID.
3. Verify checksum, SBOM, and policies.
4. Move/promote to UAT.
5. Run tests and approval.
6. Move/promote to releases.
7. Verify consumer group resolves cleanly.
8. Query tags and deployment records.

**Outcome:** the release advances across stages with traceability, and only production consumers see approved builds.

### Exercise E — Database Migration and Rollback

1. Create a backward-compatible migration in the lab.
2. Deploy a new release with the expand migration.
3. Simulate application failure.
4. Assess whether the binary can roll back without rolling back the schema.
5. If not, execute a forward-fix or planned recovery procedure.
6. Document data state and release identity.

**Outcome:** distinguish application rollback from data/schema rollback.

### Pass Criteria

| Criterion | PASS when... |
|---|---|
| Immutability | Same release identity cannot be overwritten |
| Deployment policy | Disable redeploy verified |
| Release identity | Version, commit, and digest traceable |
| Staging | Candidates advance only after gates |
| Promotion | Only approved builds enter releases |
| Rollback | Reverts to a known-good digest/version |
| Config correction | Config can be fixed without altering artifact |
| Forward-fix | Fix receives a new release identity |
| Data safety | Database migrations have recovery plans |
| Retention | Rollback targets are not cleaned up prematurely |

## 17. Self-Check Questions

1. **Why shouldn't published artifacts be modified to fix a failed deployment?** Because the same release identity would represent different bytes, breaking traceability and integrity.
2. **What does Disable redeploy do?** Blocks redeploying the same component identity in a hosted repository.
3. **Is Allow redeploy appropriate for a release repository?** Usually not; use only when a controlled mutable use case exists.
4. **What does rolling back a release mean?** Redeploying a known-good version/digest.
5. **What does forward-fix mean?** Building and releasing a new artifact to fix a defect.
6. **Does fixing configuration require building a new artifact?** No, provided artifact bytes are valid and the fault truly lies in configuration.
7. **Which building blocks does Staging use?** Hosted repositories, component tags, and REST endpoints.
8. **Does Staging create a copy on every promotion?** Documentation describes moving between hosted stages rather than duplicating artifacts.
9. **Can snapshots be moved to a release repository?** No; Staging moves only between repositories with the same version policy.
10. **Can every Docker hosted repo use staging move?** No, not if configured as a writable member of a Docker group per documented limits.
11. **Is a tag a permission boundary?** No; tags are metadata for grouping/tracing components.
12. **Why pin Docker digests?** Tags can change; digests fix manifest bytes.
13. **Does rolling back a binary always roll back the database?** No; schemas/data need separate migration plans.
14. **Should releases be cleaned up purely by age?** No; active deployments, rollbacks, customers, and audit retention must be considered.
15. **Who should have permission to deploy to production?** A deployment identity with read/pull; it does not need release upload/redeploy permissions.

## Official References

- [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Disable redeploy, Allow redeploy, and Read-only.
- [Sonatype – Staging](https://help.sonatype.com/en/staging.html): lifecycle, entitlements, formats, and promotion limits.
- [Sonatype – Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): hosted stages, tags/builds, moves, and cleanup.
- [Sonatype – Component Lifecycle Best Practices](https://help.sonatype.com/en/component-lifecycle-best-practices.html): staging, tagging, metadata, and tag cleanup.
- [Sonatype – Automation](https://help.sonatype.com/en/automation.html): Staging API and Tagging API for CI/CD.
- [Sonatype – Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html): build tags, REST move/delete, and lifecycle.
- [Sonatype – Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html): staging deploy/delete by tag and delete scope warnings.
- [Sonatype – Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): cleanup, retention, and repository operations.

*Versions, repositories, coordinates, digests, policies, and deployments in examples are illustrative. Staging depends on entitlements/licenses and format/topology limitations; verify your instance's version/API before applying. This lesson focuses on release identity management and deployment recovery; rehearse rollbacks alongside database/data migrations before production use.*

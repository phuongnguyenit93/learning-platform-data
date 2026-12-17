# Identifying Relevant Commits, Runs, Caches, and Artifacts

In module `DEVSECOPS_PIPELINE_SECURITY`, when a workflow, runner, credential, or artifact is suspected of compromise, the response team must reconstruct the change path from source to deployment environment. Accurately identifying the relevant commits, CI runs, caches, and artifacts answers essential questions: which code executed, which workflow revision controlled the job, which runner produced the output, what data was reused, which artifact digest was published, and which services consumed that artifact.

You cannot rely solely on branch names, tags, filenames, or green workflow statuses. Branches can advance to new commits, tags can be moved, caches can be shared across different trust levels, and artifacts can be produced by multiple runs. Investigations must correlate immutable identifiers—commit SHAs, workflow revisions, run/job IDs, runner identities, cache keys, and artifact digests—while verifying the log source and timestamp of each event.

## 1. Goal of Reconstructing the Source-to-Deploy Chain

The goal is to build a verifiable traceability graph from source revision to artifact and deployment. Every link must rest on metadata or evidence from a trusted source, never on similar names.

Questions to answer:

- Which commit triggered the workflow and which commit was actually checked out?
- Which workflow file and reusable workflow revision controlled the run?
- Which event, actor, ref, and repository initiated the run/job?
- Which job ran on which runner, with which image/toolchain?
- Which dependencies were downloaded from which registry and with which lockfile?
- Which caches were read or written, and by which job/repository/trust level?
- Which artifacts were created, what are their digests, and where were they uploaded?
- What provenance, SBOM, signatures, and security evidence do the artifacts have?
- Which downstream workflows or services downloaded, promoted, or deployed that digest?
- Which commits, runs, cache entries, artifacts, and deployments fall within the risk window?

Outputs of this phase typically include a timeline, an identifier inventory, a relationship map, and a set of evidence references. Unverified items must be marked `suspected` or `unknown`; never infer two objects are identical just because they share a branch, version, or filename.

## 2. Distinguishing Identifiers to Collect

Each layer has distinct identifiers. One ID cannot substitute for another.

| Object | Identifiers to Record | Role |
|---|---|---|
| Repository | Repository ID, owner/name, internal URL | Identifies code origin and permission boundary |
| Commit | Full commit SHA, tree SHA, parent SHA | Identifies exact source revision |
| Ref | Branch/tag and resolved commit SHA at event time | Reference label; refs can change |
| Pull request | PR number/ID, head SHA, base SHA, author, merge SHA | Links contributions and reviews to actual commits |
| Workflow | Path, workflow revision SHA, reusable workflow SHA | Identifies pipeline control logic |
| Run | Workflow run ID, attempt, event, actor, created/started/completed times | Identifies a specific execution |
| Job/step | Job ID, job name, step, action SHA | Identifies execution unit and dependencies |
| Runner | Runner ID, group, image digest/version, instance ID | Identifies execution environment |
| Cache | Cache key, cache version/scope, creator run, timestamps | Identifies reused data |
| Artifact | Artifact ID/name, digest, size, producer run/job | Identifies build output |
| Registry object | Registry/repository, package version/tag, manifest digest | Identifies storage location and artifact reference |
| Deployment | Environment, cluster/account, resource ID, revision, deployed digest | Identifies where the artifact is used |

A commit SHA does not prove an artifact was built from that commit without provenance or a build record. A run ID does not prove which artifact was created without a producer link. An artifact name does not prove its contents without a digest. Collect identifiers in pairs and verify the links between them.

## 3. Determining the Actual Commit and Source Revision

Investigations must distinguish between the commit referenced by the event, the commit checked out by the workflow, and the source tree actually built. A workflow might check out a pull request merge commit, head commit, base commit, or a SHA passed as an input. Reusable workflows or scripts may check out additional repositories.

Collect:

- Repository ID and full repository name.
- Event type: `push`, `pull_request`, `workflow_dispatch`, `workflow_run`, or others.
- `ref`, head SHA, base SHA, and merge SHA if applicable.
- The SHA checked out in each job; do not rely solely on the event payload.
- Commits of workflow files and reusable workflows.
- Submodule commits, Git LFS objects, vendored source, and generated code if present.
- Git tag creation/update/deletion audits and branch protection state.
- Pull request author, reviewers, approvals, merge actor, and merge timestamp.

For pull requests, determine whether the pipeline tested the merge commit or head commit. For `workflow_dispatch`, inspect the input ref and the actual checked-out SHA. For reusable workflows, record both the caller workflow and callee revision. If build scripts clone other repositories or fetch source archives, record the corresponding source, ref, and digest.

Do not use branch names like `main` as revision evidence. Resolve branches/tags to commit SHAs at event time and compare against the checked-out SHA. If a tag moved post-incident, Git hosting audits or immutable event records may be needed to establish the original value.

## 4. Inspecting Commit History and Suspicious Changes

Once relevant commits are identified, inspect changes in source and pipeline control files. Do not restrict review to application code; workflows, build scripts, Dockerfiles, dependency manifests, and policies can all alter execution paths.

Areas to inspect:

- `.github/workflows/**` or equivalent pipeline directories.
- Reusable workflows, custom actions, and action metadata.
- `Dockerfile`, build scripts, Makefiles, task runners, and bootstrap scripts.
- Manifests, lockfiles, dependency overrides, and package source mappings.
- IaC, Helm charts, Kustomize, deployment manifests, and migration scripts.
- Scripts downloading binaries, plugins, toolchains, or remote installers.
- `CODEOWNERS`, branch rules, tag rulesets, and required status checks.
- OIDC trust policies, environment protections, and runner group configurations if changed concurrently.

Look for unusual commits, force pushes, tag movements, reviewer changes, commits by bots or unfamiliar identities, and changes that weaken security gates. Compare against the last known trusted revision. A small diff—such as changing an action ref, adding `permissions: write-all`, or removing `persist-credentials: false`—can have greater impact than many lines of application code.

Store commit SHAs and patch/diff references in the incident record. Never check out or run scripts from suspicious commits on machines/runners holding credentials. Read source in an isolated, read-only investigation environment without secrets.

## 5. Identifying Related Workflow Runs and Attempts

A workflow can run multiple times for the same commit, and a single run can have multiple attempts due to retries or reruns. Collect both run IDs and attempt numbers to avoid conflating separate executions.

Information to record:

- Workflow run ID and attempt number.
- Workflow path, workflow revision, and event type.
- Actor, triggering actor, and rerun requester if any.
- Ref, head SHA, base SHA, and resolved checkout SHA.
- Run created/queued/started/completed timestamps with timezone.
- Overall outcome and per-job outcomes.
- Job ID, job name, runner ID, and step/action revisions.
- Environment, permissions, concurrency group, and approval state.
- Artifact/cache upload/download references.
- Cancel/retry/rerun events and executing actors.

A run may succeed while a later attempt produces a different artifact or uses a different runner. Do not record only the final status. Document all attempts and per-attempt outputs, especially if a run was rerun after modifying secrets, workflows, or runners.

If the platform maintains separate audit logs for workflow dispatch, environment approvals, or runner administration, retrieve those records to enrich the timeline. Job logs alone often cannot prove who altered repository/organization settings.

## 6. Tracing Individual Executed Jobs, Steps, and Actions

A run can invoke multiple actions, containers, reusable workflows, and scripts. When an execution dependency is suspected compromised, identify the exact revision or digest used in each step.

Collect:

- Job ID/name and `needs` dependency graph.
- Step name, `uses` reference, and resolved action commit SHA.
- Container image name/digest and source registry.
- Reusable workflow path/ref/SHA and passed secrets/inputs.
- Script commands, shell, working directory, and environment context.
- Exit code, start/end time, and log reference.
- Network/download references if legally and policy-permissibly captured.
- Job token permissions and environment/secret scopes.

Actions invoked by tag such as `@v4` require determining the actual revision downloaded by the runner. If the platform does not log the resolved SHA, check runner logs, action caches, dependency mirrors, or pinned sources to verify. Never assume a tag still points to the same code at investigation time.

For container actions, record the actual image digest. For actions downloading binaries at runtime, determine the URL, version, checksum/signature, and issuing source. If executed revisions cannot be proven, mark as unknown and consider rebuilding from verified dependencies.

## 7. Identifying Runners and Execution Environments

Runners are where source, actions, and scripts execute; they may also receive credentials. Identify the exact host/container and the runner's trust level.

Information to collect:

- Runner ID, name, group, labels, and repository/organization scope.
- Hosted vs. self-hosted; ephemeral vs. persistent.
- Instance ID, VM/container ID, hostname, and cloud account/project.
- Runner image version/digest, OS/kernel, and toolchain.
- Runner agent version and registration lifecycle.
- Job IDs executed on the runner and timestamps.
- Workspace, cache, volume, and temporary directory references.
- Network routes/egress, metadata access, and identities attached to the instance.
- Previous/subsequent jobs run on the same host if the runner is persistent.

If a persistent runner is shared across multiple jobs, expand the investigation to other jobs that may have accessed residual workspaces, processes, caches, or credentials. If the runner is ephemeral, check external snapshots, volumes, and caches. Never conclude a "runner is clean" simply because the instance was deleted; artifacts, caches, or logs may still reside elsewhere.

## 8. Tracing Caches Read and Written in Related Runs

Caches can store downloaded dependencies, build outputs, compiler state, or intermediate data. If caches are shared between untrusted jobs and release jobs, one job can poison data trusted by a subsequent job.

Collect for each cache entry:

- Full cache key and cache version/namespace if supported by the platform.
- Repository, branch/ref, workflow/job, and trust level of the writer.
- Creator run ID/job ID and write timestamp.
- Reader run ID/job ID and read timestamp.
- Related runner image/toolchain, lockfile, and build context.
- Cache path/content manifest or digest if supported.
- Sharing scope: repository, organization, branch, or runner host.
- TTL, eviction, restore-keys, and fallback behavior.
- Risk of credentials/config files or sensitive data residing in the cache.

Pay special attention to broad restore keys that can restore caches from another branch. A cache key containing a branch name does not prove trustworthiness. Identify the actual writer and check whether cache-reading jobs hold higher privileges than the cache-writing job.

Never download a suspicious cache onto a runner with credentials just to "inspect its contents." If analysis is required, export to an isolated, read-only investigation environment without production access. Record the digest of the exported copy and cache source. If writer metadata is missing or integrity cannot be verified, treat the cache as untrusted and do not use it for rebuilding.

## 9. Inspecting Dependency Caches and Package Sources

Package manager caches typically store archives, package metadata, compiled modules, or downloaded sources. A package may come from an internal registry, public registry, or mirror. Investigation requires source and checksums, not merely package names.

Inspect:

- Lockfile digest and commit containing the lockfile.
- Package name, ecosystem, namespace, version, and PURL.
- Registry URL, mirror, scope mapping, and package source policy.
- Integrity hash/checksum recorded in the lockfile or metadata.
- Whether the cache key includes the lockfile digest and OS/architecture.
- Whether lifecycle/install scripts run during restore or package installation.
- Whether the package was overwritten, yanked, deprecated, or transferred ownership.
- Whether the final artifact's SBOM reflects the actual packages.

Never assume a cache hit means a package is verified. A cache only shows data matched a key; verify checksums against trusted sources or re-download from an allowlisted registry. If cache poisoning is suspected, quarantine the entry and rebuild from verified package sources.

## 10. Identifying Artifacts Produced by Each Run

A single run can produce multiple artifacts: binaries, archives, container images, SBOMs, test reports, provenance, deployment bundles, or packages. Link each artifact to its producer job and digest.

Collect:

- Artifact ID, name, type, size, and retention state.
- Producer workflow run ID, attempt, job ID, and commit SHA.
- Artifact digest/checksum and hash algorithm.
- Upload time, storage location, and registry URI.
- Image manifest digest/platform digest for containers.
- Tag/version/alias and tag change history.
- SBOM digest, provenance reference, signature bundle, and test/scan reports.
- Download/consume events, principals, and downstream runs.
- Whether the artifact was transformed/repackaged after creation.

If an artifact is downloaded and repackaged, the new output must have a new digest and a record linking to the input digest. Never treat files sharing the same name or version as identical artifacts. If a registry supports manifest lists/multi-architecture images, distinguish the index digest from platform-specific manifest digests and identify which digest runtime actually pulled.

## 11. Tracing Tags, Versions, and Digests in Registries

Tags and version labels are useful for humans but mutable depending on registry permissions. Investigations must determine what content existed at publish time and what content is currently referenced.

For each image/package:

- Record registry/repository/namespace and package coordinates.
- Resolve tags/versions to their current digests.
- Retrieve audit events for push, overwrite, delete, retag, or replication.
- Identify the principal, token/service account, and client performing the operation.
- Compare digests across CI upload records, registry manifests, and deployment records.
- Identify mirrors/caches that may have served different copies.
- Record which consumers pulled which digest and when.

If the `stable` tag points to a different digest now than at deploy time, query historical events to determine the original digest. Never infer historical content from current tag state. If the registry lacks sufficient tag history retention, flag the evidence gap and supplement with build logs, transparency records, or consumer metadata.

## 12. Linking Artifacts to Provenance and Verification Evidence

Provenance verifies which source, builder, and invocation produced an artifact. It does not by itself prove all tests/scans passed; gates require separate evidence.

For each artifact digest, check:

- Whether the provenance subject digest matches the artifact.
- Whether the repository/source commit matches the identified commit.
- Whether the builder identity, workflow revision, and run ID are acceptable.
- Whether materials/dependencies match lockfiles or build records.
- Whether the SBOM subject digest matches the exact artifact.
- Whether test/scan reports reference the exact digest or matching source snapshot.
- Whether scanner/rule/database/policy versions and timestamps meet freshness.
- Whether signature signer identity, issuer, certificate/key ID, and transparency evidence are valid.
- Whether approvals bind to the exact digest and environment.

Do not merely check "provenance exists" or "signature exists." An attestation can be cryptographically valid while describing a different artifact or an untrusted builder. A test report can be green yet belong to a different run. Compare subjects, sources, run IDs, identities, and policy contexts.

## 13. Tracing Downstream Artifacts and Deployments

Once produced artifacts are identified, determine where they went. Artifacts may be copied across registries, promoted across environments, or packaged into release bundles.

Trace:

1. Locate registry upload events and output digests.
2. Locate download/pull events by digest or manifest.
3. Identify consumer workflows/jobs, repositories, and principals.
4. Check whether artifacts were transformed, retagged, or repackaged.
5. Identify release records, approvals, and environments.
6. Inspect deployment controllers, clusters/accounts, namespaces, and resource IDs.
7. Compare digests in runtime against signed/approved digests.
8. List services/replicas currently running affected digests.

In Kubernetes, retrieve image references from Pods/Deployments/ReplicaSets and inspect `imageID` or runtime-reported digests rather than looking solely at image tags in manifests. For cloud deployment services, retrieve revision IDs and artifact references from control-plane audits. For host-installed packages, use inventory or deployment agent records to determine actual versions/hashes.

If downstream consumers use mirrors or pull-through caches, determine which digests those caches may have served. Never assume identical registry URIs mean identical content; compare digests.

## 14. Building Timelines and Relationship Graphs

Timelines show event ordering; relationship graphs show how objects connect. Both are needed to assess blast radius.

Example relationship chain:

```text
Repository + Commit SHA
        |
        v
Workflow revision + Event + Run ID
        |
        v
Job/Step + Action SHA + Runner ID
        |
        +----> Cache read/write
        |
        v
Build output + Artifact digest
        |
        +----> SBOM / Provenance / Test / Scan / Signature
        |
        v
Registry object + Tag history
        |
        v
Downstream workflow / Consumer
        |
        v
Environment + Resource + Deployed digest
```

Timelines must record original timestamps, timezones, log sources, and confidence. Clocks across CI, runners, registries, and clouds can skew; never order events solely by timestamp without accounting for clock skew. Record both source event time and collection time.

Relationship graphs should use clear edges such as `triggered_by`, `checked_out`, `executed_on`, `read_cache`, `wrote_cache`, `produced`, `signed`, `uploaded`, `downloaded`, `promoted`, and `deployed`. Every edge needs source evidence or a confidence status.

## 15. Classifying Confidence Levels for Each Link

Not every link has direct evidence. Use status labels to prevent overstating conclusions.

| Status | Meaning | Example |
|---|---|---|
| Confirmed | Directly confirmed by logs/attestations/audits | Registry audit shows run ID pushed a specific digest |
| Corroborated | Multiple independent sources support the same conclusion | CI output and registry record point to the same digest |
| Suspected | Plausible indicators exist without confirmation | Cache key matches suspicious run but lacks writer metadata |
| Unknown | Data unavailable or retention expired | Runner logs for an older job no longer exist |
| Ruled out | Investigated with justification and excluded | Deployment audit confirms service never pulled that digest |

Record the source, timestamp, and verifier for each claim. Never promote `suspected` to `confirmed` just because multiple reports copy the same alert source. Seek independent sources such as registry audits, cloud audits, or provenance signatures.

## 16. Data Preservation and Chain of Custody

When collecting logs, caches, or artifacts, keep originals read-only and document collection metadata. Never execute suspicious artifacts or caches in environments holding credentials.

Each evidence item should have:

- Evidence ID, description, and source.
- Object identifiers: commit SHA, run/job ID, cache key, artifact digest, or deployment ID.
- Source timestamp and collection timestamp, with timezone.
- Collector person/service and export method.
- Export checksum and storage location.
- Access permissions, classification, and retention.
- History of transfers, accesses, and copy creation.
- Redaction/transformation notes if applicable.

If analyzing caches or binaries, create copies in an isolated sandbox without secrets or production access. Keep originals in the evidence vault. Hashing detects post-collection modification but does not authenticate the original source; correlate source audits and identities.

Never record plaintext tokens, private keys, or secrets in reports. Use key IDs, session IDs, principal IDs, and references to secret managers. If raw logs contain secrets, restrict access, retain originals per procedure, and create separate redacted copies for sharing.

## 17. Example Git Queries to Identify Commits and Workflow Changes

The commands below are read-only repository queries illustrating how to gather identifiers. Run them on a read-only investigation copy; never execute scripts or hooks from suspicious revisions.

```bash
# Identify commit, tree, and parent.
git show --no-patch --format=fuller <COMMIT_SHA>
git rev-parse <COMMIT_SHA>^{tree}
git rev-list --parents -n 1 <COMMIT_SHA>

# View pipeline/dependency files changed in the commit.
git diff-tree --no-commit-id --name-status -r <COMMIT_SHA>
git show --format=fuller -- .github/workflows/

# Compare against the last confirmed trusted revision.
git diff --stat <TRUSTED_COMMIT_SHA>..<COMMIT_SHA>
git diff <TRUSTED_COMMIT_SHA>..<COMMIT_SHA> -- \
  .github/workflows/ Dockerfile Makefile \
  package-lock.json pnpm-lock.yaml poetry.lock

# Resolve current refs; use audit/event history to determine past ref values.
git rev-parse refs/heads/main
git rev-parse refs/tags/v<RELEASE_VERSION>^{commit}
```

Values in angle brackets are placeholders. `git rev-parse` reports current refs in the clone, not what a ref pointed to historically. Use CI event records, Git hosting audits, or historical mirrors to establish values at the time of the incident. Never run hooks, build scripts, or tests from suspicious commits on machines holding credentials.

## 18. Example Tracing Artifacts by Digest

For container images, record digests rather than solely names/tags. The example commands below read registry metadata using an approved tool; exact syntax depends on the registry and tool version.

```bash
IMAGE="registry.example.com/acme/payments-api"
TAG="v4.2.0"

# Resolve current tag to digest for comparison; this is not tag history.
crane digest "${IMAGE}:${TAG}"

# Inspect metadata of the digest-identified image.
crane manifest "${IMAGE}@sha256:<RECORDED_DIGEST>" > image-manifest.json
sha256sum image-manifest.json
```

`<RECORDED_DIGEST>` must come from CI upload records, registry audits, or deployment records. Resolving the current tag only shows current state; never use it to infer historical digests. For historical proof, retrieve registry audits/manifest retention or transparency records. Exported manifests should be hashed and stored as evidence.

## 19. Example Source-to-Artifact Traceability Record

The conceptual record below helps link identifiers. This is not a mandatory schema for any CI platform.

```yaml
incident_id: INC-<ID>
repository:
  id: <REPOSITORY_ID>
  name: acme/payments-api
  event: push
  ref: refs/tags/v4.2.0
  commit_sha: <FULL_COMMIT_SHA>
workflow:
  path: .github/workflows/release.yml
  revision_sha: <WORKFLOW_COMMIT_SHA>
  run_id: <RUN_ID>
  attempt: 2
jobs:
  - job_id: <JOB_ID>
    name: build
    runner_id: <RUNNER_ID>
    runner_image_digest: sha256:<RUNNER_IMAGE_DIGEST>
    actions:
      - reference: <ACTION_REFERENCE>
        resolved_sha: <ACTION_COMMIT_SHA>
cache:
  - key: <CACHE_KEY>
    writer_run_id: <WRITER_RUN_ID>
    reader_run_id: <READER_RUN_ID>
    confidence: suspected
artifact:
  name: payments-api
  digest: sha256:<ARTIFACT_DIGEST>
  producer_run_id: <RUN_ID>
  registry: registry.example.com/acme/payments-api
  provenance_ref: <ATTESTATION_REFERENCE>
consumers:
  - environment: production
    deployment_id: <DEPLOYMENT_ID>
    deployed_digest: sha256:<DEPLOYED_DIGEST>
    confidence: unknown
```

Values in angle brackets are placeholders. Never fill in guessed values. Every field requires an evidence reference and confidence status in actual incident records. Do not use this record as an authorization policy; it serves investigation traceability and coordination.

## 20. Common Traceability Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Saving only branches/tags | Cannot identify source revision at event time | Store full commit SHAs and resolved ref history |
| Merging multiple attempts of a run | Confuses artifacts/logs across executions | Record run ID, attempt, and job ID separately |
| Omitting workflow revision | Unknown which pipeline logic executed | Store workflow file SHA, reusable workflow, and action SHAs |
| Relying on action tags | Unknown what code actually downloaded | Determine resolved commit SHA or mark unknown |
| Omitting runner ID/image | Misses shared hosts or modified images | Collect runner identity, group, image digest, and lifecycle |
| Cache keys based only on branch | Cannot identify writer or trust level | Capture cache key, scope, writer/reader run, and content digest |
| Treating cache hit as clean cache | May consume poisoned data | Verify writer, integrity, and rebuild if untrusted |
| Relying on artifact name/version | Confuses distinct contents | Use digest and producer run/job links |
| Resolving only current tags | Loses tag movement history | Use registry audits and historical deployment records |
| Skipping downstream consumer trace | Misses services that deployed suspicious artifacts | Query pull events, deployment IDs, and runtime digests |
| Running suspicious artifacts/caches to test | May trigger malware or leak credentials | Analyze in an isolated, read-only sandbox |
| Omitting chain of custody | Hard to prove evidence was unaltered | Record source, collector, timestamp, checksum, and access history |

## 21. Checklist for Identifying Related Commits, Runs, Caches, and Artifacts

- [ ] Repository ID, event, actor, ref, head/base/merge SHA, and checkout SHA are recorded.
- [ ] Workflow path/revision, reusable workflow SHA, action SHA, and container digest are identified.
- [ ] Run ID, attempt, job ID, step, runner ID, and timestamps are recorded separately.
- [ ] Runner group, image digest, ephemeral/persistent state, workspace, and cache scope are identified.
- [ ] Commit diffs covering workflows, build scripts, dependencies, Dockerfiles, and deployment configs are reviewed.
- [ ] Cache keys, writer/reader runs, trust levels, lockfiles, and related contents/digests are traced.
- [ ] Artifact ID/name/type, producer run/job, digest, registry URI, and tag history are recorded.
- [ ] Provenance subject, source, builder, run ID, and materials are verified.
- [ ] SBOMs, test/scan reports, signatures, and approvals bind to the right digest or source snapshot.
- [ ] Registry push/pull/delete/retag events and principals are inspected.
- [ ] Downstream workflows, consumers, environments, resource IDs, and deployed digests are identified.
- [ ] Timeline includes source timestamps, timezones, collectors, and confidence levels.
- [ ] Links are tagged confirmed/corroborated/suspected/unknown/ruled out.
- [ ] Evidence is exported read-only, hashed, with source and chain of custody recorded.
- [ ] Suspicious caches/artifacts are never run on runners holding credentials or production access.
- [ ] Log/retention gaps and unverified hypotheses have assigned owners.

## 22. Turning Traceability Results into Containment Decisions

Once the initial relationship chain is constructed, the incident team can pinpoint appropriate choke points. If a suspicious commit only affects one workflow, freeze that workflow/repository. If a cache entry was written by an untrusted job and read by a release job, quarantine the cache and evaluate artifacts built from it. If a digest was deployed, identify the services/environments and decide on blocking promotion, isolating, or rolling back per operational procedures.

Each decision should reference verified identifiers:

- Commit SHA and workflow revision to block.
- Run/job/attempt to cancel or retain.
- Runner ID/pool to drain or isolate.
- Cache key/scope to quarantine or invalidate.
- Artifact digest/tag/package version to block.
- Signer/principal/session to revoke or suspend.
- Deployment ID/environment/service to pause or evaluate.

Do not use vague labels like "latest release" or "team's runner" in containment requests when exact IDs can be determined. If a digest or run ID is unknown, explicitly state `unknown` and assign an owner to query the data source. As scope expands or narrows, update the incident record and notify affected owners.

Tracing commits, runs, caches, and artifacts connects scattered clues into a verifiable chain. Use commit SHAs and workflow revisions to identify executed code; run/job/runner IDs to identify execution environments; cache keys and writer/reader metadata to evaluate reused data; and artifact digests and registry/deployment records to identify published content and where it was consumed. When every link has a source, timestamp, confidence level, and chain of custody, the team can bound the incident accurately, preserve evidence, and make data-driven containment decisions rather than guessing.

# Binding Artifacts to the Source Run Instead of Selecting by Latest Name

In a multi-pipeline model, one workflow may build an artifact and then trigger another workflow to test, sign, promote, or deploy it. If the receiving pipeline simply searches for an artifact named `latest`, `release`, or the newest build on a branch, it can pick up the wrong result from another run. Two builds can run concurrently; a retry can create a new artifact; an untrusted pull request can create an artifact sharing the same name as a release. An artifact name does not identify the exact run that produced the content.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, the receiving pipeline must bind artifacts to the **exact identified and verified source run**. Handoffs must carry the producer run/attempt identifiers, repository, workflow, source commit, and artifact digest. The consumer verifies producer identity, run status, source revision, provenance evidence, and received content before use. If the exact run cannot be verified or the artifact has expired, the pipeline must halt and require explicit handling; it must never automatically switch to the most recent artifact.

## 1. Why Selecting Artifacts by Latest Name Is Dangerous

A name is a human-readable label, not a security identifier. A repository can contain many artifacts with the same name created by different runs, branches, commits, or environments.

Scenarios that commonly cause wrong selections:

- Two runs on the same branch finish out of start order; the older run finishes later and becomes the "latest" artifact by upload time.
- A pull request build and a release branch build produce artifacts with the same name.
- A workflow retry creates a new attempt, yet the consumer downloads the previous attempt's artifact.
- A matrix build generates multiple artifacts for different architectures or configurations; the consumer picks an arbitrary one.
- A release pipeline runs after another build on the same branch and mistakenly grabs the most recently uploaded artifact.
- A user or job has permission to overwrite artifact tags/names.
- The consumer is delayed in the queue; by the time it executes, a newer artifact has appeared and shadowed the artifact from the original trigger.
- Multiple repositories or workflows use the same artifact name in a shared registry or storage bucket.

Consequences can include testing one binary while deploying another, shipping unreviewed code to production, signing the wrong artifact, or generating provenance that mismatches the running content. This is a lineage and trust-boundary failure, not merely a file-selection bug.

## 2. Distinguishing Artifact Name from Source Run Identifiers

A secure handoff must identify both the producer and the artifact. The artifact name can be kept for readability, but the consumer must use immutable or unique identifiers for the run and content.

| Component | Example Information | Role |
|---|---|---|
| CI platform/tenant | Platform, organization, or project | Scopes the run ID namespace |
| Source repository | Repository ID and namespace | Identifies where code came from |
| Workflow/pipeline | Workflow ID and pipeline definition | Identifies the artifact-creation process |
| Workflow revision | Commit of the workflow/pipeline definition file | Identifies the build logic that ran |
| Producer run | Run ID and attempt | Identifies the specific execution |
| Producer job | Job/step ID or matrix key | Identifies the artifact-creating step |
| Source revision | Full commit SHA, PR/ref, and trigger | Identifies the built source code |
| Artifact identity | Artifact ID, package/image name, and version | Identifies the stored object |
| Content digest | SHA-256 or OCI digest | Identifies the exact content |
| Provenance | Attestation referencing digest and builder | Proves origin and build process |

A run ID is only meaningful within its corresponding platform, project/repository, and workflow scope. Store these fields together. On systems with run attempts, store the attempt as well because a rerun can produce different outputs even when the base run ID remains unchanged.

## 3. Passing Producer Identifiers Through the Handoff Event

The receiving pipeline should obtain producer identifiers from an event or handoff record created by a trusted system. Do not query the latest run by branch or workflow name after the consumer starts.

A minimal handoff event should contain:

- Producer's CI platform and repository ID.
- Workflow/pipeline ID permitted to produce the artifact.
- Run ID, attempt, and job/artifact ID that created the output.
- Full source commit SHA and associated ref/trigger.
- Artifact name for display, alongside the digest for content verification.
- Producer run result and completion timestamp.
- Provenance/attestation reference and digest if available.
- Handoff/event identifier for the consumer to prevent wrong or duplicate processing.

The consumer must verify that the event came from the platform or an authenticated channel. If a user can pass an arbitrary `run_id` via manual input, the consumer must re-verify repository, workflow, trigger, source revision, and the requester's permissions. Never trust a payload solely because it is syntactically valid.

## 4. Verifying the Producer Before Downloading Artifacts

Before accessing artifact storage, the consumer must verify that the producer run came from a trusted source and satisfies handoff conditions.

Checks to perform:

1. CI platform, organization/project, and repository ID match the allowlist.
2. Workflow ID and workflow definition revision match the approved process.
3. Trigger is valid, e.g., push to a protected branch or verified release tag.
4. Run conclusion is successful; required jobs have completed.
5. Run ID and attempt match the handoff event.
6. Source commit SHA matches the revision expected by the consumer or specified by approval.
7. Pull requests from forks or untrusted sources are not accepted as release producers.
8. Builder identity and provenance satisfy policy if the artifact will be signed, promoted, or deployed.

Do not check only `conclusion=success`. A workflow can succeed while running from an untrusted branch, with a modified workflow definition, or with skipped security jobs. The consumer must verify identity, revision, and applicable release conditions.

## 5. Selecting Artifacts by Exact Run ID and Attempt

Once the producer is verified, the consumer downloads the artifact from the exact run/attempt designated by the event. If the platform API supports artifact IDs, use the artifact ID together with the run ID; if it only supports names, scope the query to the exact run and verify the returned result is unambiguous.

- Do not call APIs like "download latest artifact for branch" in release pipelines.
- Do not search for artifacts globally by name while ignoring the source repository or workflow.
- Do not arbitrarily pick the first/last item when an API returns multiple artifacts sharing a name.
- Verify the artifact belongs to the exact run ID, attempt, and producer job.
- Verify the artifact is unexpired, unrevoked, and matches the expected output type.
- Compute the content digest after download and compare it with the digest in the handoff/provenance.
- If the artifact no longer exists, fail explicitly; require the producer to rebuild and issue a new handoff.

CI platforms represent run attempts and artifact IDs differently. Use official APIs and record the exact identifiers returned by the platform. Do not infer attempts from timestamps or artifact names.

## 6. Binding the Source Commit to the Triggering Event

The consumer must verify that the artifact was built from the exact revision the downstream event intends to process. For example, if a deploy workflow is triggered by release commit `A`, the artifact producer must have source commit `A` or a revision permitted by release policy.

- Compare the commit SHA in the handoff against the commit SHA of the downstream event.
- For pull requests, distinguish head SHA, merge SHA, and the actual commit built.
- For tags, verify the tag points to an approved commit; do not trust the tag name alone.
- For merge queues or generated merge commits, record the actual source tree revision built.
- If the producer builds multiple targets from the same commit, bind each digest to its specific platform/target.
- If source changes after the artifact is created, require a fresh build rather than reusing an older artifact by name.

Do not use a branch name like `main` as sole proof. The branch can advance between the time the producer runs and the time the consumer starts.

## 7. Restricting Artifact Access Between Pipelines

The receiving pipeline typically only needs read access to a single artifact from a specific producer. It does not need administrative permissions across the whole registry or read access to all repositories.

- Grant read-only permissions to the required repository/artifact.
- Scope tokens by project, repository, workflow, or resource if supported by the platform.
- Use workload identity/OIDC and short-lived credentials instead of long-lived personal access tokens.
- Bind issuer, audience, repository, workflow, and environment in trust policies.
- Do not pass registry write tokens or deploy tokens from producer to consumer.
- Separate permissions for artifact download, signature verification, re-signing, promotion, and deployment.
- Audit artifact reads, run queries, report downloads, and registry accesses.

If a consumer must access another repository, identify owners clearly and approve the trust relationship. Do not open organization-wide access just to download one artifact.

## 8. Handling Retries, Re-runs, and Concurrency

Retries make the concept of "source run" require greater precision. One run can have multiple attempts; different attempts can yield different artifacts due to changing dependencies, runners, caches, or external inputs.

Rules to apply:

- Handoffs must record the exact run ID and attempt.
- Each attempt produces an artifact with its own ID/digest; avoid overwriting shared artifact names.
- Consumers only use the attempt specified by the event or approval.
- If a new attempt is accepted, the producer issues a new handoff; never silently mutate the old handoff.
- If a run is canceled or fails, the consumer must not use partial artifacts from that attempt.
- When multiple runs execute on the same branch, the consumer must not infer the right run by completion or upload time.
- Preserve the relationship between original run, attempts, artifacts, and events for investigation.

Concurrency controls can prevent two releases from writing to the same tag simultaneously, but do not replace producer identification. Even if pipelines are serialized, digests must still be linked to exact runs/attempts.

## 9. Handling Matrix Builds and Multiple Output Artifacts

Matrix builds can produce separate artifacts per operating system, architecture, runtime, or feature set. If artifacts share names, the consumer may download the wrong target or retrieve only part of the output.

- Assign distinct artifact identities per matrix key/target.
- Record platform, architecture, compiler/toolchain, and build flags in a manifest.
- Generate an aggregate manifest listing all expected outputs and their digests.
- The consumer verifies the received artifact set is complete, with none missing or duplicated.
- Select targets according to the destination environment, not API return order.
- If a step merges/packages multiple artifacts, record input digests and output digest.
- Do not combine artifacts from different producer runs unless permitted by policy and explicitly recorded in the manifest.

For example, a release requiring both `linux/amd64` and `linux/arm64` images: the handoff must include each image's digest and the aggregate index/manifest digest if created. The consumer verifies both targets before promoting.

## 10. Trust Boundaries When Artifacts Originate from Pull Requests or Forks

Artifacts produced by pull requests from forks or untrusted branches are untrusted data. A downstream pipeline may run with higher privileges than the producer, so downloading an artifact and executing scripts, binaries, or test packages can create a privilege escalation path.

- Do not execute PR/fork artifact contents in jobs holding secrets, registry write tokens, signing keys, or deploy permissions.
- If artifact inspection is necessary, use ephemeral, sandboxed runners without sensitive credentials.
- Do not use artifacts as configuration scripts for trusted workflows.
- Validate archive paths, symlinks, special files, and sizes before extraction.
- Separate data receipt/inspection jobs from signing, publishing, or deploying jobs.
- Allow only artifacts from protected branches or release workflows into the release flow.
- If PR results must be sent to a central system, treat reports as untrusted data and validate structure before uploading.

Be especially cautious with workflows triggered after a PR workflow finishes. Downstream runs may receive elevated default tokens or permissions. Verify the source run and never execute PR contents in a privileged context.

## 11. Verifying Digest, Signature, and Provenance After Download

Even when an artifact is downloaded from the right run, its contents must still be verified. Access to the right source does not guarantee the file was not modified or replaced.

1. Download the artifact by verified run ID/attempt/artifact ID.
2. Verify the registry/storage source and returned metadata.
3. Compute the digest of the received file or package.
4. Compare the digest against the handoff manifest and provenance subject.
5. Verify signature/attestation against an independent trust root.
6. Check repository, commit, workflow, and builder claims in provenance.
7. Check SBOM, scan results, and security gates bound to that exact digest.
8. Only proceed to the next step after all conditions pass.

If an artifact is repackaged or converted across registries, store source and destination digests along with transformation evidence. Never treat a transformed artifact as the same content solely because name or version match.

## 12. Verifiable Handoff Manifest

The producer should generate a manifest describing the artifact and the run that built it. The manifest is stored with the artifact or sent over an authenticated handoff channel; the consumer verifies the manifest signature or digest before trusting its fields.

Conceptual JSON example:

```json
{
  "handoff_id": "<unique-event-id>",
  "producer": {
    "platform": "ci.example.invalid",
    "repository_id": "<repository-id>",
    "workflow_id": "release-build",
    "workflow_revision": "<workflow-commit-sha>",
    "run_id": "<producer-run-id>",
    "attempt": 1,
    "job_id": "build-linux-amd64",
    "conclusion": "success"
  },
  "source": {
    "commit": "<full-source-commit-sha>",
    "ref": "refs/heads/main",
    "trigger": "push"
  },
  "artifact": {
    "id": "<artifact-id>",
    "name": "service-api-linux-amd64",
    "digest": "sha256:<artifact-digest>",
    "platform": "linux/amd64"
  },
  "evidence": {
    "provenance": "<attestation-reference>",
    "sbom": "<sbom-reference>",
    "security_gate": "passed"
  }
}
```

Values in angle brackets are placeholders. Real manifests require schema/version, timestamps, evidence digests, and appropriate signatures/attestations. Do not accept `conclusion`, `repository_id`, or `digest` merely because they appear in JSON; the consumer must cross-check them with platform APIs and trust policy.

## 13. Example Exact-Run Artifact Selection

The YAML below expresses conceptual configuration intent:

```yaml
handoff:
  producer:
    repository_id: approved-source-repository
    workflow_id: release-build
    run_id: event.producer_run_id
    attempt: event.producer_attempt
    source_commit: event.source_commit
  artifact:
    artifact_id: event.artifact_id
    expected_digest: event.artifact_digest
  validation:
    require_successful_run: true
    require_protected_source: true
    require_workflow_allowlist: true
    require_commit_match: true
    verify_digest: true
    verify_provenance: true
  selection:
    mode: exact-producer-run
    allow_latest_fallback: false
```

This is not the schema of a specific CI platform. In real workflows, obtain run ID/attempt from verified event context or a signed handoff record. When calling an artifact download API, pass the exact run ID and artifact ID per platform documentation, then verify the response. Never replace `event.producer_run_id` with a query for the branch's latest run.

In GitHub Actions using `workflow_run`, `github.event.workflow_run.id` represents the triggering source run; additionally verify repository, workflow, conclusion, head SHA/ref, and the corresponding attempt/artifact. Never treat `workflow_run` as proof that an artifact from a PR is trustworthy or safe to execute.

## 14. Handling Missing, Expired, or Mismatched Artifacts

When the artifact from the exact run is no longer accessible, do not look for the nearest artifact as a substitute. Distinguish these cases:

- **Artifact past retention:** require the producer to rebuild from the verified revision, generating a new digest and handoff.
- **Run failed/canceled:** do not use partial outputs; re-run the producer per procedure.
- **Artifact ID does not exist:** inspect handoff, access rights, and deletion history; do not guess by name.
- **Digest mismatch:** quarantine the file, preserve logs, and investigate origin/transport/cache.
- **Missing provenance or invalid signature:** halt promotion/deployment until valid evidence exists.
- **Source commit mismatch:** determine which event/producer is wrong; create a new handoff bound to the right revision.
- **Multiple artifacts sharing a name:** use artifact ID and digest; if indistinguishable, fail closed.

Never automatically switch to an artifact from another run just to keep the pipeline going. If an emergency exception is required, it must have approval, scope, justification, specific digest, and expiration; exceptions must never become default fallbacks.

## 15. Linking Handoffs to Promotion and Deployment

The consumer must preserve lineage from the producer through subsequent stages:

- Record producer run/attempt, source commit, and artifact digest in deployment requests.
- Verify the digest before promoting to the next registry or environment.
- Use the same digest across staging and production if no content transformation occurs.
- If signing or repackaging creates new content, record the new digest and its relationship to the input digest.
- Store consumer run ID, workflow revision, actor, approval, and outcome.
- Record the actual digest pulled/run at runtime, not just the version label.
- On rollback, reference a verified artifact digest and its corresponding producer run.

This enables bidirectional traceability: from a deployment one can find the producer run and commit; from a producer run one can tell which artifacts were promoted or deployed.

## 16. Example Secure Handoff Flow

```mermaid
flowchart TD
    A[Producer workflow builds source commit] --> B[Create artifact and compute digest]
    B --> C[Create signed handoff manifest]
    C --> D[Emit authenticated producer event]
    D --> E[Consumer validates repository/workflow/run/attempt]
    E --> F[Check source commit and producer conclusion]
    F --> G[Download artifact by exact run and artifact ID]
    G --> H[Verify digest, signature and provenance]
    H --> I{All checks pass?}
    I -->|No| J[Stop and quarantine; investigate]
    I -->|Yes| K[Run consumer checks and policy gates]
    K --> L[Promote/deploy exact digest]
    L --> M[Record producer and consumer run linkage]
```

Consumer events and manifests must be protected against spoofing. If the system uses a queue or event bus, authenticate the producer, enforce anti-replay where needed, and store correlation IDs linking events to downstream executions.

## 17. Checklist for Binding Artifacts to the Right Producer Run

- [ ] Handoff carries CI platform, project/repository ID, workflow ID, and workflow revision.
- [ ] Run ID, attempt, job/artifact ID, and source commit SHA are explicitly passed.
- [ ] Consumer gets identifiers from a verified event/manifest, never querying `latest`.
- [ ] Producer repository, workflow, trigger, ref, and conclusion are checked against allowlists.
- [ ] Source commit matches the revision the downstream intends to process.
- [ ] Artifact is downloaded from the exact run/attempt and artifact ID; never chosen by global name.
- [ ] Content digest is recomputed and compared against handoff/provenance.
- [ ] Signature, provenance, SBOM, and security gates reference the exact digest.
- [ ] Matrix outputs have per-platform/target identities and an aggregate manifest.
- [ ] Retries/re-runs have distinct attempts; artifacts from other attempts are not misused.
- [ ] Artifacts from untrusted PRs/forks are never executed in privileged jobs.
- [ ] Consumer uses read-only permissions and short-lived credentials scoped to the exact repository/artifact.
- [ ] Expired artifacts or missing evidence halt the pipeline; never fall back to latest.
- [ ] Promotion/deployment stores producer run, consumer run, and actual digest linkage.
- [ ] Audit events exist for download, verification, rejection, exceptions, and deployment.

## 18. Records to Retain for Auditing

For each handoff, retain:

1. **Event:** handoff/event ID, emitter, timestamp, correlation ID, and event authentication.
2. **Producer:** CI platform, repository ID, workflow ID/revision, run ID, attempt, job, and conclusion.
3. **Source:** commit SHA, ref, trigger, PR/review, and source trust status.
4. **Artifact:** artifact ID, name, type, version, digest, platform, and storage location.
5. **Evidence:** manifest, signature, provenance, SBOM, scan result, and digest of each evidence item.
6. **Consumer:** workflow/run/attempt, workload identity, access permissions, and verification decision.
7. **Outcome:** download success/failure, actual digest, rejection reason, quarantine, or exception.
8. **Intake/release:** promotion record, approver, environment, deployment ID, and runtime digest.
9. **History:** retries, expired artifacts, superseding handoffs, policy changes, and manual actions.

Review whenever changing CI platforms, artifact APIs, event triggers, matrix strategies, or retention policies. A secure handoff must specify exactly which artifact was created by which producer run, from which commit, and on which attempt; the consumer must verify those relationships before use. Latest name is merely a display convenience, not a release artifact selection mechanism.

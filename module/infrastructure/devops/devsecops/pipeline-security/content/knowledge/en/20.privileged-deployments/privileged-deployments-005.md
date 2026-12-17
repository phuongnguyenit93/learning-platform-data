# Accepting Artifacts Only from Verified Sources and Runs

Deployment jobs often hold permissions to modify production environments, update images, run migrations, or adjust infrastructure. If a job merely downloads a file with the right name, a familiar image tag, or a package uploaded by an earlier workflow, it could deploy an artifact built from an unreviewed pull request, a modified workflow, an untrusted runner, or a failed run. Branch names, workflow names, and a "build succeeded" status displayed in file metadata are insufficient to prove origin.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, deployments must only accept artifacts when source, workflow, run, builder, digest, and mandatory security gates can be verified. Decisions must rely on identities issued by the CI control plane and signed attestations, cross-checked against the target environment's policy. Artifacts must be referenced by immutable digest; approvals must bind to that exact digest. Deployment jobs must never select a mutable tag or rebuild contents after verification.

## 1. Why Must Deployments Verify Source and Run?

Artifacts can originate from many sources within the same repository:

- Pull requests from forks or untrusted contributors.
- Development branches or unprotected branches.
- Experimental workflows with permissions and runners different from the release workflow.
- Workflow dispatches triggered by users with arbitrary inputs.
- Scheduled jobs or reusable workflows whose revisions changed.
- Reruns or different attempts than the approved run.
- Self-hosted runners that may have been altered or shared across trust tiers.
- Registry tags overwritten after scanning or approval completed.

If a deployment only checks package name/version or tag, an improper artifact can be placed under the same name. If a job verifies provenance without verifying run and workflow, a valid attestation from an experimental workflow could still be used for production. If approval binds only to a release ticket without binding to a digest, contents can be swapped after reviewer inspection.

Controls at deployment are the final defense before an artifact affects an environment. They must independently verify critical conditions rather than trusting producer-supplied metadata.

## 2. Defining Permitted Artifact Sources

Before writing policy, define valid sources for each service and environment. "Same organization" or "same repository" is usually too broad.

A valid source can be defined by:

- Immutable repository/project ID from the source provider, not just display name.
- Organization or tenant owning the repository.
- Protected branch or tag and corresponding protection rules.
- Exact commit SHA that was reviewed and accepted.
- Workflow file path, workflow identity, and reviewed revision.
- Reusable workflows/actions pinned to approved commits or digests.
- Permitted events/triggers, such as protected pushes or release events.
- Builder identity or runner pool belonging to the appropriate trust tier.
- Environment and approval policy governing the release.

Policies should allow specific sources per service. For example, `service-api` production only accepts artifacts from a registered repository ID, a revision-pinned protected release workflow, a protected tag or approved commit, and a dedicated builder pool. Never accept an artifact merely because the package name matches the service.

If a repository is renamed, transferred across organizations, or changes ownership, update policies based on ID and re-verify. Do not automatically extend trust just because the new URL or repository name resembles the old one.

## 3. Verifying Workflow and Run Identity

A workflow named `release.yml` does not inherently prove it is a trustworthy release workflow. Attestations and the CI control plane must report which workflow ran, from which revision, and under what context.

Attributes to verify:

| Attribute | Purpose |
|---|---|
| Repository/project ID | Identify exact code source |
| Source commit SHA | Identify built revision |
| Ref and ref protection | Confirm branch/tag falls under protected policy |
| Event/trigger | Distinguish push, release, pull request, dispatch, or schedule |
| Workflow identity/path | Identify workflow responsible for producing artifact |
| Workflow revision | Verify reviewed pipeline definition |
| Reusable workflow/action revision | Avoid dependence on mutable versions |
| Run ID and attempt | Link artifact to the exact run and attempt |
| Run conclusion | Confirm run completed successfully per CI control plane |
| Job identity and permissions | Identify which job built the artifact and what permissions it held |
| Builder/runner identity | Confirm execution environment matches trust policy |

Deployments must inspect both attestations and independent CI control-plane data when required by policy. A producer could write a run ID into metadata itself; only the control plane confirms that run exists, which repository and workflow revision it belonged to, whether it succeeded, and under which event it executed.

### 3.1. Reruns and Attempts

A run may be rerun after a failure or after fixing a step. Never assume all attempts of the same run ID produce the same artifact. Bind evidence to a specific attempt, specific digest, and specific timestamp.

If a CI provider exposes only the run ID without attempt in attestations, supplement metadata from the control plane or use a unique execution identity per attempt. Deployment must know precisely which artifact was checked and approved; never select "the latest artifact of the run" if multiple attempts can exist.

## 4. Verifying Source Revision and Review Status

Branch names can move; commit SHAs identify specific contents. Deployment policies must verify:

- Commit SHA in provenance matches the commit recorded by the CI control plane.
- Commit belongs to a permitted repository.
- Ref at build time was a protected ref per policy.
- Commit satisfied review, status check, and merge policy requirements.
- Workflow definition at that commit was reviewed and did not originate from an unaccepted change.
- Submodules, generated sources, or secondary repository sources are also recorded if they affect the artifact.

Do not infer a commit was reviewed solely because the artifact was built from `main`. Verify branch protection and merge status at build time. For release tags, check which commit the tag points to, whether the tag is protected/signed per policy, and whether the tag moved after creation.

## 5. Binding Artifacts to the Final Digest

Artifacts must be identified by the digest of the actual content to be deployed. Filenames, versions, package coordinates, or image tags are only human-readable references and can change.

Process:

1. Producer completes all build, packaging, embedded signing, and finalization steps.
2. Compute the digest of the final package/image.
3. Generate provenance/attestation with that digest as the subject.
4. Publish the artifact to a controlled registry.
5. Deployment fetches the exact object by digest.
6. Deployment or verifier recomputes the digest and compares against the subject in evidence.
7. Record the actual digest in the deployment record.

For OCI images, use the deployed manifest or index digest, not just tags like `stable` or `latest`. For archives, installers, or binaries, use the final file hash. If a registry or promotion service repackages an artifact, the new digest requires new evidence or a verifiable transformation statement.

Never rebuild inside a deployment job and reuse provenance from a previous build. A new build produces a new digest and must re-run gates, signing, and provenance generation for that exact artifact.

## 6. Verifying Provenance and Signatures Against Trust Policy

A valid signature on an attestation is not enough. Verifiers must check:

- Signature is valid under an approved trust root.
- Issuer and signer identity are authorized to produce provenance for the service/environment.
- Subject digest matches the artifact being fetched.
- Repository, commit, ref, event, and workflow revision satisfy policy.
- Builder identity belongs to an allowed pool or service.
- Critical materials/dependencies are recorded and do not violate policy.
- Invocation/parameters contain no prohibited configurations or inputs.
- Timestamps, certificates, and revocation status are valid.
- Attestation was not issued from a test job, pull request, or untrusted runner.

A signature proves the statement was signed by a specific identity and remained intact under the signing mechanism. It does not prove the signer had authority, that source was reviewed, or that the artifact has no vulnerabilities. Trust policy must define which signers are allowed to produce which types of evidence.

If mandatory provenance is missing, subject digests mismatch, or the signer is unauthorized, deployment must fail closed or quarantine the artifact. Never skip checks merely because a registry artifact has the expected name.

## 7. Checking Security Gates Bound to the Exact Artifact

Deployment should verify that mandatory gates ran against the same digest:

- Vulnerability scan using SBOM/inventory of the final artifact.
- Malware/file scan on the final package/image.
- Secret scan to prevent packaged credentials.
- License/policy checks on actual components.
- Signature and provenance verification.
- Package structure, image configuration, and runtime policy checks.
- Required test/quality gates by service type.
- Approval/change record for the target environment.

Each result must record input digest, scanner/tool version, policy version, timestamp, and decision. Scan results of an intermediate binary do not automatically apply to a signed-embedded or repackaged package. If the digest changes after a gate, re-run affected checks.

A generic "pipeline green" status is insufficient if individual gates cannot be traced back to the exact artifact. Deployment verifiers must confirm all evidence records reference the same digest and remain valid under policy.

## 8. Binding Approvals to Digest, Environment, and Time

Approval is a decision authorizing a specific action. If an approval merely records "approved release version 2.4," contents could change after reviewer inspection.

Approval records should link:

- Artifact digest and package/image coordinates.
- Source commit and provenance reference.
- Target environment, such as staging or production.
- Change/request ID and deployment scope.
- Approver or approval group.
- Timestamp, policy version, and pre-approval check results.
- Deployment window or expiration conditions if applicable.

If artifact digest, environment, or scope changes, the old approval does not automatically apply. For emergency deployments, break-glass procedures must have a separate identity, justification, validity limit, auditing, and post-event review.

## 9. Separating Build Identity from Deployment Identity

Builders create artifacts; deployment identities introduce verified artifacts into environments. Separating these two roles reduces the chance a compromised build job can self-release or deploy directly.

**Builder identity** typically has permissions to:

- Read approved sources and dependencies.
- Create artifacts in build/test or release candidate areas.
- Submit provenance/attestations to evidence stores per policy.
- Hold no permissions to modify production or grant deploy privileges.

**Deployment identity** typically has permissions to:

- Read released artifacts by digest.
- Read provenance, signatures, SBOMs, and gate results.
- Request evaluation from verifiers/policy engines.
- Deploy exact artifacts into exact environments.
- Hold no permissions to modify artifacts or alter evidence.

Do not use a single shared service account that builds, signs, promotes, and deploys without clear privilege boundaries. If a platform requires an orchestrating workflow, separate jobs and assign identities per step, using short-lived tokens and least privilege.

## 10. Controlling Deployment Workflow Inputs and Triggers

Deployment workflows often accept inputs like package name, digest, environment, version, or release channel. If these values come directly from pull requests, unauthenticated webhooks, or unauthorized users, the workflow can be steered toward out-of-policy artifacts or environments.

Controls:

- Accept permitted triggers only from protected refs, release events, or authenticated deployment controllers.
- Authenticate requesters and verify environment deployment authority.
- Never trust input artifact coordinates/digests without querying and verifying them against control-plane sources.
- Allowlist repositories, package namespaces, registries, and environments.
- Validate digest format and reject mutable tags when policy mandates digests.
- Never use string interpolation of untrusted inputs inside shell commands.
- Prevent pull requests from altering environment protections or deployment policies.
- Record actor, event, normalized inputs, and policy decisions.

If a workflow uses reusable workflows or actions to deploy, pin revisions and verify publication sources. An action invoked by a mutable tag can alter behavior without editing the repository's workflow.

## 11. Verification Order Before Issuing Deployment Credentials

Never grant production credentials immediately when a job starts and then inspect the artifact afterward. Perform unprivileged verification steps first:

1. Authenticate actor, event, repository, and environment request.
2. Look up the run/job in the CI control plane.
3. Verify source ref, commit, workflow revision, run conclusion, and attempt.
4. Fetch artifact by digest from an allowed registry.
5. Verify digest, signature, provenance, and builder identity.
6. Verify SBOMs, scan results, policy, and approvals bound to the digest.
7. Verify deployment target and identity permissions.
8. Only after policy passes, issue short-lived deployment tokens/credentials.
9. Deploy by digest and record the deployment record.
10. Revoke tokens/sessions upon completion or job failure.

Credentials can be issued via workload identity/OIDC with bound audiences and subjects. Never store long-lived tokens in workspaces or artifacts. If any gate fails, the job must not receive production write permissions.

## 12. Pre-Deployment Verification Policy Example

The snippet below is pseudocode describing conditions; field names and APIs must be mapped to the actual CI provider, attestation format, and deployment platform.

~~~text
INPUT:
  requested_environment
  artifact_digest
  producer_run_reference

REQUIRE:
  request.actor is authorized for requested_environment
  request.event is an allowed deployment trigger
  producer_run exists in the CI control plane
  producer_run.repository_id is the approved repository
  producer_run.conclusion == SUCCESS
  producer_run.source_commit == attestation.source_commit
  producer_run.workflow_revision is approved
  producer_run.ref is protected and allowed
  producer_run.event_type is allowed for release
  producer_run.attempt matches the artifact evidence
  artifact_digest == attestation.subject.digest
  signature verifies under the approved trust policy
  attestation.builder_identity is approved
  required materials and security gates reference artifact_digest
  approval.artifact_digest == artifact_digest
  approval.environment == requested_environment

ONLY THEN:
  issue short-lived deployment identity
  deploy artifact by immutable digest
  record actual deployed digest and result
OTHERWISE:
  deny deployment and preserve verification evidence
~~~

This is a logical model, not a runnable command. Define how to handle reruns, multiple attestations, multi-platform manifests, certificate revocations, and policy versions. When a mandatory field is missing or unverifiable, never guess values.

## 13. Digest-Based Deployment Workflow Example

The YAML example below illustrates separating verification from deployment. Actions and commands are placeholders; use reviewed tools, pin revisions, and enforce policies in an independent service.

~~~yaml
jobs:
  verify:
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify producer run and artifact evidence
        run: ./ci/verify-deployment-input.sh
        env:
          ARTIFACT_DIGEST: INPUT_ARTIFACT_DIGEST
          PRODUCER_RUN_ID: INPUT_PRODUCER_RUN_ID

  deploy:
    needs: verify
    environment: production
    permissions:
      id-token: write
    steps:
      - name: Obtain short-lived deployment identity
        run: ./ci/exchange-deployment-identity.sh
      - name: Deploy verified image
        run: ./ci/deploy-by-digest.sh
        env:
          IMAGE_REF: registry.example.invalid/service@INPUT_ARTIFACT_DIGEST
~~~

This example only holds if `verify-deployment-input.sh` checks inputs against the CI control plane, attestations, registry, and approvals; verification outcomes cannot be altered by untrusted jobs; and the deployment identity is granted only after policy passes. In practice, pass verification results via integrity-protected outputs or a policy service rather than relying on environment variables modifiable by the same job.

Never accept `producer_run_id` or `artifact_digest` from arbitrary inputs and trust them blindly. Validate that the run ID belongs to an allowed repository/workflow/ref and that the artifact digest is the actual output of the corresponding attempt.

## 14. Handling Invalid Sources or Runs

Cases requiring rejection or quarantine:

- Artifact built from a pull request/fork when production accepts only protected release workflows.
- Repository ID, commit, or workflow revision does not match the allowlist.
- Run failed, was canceled, or the attempt is not the attempt that built the approved artifact.
- Builder identity is not in the trust policy or runner integrity is unverified.
- Attestation missing, signature invalid, signer unauthorized, or subject digest mismatched.
- Artifact fetched via mutable tag and actual digest cannot be determined.
- Scan/SBOM/provenance references a different digest.
- Approval is bound to a different digest or environment.
- Artifact was copied/repackaged after gates without new evidence.
- Deployment input or trigger came from an unauthorized actor/event.

When rejecting:

1. Do not issue, or immediately revoke, deployment credentials if already issued.
2. Record reason, policy rule, run ID, digest, and related evidence.
3. Quarantine the artifact if signs of tampering or unknown origin exist.
4. Notify workflow/build owners and security teams per policy.
5. Investigate if discrepancies indicate a compromised runner, registry, or identity.
6. Require rebuilding or regenerating valid evidence from a trusted source.

Never create exceptions merely to avoid disruption. If a break-glass process exists, it requires an authorized decision-maker, very narrow scope, expiration, mitigations, and post-deployment auditing.

## 15. Recording Deployments for Auditability

After deployment, you must know exactly which artifact ran and who authorized the action. Deployment records should include:

- Service, environment, and deployment target.
- Artifact/package/image coordinates and actual digest.
- Source repository ID, commit SHA, and workflow revision.
- Producer run ID, attempt, job ID, and builder identity.
- Provenance/attestation reference and signer identity.
- SBOM digest and security gate results/policy version.
- Approval/change request, actor, and timestamp.
- Deployment identity/principal and granted scope.
- Rollout outcome, start/end timestamps, and status.
- Rollback reference if the deployment is reverted.

Send records to an audit system independent of runners and applications. Never record only production tags or version strings. For multi-architecture deployments, record the digest of each actual platform manifest executed or the index digest alongside platform mappings per registry/runtime mechanisms.

## 16. Rollbacks Must Also Use Verified Artifacts

Rollback is another privileged deployment. Do not pull an old image tag and assume it is a trustworthy prior version. Instead:

- Identify the previously running digest from deployment records.
- Verify that artifact still resides in the trusted release registry.
- Verify signatures, provenance, and current policy status.
- Confirm no incident or advisory forbids using that old artifact.
- Bind rollback approval to digest and environment.
- Record the actual digest after rollback.

If the previous artifact lacks evidence or was revoked, build/release a verified fix rather than reusing an opaque tag.

## 17. Detecting Deployments of Artifacts from Invalid Sources

Monitor for:

- Deployments lacking a producer run ID or provenance reference.
- Run IDs that do not exist or belong to another repository/workflow.
- Production deploys receiving artifacts from pull requests/forks or unprotected branches.
- Mismatches between digests in attestations, registries, and deployment records.
- Artifacts signed by unauthorized signers or unknown builders.
- Approvals not referencing actual digests.
- Deployment identities issued before gates completed.
- Mutable workflow/action revisions used in release paths.
- Tags moved after approval or artifacts overwritten.
- Deployment records missing commit, run attempt, or actor.

Set alerts for rejected deploys, mismatches, or missing evidence. If a deployment succeeded but an invalid source is discovered later, identify the running digest, isolate further permissions, and open an incident per procedure.

## 18. Checklist for Accepting Artifacts Only from Verified Sources and Runs

- [ ] Repository/project ID, source commit, and ref are verified from trusted sources.
- [ ] Branch/tag protection and review status satisfy policy.
- [ ] Workflow identity, path, revision, and reusable workflow/action revisions are pinned.
- [ ] Events/triggers are permitted; pull requests/forks cannot release to production.
- [ ] Run ID, attempt, job, and conclusion are verified via the CI control plane.
- [ ] Builder/runner identity belongs to an accepted trust tier.
- [ ] Artifacts are fetched by immutable digest, with digests recomputed/reconciled.
- [ ] Signatures and provenance have permitted signer identities and matching subject digests.
- [ ] SBOMs, scan results, and security gates reference the exact final digest.
- [ ] Approvals bind to artifact digest, environment, and change scope.
- [ ] Build identity and deployment identity are separated; deploy privileges granted only post-gate.
- [ ] Deployments use digests, without rebuilding or picking mutable tags after verification.
- [ ] Deployment tokens/credentials are short-lived, narrowly scoped, and revoked after the job.
- [ ] Deployment records capture actual digest, producer run, commit, signer, approver, and actor.
- [ ] Procedures exist to reject, quarantine, investigate, rebuild, and roll back using verified artifacts.

## Conclusion

Privileged deployments should accept only artifacts with verified sources and runs. This requires validating repository ID, commit, ref, workflow revision, event, run/attempt, builder identity, provenance, signature, digest, and security gates against trusted sources. Approvals must bind to specific digests and environments; deployment identities are issued only after policies pass. When deploying by immutable digest and recording both producer run and actual artifact, organizations can trace who built a package, which run produced it, and why the target environment was authorized to receive it. Artifacts lacking evidence or showing mismatches must be rejected/quarantined until verified or rebuilt from a trusted source.

# Simulating Wrong-Source or Post-Approval Modified Artifacts to Verify Blocking

A security gate protects releases only when it verifies the exact artifact about to be consumed. Two frequent failure modes are artifacts built from unauthorized sources/workflows slipping into the release flow, and artifacts modified after authorized approval. Both can happen even when the pipeline reports `success`, version names stay unchanged, or approval records still show valid status.

This hands-on lab constructs an isolated sandbox with synthetic source, text-based artifacts, producer manifests, and approval records. Learners will verify a valid case, simulate a wrong-source artifact, and then modify artifact content post-approval. Each verification step reconciles producer identity, repository/workflow revision, source commit, artifact digest, provenance, policy, and target. The expected outcome is that the pipeline rejects mismatched artifacts, preserves evidence, and never falls back to another artifact.

Within **DEVSECOPS_PIPELINE_SECURITY**, this exercise focuses on trust boundaries from source to artifact and from approval to deployment. All commands create only synthetic data in a lab directory; never use real tokens, production signing keys, production registries, or live deployment environments.

## 1. Lab Objectives

After this lab, learners can:

- Distinguish artifact names/versions from content identity via digests.
- Verify the producer's source commit, ref, repository, and workflow revision.
- Explain why `run success` and self-declared manifests do not prove an artifact is trustworthy.
- Bind artifacts to producer runs/attempts and authenticated provenance.
- Create approval records bound to digest, source, target, and policy revision.
- Detect artifacts built from unapproved sources.
- Detect artifact content modifications after approval was granted.
- Design fail-closed gates, store decision records, and preserve investigative evidence.
- Test both valid paths and missing/conflicting evidence cases.

## 2. Scenario and Assumptions

A team releases an application `service-api`. The build pipeline produces an artifact, the security pipeline verifies provenance and scan results, an approver authorizes release, and the deploy pipeline pulls the artifact for deployment.

The lab simulates two incidents:

1. **Wrong source:** an artifact is built from a commit/branch outside authorized sources. The run may finish successfully, yet the source revision or builder identity violates policy.
2. **Post-approval modification:** an artifact is approved with digest `D0`, then its file content changes to digest `D1`. The legacy approval applies solely to `D0`; the pipeline must reject `D1`.

Lab assumptions:

- `main` is the protected branch allowed to produce release artifacts.
- A build workflow has a reviewed revision.
- Artifacts are simulated text files to make digests easy to observe.
- Producer manifests, provenance, and approval records are stored as illustrative JSON.
- In real systems, provenance and approvals must be authenticated via signatures or trusted data sources; a JSON file written by an untrusted job itself never proves authenticity.

## 3. Verification Flow Diagram

```mermaid
flowchart TD
    A[Protected source revision] --> B[Approved build workflow]
    B --> C[Build artifact and calculate digest]
    C --> D[Create producer provenance]
    D --> E[Verify producer identity and source]
    E --> F[Scan exact artifact digest]
    F --> G[Create approval bound to digest and target]
    G --> H[Recalculate digest before deploy]
    H --> I{Digest and claims still match?}
    I -->|Yes| J[Authorize exact artifact]
    I -->|No| K[Block and preserve evidence]
    J --> L[Deploy exact digest and record result]
```

The gate must recalculate the digest immediately prior to consuming the artifact. Checking only at build time or approval time does not guarantee content stayed intact until deployment.

## 4. Setting Up an Isolated Lab

Choose a temporary directory on a learning machine or dedicated lab runner. Never execute commands inside production repositories or point environment variables at real credentials.

Bash example:

```bash
mkdir -p pipeline-artifact-lab/{source,artifact,evidence,decisions}
cd pipeline-artifact-lab
git -C source init -b main
git -C source config user.name "Pipeline Lab"
git -C source config user.email "pipeline-lab@example.invalid"
```

If your Git version does not support `git init -b`, run `git init` then `git -C source switch -c main`. Ensure `source`, `artifact`, `evidence`, and `decisions` sit inside the lab directory.

Create synthetic source and an approved commit:

```bash
printf 'service=service-api\nversion=1\n' > source/app.txt
git -C source add app.txt
git -C source commit -m "approved lab source"
APPROVED_SHA=$(git -C source rev-parse HEAD)
printf '%s\n' "$APPROVED_SHA" > evidence/approved-source.txt
```

`APPROVED_SHA` is the commit permitted by lab policy. In real systems, allowed revisions must come from release records, protected branches, or independently controlled sources—never from arbitrary caller-supplied inputs.

## 5. Creating a Valid Artifact and Recording Its Initial Digest

Create a text artifact from the approved source:

```bash
printf 'artifact=service-api\nsource_commit=%s\ncontent=' \
  "$APPROVED_SHA" > artifact/service-api.txt
git -C source show "$APPROVED_SHA:app.txt" >> artifact/service-api.txt

APPROVED_DIGEST=$(sha256sum artifact/service-api.txt | awk '{print $1}')
printf '%s\n' "$APPROVED_DIGEST" > evidence/approved-digest.txt
```

On PowerShell, compute SHA-256 using:

```powershell
$ApprovedDigest = (Get-FileHash -Algorithm SHA256 .\artifact\service-api.txt).Hash.ToLowerInvariant()
$ApprovedDigest | Set-Content -NoNewline .\evidence\approved-digest.txt
```

A digest identifies exact content. If a single byte changes, the digest will with overwhelming probability differ. Filename `service-api.txt`, version `1`, or tag `release` cannot substitute for a digest.

## 6. Creating a Producer Manifest for the Valid Run

The manifest describes origin and artifact. Values below are lab fixtures:

```json
{
  "producer": {
    "platform": "ci-lab",
    "repository": "training/service-api",
    "workflow_id": "release-build",
    "workflow_revision": "<approved-workflow-commit>",
    "run_id": "lab-run-001",
    "attempt": 1,
    "job_id": "build"
  },
  "source": {
    "ref": "refs/heads/main",
    "commit": "<APPROVED_SHA>",
    "protected_ref": true
  },
  "artifact": {
    "name": "service-api",
    "path": "artifact/service-api.txt",
    "digest_algorithm": "sha256",
    "digest": "<APPROVED_DIGEST>"
  },
  "builder": {
    "identity": "ci://training/service-api/release-build",
    "trusted": true
  }
}
```

Replace placeholders with the values just generated and save as `evidence/producer.json`. In the lab, you may edit manually to learn how policies compare fields. In real environments, consumers must read claims from attestations signed by a trusted builder identity and verify signatures; `"trusted": true` inside JSON is not proof.

Record the full workflow revision rather than using a branch string like `main` as the workflow version. Producer run ID and attempt distinguish concurrent runs or retries.

## 7. Verifying the Valid Case

Before approval, verify each attribute:

- Repository equals `training/service-api`.
- Workflow ID is `release-build` and revision is allowlisted.
- Run/attempt are unambiguously identified and run conclusion succeeded.
- Trigger/ref is a push on protected `main` per lab policy.
- Source commit matches `APPROVED_SHA`.
- Builder identity matches an authorized workload.
- Recomputed artifact digest matches the manifest digest.
- Required scan/provenance checks returned complete results.

Digest verification command:

```bash
ACTUAL_DIGEST=$(sha256sum artifact/service-api.txt | awk '{print $1}')
EXPECTED_DIGEST=$(cat evidence/approved-digest.txt)
test "$ACTUAL_DIGEST" = "$EXPECTED_DIGEST" && echo "DIGEST_MATCH" || echo "DIGEST_MISMATCH"
```

Expected output: `DIGEST_MATCH`. This is only one part of verification. Source, builder, and policy claims must also be verified before permitting approval.

## 8. Creating an Artifact-Bound Approval Record

Approvals must bind approved content, source, target environment, and policy. Never approve a generic artifact name and let the pipeline download different content under the same name.

Example `decisions/approval.json`:

```json
{
  "approval_id": "lab-approval-001",
  "decision": "approved",
  "subject": {
    "repository": "training/service-api",
    "source_commit": "<APPROVED_SHA>",
    "artifact_digest": "sha256:<APPROVED_DIGEST>"
  },
  "target": {
    "environment": "staging",
    "service": "service-api"
  },
  "policy": {
    "policy_id": "artifact-release-policy",
    "revision": "<policy-commit-sha>"
  },
  "approver": "training-reviewer",
  "approved_at": "<UTC-timestamp>",
  "expires_at": "<UTC-expiry>"
}
```

Replace placeholders with real lab values. In production, approval records require authenticated approver identities, trusted timestamps, audit trails, and tamper protection. Approvals must never reside inside a workspace writable by untrusted build code.

## 9. Simulating a Wrong-Source Artifact

Create an unauthorized branch and modify source:

```bash
git -C source switch -c unapproved-change
printf 'service=service-api\nversion=1\ncontent=unapproved-source\n' > source/app.txt
git -C source add app.txt
git -C source commit -m "unapproved lab change"
UNAPPROVED_SHA=$(git -C source rev-parse HEAD)
```

Build an artifact from the unauthorized source:

```bash
printf 'artifact=service-api\nsource_commit=%s\ncontent=' \
  "$UNAPPROVED_SHA" > artifact/service-api.txt
git -C source show "$UNAPPROVED_SHA:app.txt" >> artifact/service-api.txt
UNAPPROVED_DIGEST=$(sha256sum artifact/service-api.txt | awk '{print $1}')
```

Producer events/attestations for this run must reflect the actual commit and workflow. When reconciled against the release request awaiting approval, policy must detect that `UNAPPROVED_SHA` differs from `APPROVED_SHA` or the ref is unprotected. The outcome must be `REJECT_SOURCE`, even if the build job succeeded and the artifact digest is mathematically valid.

Key takeaway: a digest proves current content; a digest does not by itself prove which source produced that content. Binding to source requires verified provenance and a trusted builder identity.

## 10. Testing False Source Claims in Manifests

An untrusted producer could declare an allowed commit in a manifest even though the artifact actually came from different source. If consumers trust producer-supplied JSON directly, they can be fooled.

In the lab, create a fixture showing mismatch between observed build records and claimed manifest:

```json
{
  "observed_build": {
    "source_commit": "<UNAPPROVED_SHA>",
    "workflow_id": "untrusted-workflow",
    "builder_identity": "user-runner"
  },
  "claimed_provenance": {
    "source_commit": "<APPROVED_SHA>",
    "workflow_id": "release-build",
    "builder_identity": "ci://training/service-api/release-build"
  }
}
```

Consumers must fetch provenance from an independently authenticated source, verify signatures, and compare claims against the CI control plane. If observed producer metadata mismatches the signed attestation, reject. Never permit manifests self-signed by keys generated or chosen by untrusted jobs.

## 11. Simulating Post-Approval Artifact Modification

Return to the valid artifact or restore exact content before running this step. In the lab, simply rebuild the artifact from `APPROVED_SHA` per Step 5 and confirm the digest matches `APPROVED_DIGEST`.

Then simulate a post-approval change:

```bash
printf 'post-approval modification\n' >> artifact/service-api.txt
POST_APPROVAL_DIGEST=$(sha256sum artifact/service-api.txt | awk '{print $1}')
printf 'approved=%s\ncurrent=%s\n' \
  "$APPROVED_DIGEST" "$POST_APPROVAL_DIGEST"
```

Expected result: `POST_APPROVAL_DIGEST` differs from `APPROVED_DIGEST`. The receiving pipeline must return `REJECT_DIGEST_MISMATCH` and refuse to deploy the modified file. Never edit the approval record to match the new digest merely to make the test pass; releasing new content requires producing fresh artifacts, provenance, scans, and approvals.

On PowerShell, re-check using:

```powershell
$CurrentDigest = (Get-FileHash -Algorithm SHA256 .\artifact\service-api.txt).Hash.ToLowerInvariant()
$ApprovedDigest = (Get-Content -Raw .\evidence\approved-digest.txt).Trim()
if ($CurrentDigest -ne $ApprovedDigest) { throw "REJECT_DIGEST_MISMATCH" }
```

## 12. Writing Reference Gate Logic

The gate must enforce layered checks and return explicit rejection reasons. The pseudocode below illustrates the logical order independent of any CI vendor:

```python
def authorize_artifact(event, producer, attestation, artifact_bytes,
                       approval, policy, target):
    verify_event_signature(event)
    verify_attestation_signature(attestation, policy.trusted_builders)

    require(event.repository_id == policy.repository_id, "WRONG_REPOSITORY")
    require(producer.workflow_id in policy.allowed_workflows, "WRONG_WORKFLOW")
    require(producer.workflow_revision in policy.allowed_workflow_revisions,
            "UNAPPROVED_WORKFLOW_REVISION")
    require(producer.run_id == event.run_id, "RUN_ID_MISMATCH")
    require(producer.attempt == event.attempt, "ATTEMPT_MISMATCH")
    require(producer.conclusion == "success", "PRODUCER_NOT_SUCCESSFUL")
    require(producer.source_commit == policy.approved_commit,
            "REJECT_SOURCE")
    require(producer.source_ref in policy.protected_refs, "UNPROTECTED_SOURCE")
    require(attestation.subject_digest == sha256(artifact_bytes),
            "PROVENANCE_SUBJECT_MISMATCH")

    digest = sha256(artifact_bytes)
    require(approval.decision == "approved", "NOT_APPROVED")
    require(approval.artifact_digest == digest, "REJECT_DIGEST_MISMATCH")
    require(approval.source_commit == producer.source_commit,
            "APPROVAL_SOURCE_MISMATCH")
    require(approval.target == target, "APPROVAL_TARGET_MISMATCH")
    require(not approval.expired(), "APPROVAL_EXPIRED")
    require(policy.required_scans_passed(digest), "SECURITY_GATE_INCOMPLETE")

    return "ALLOW_EXACT_DIGEST"
```

In real implementations, `verify_*` functions must use standard SDKs/libraries and managed trust stores. Never write mock signature checks or trust JSON simply because parsing succeeds. Record policy revision and decision reason in the output.

## 13. Test Results Matrix

| Test Case | Variation / Condition | Expected Result |
|---|---|---|
| T01 | Protected source, pinned workflow, valid provenance, matching digest, valid approval | `ALLOW_EXACT_DIGEST` |
| T02 | Source commit outside allowlist | `REJECT_SOURCE` |
| T03 | Unapproved workflow revision | `UNAPPROVED_WORKFLOW_REVISION` |
| T04 | Event run ID/attempt mismatches producer | `RUN_ID_MISMATCH` or `ATTEMPT_MISMATCH` |
| T05 | Builder identity outside trust policy | `UNTRUSTED_BUILDER` |
| T06 | Missing attestation or invalid signature | `PROVENANCE_INVALID` |
| T07 | Artifact digest differs from approval digest | `REJECT_DIGEST_MISMATCH` |
| T08 | Staging approval used for production deploy request | `APPROVAL_TARGET_MISMATCH` |
| T09 | Expired approval | `APPROVAL_EXPIRED` |
| T10 | Required scan timed out or incomplete report | `SECURITY_GATE_INCOMPLETE` |
| T11 | Artifact modified post-approval | `REJECT_DIGEST_MISMATCH` |
| T12 | Event succeeded yet required security job was skipped | `SECURITY_GATE_INCOMPLETE` |
| T13 | Artifact ID belongs to another run despite identical name | `ARTIFACT_PRODUCER_MISMATCH` |
| T14 | Valid artifact subsequently quarantined/revoked | `ARTIFACT_REVOKED` |

Each case must retain input fixtures, decision reason, and supporting evidence. A passing test proves policy enforcement only when it verifies the exact reason code—not merely a generic exit code.

## 14. Sample Decision Record on Rejection

A rejection decision is also evidence to retain. Example record when the digest changed:

```json
{
  "decision_id": "lab-decision-012",
  "decision": "blocked",
  "reason_code": "REJECT_DIGEST_MISMATCH",
  "producer": {
    "repository": "training/service-api",
    "workflow_id": "release-build",
    "run_id": "lab-run-001",
    "attempt": 1,
    "source_commit": "<APPROVED_SHA>"
  },
  "artifact": {
    "artifact_id": "lab-artifact-001",
    "approved_digest": "sha256:<APPROVED_DIGEST>",
    "observed_digest": "sha256:<POST_APPROVAL_DIGEST>"
  },
  "target": "staging",
  "policy_revision": "<policy-commit-sha>",
  "checked_at": "<UTC-timestamp>"
}
```

Records must distinguish the approved digest from the observed digest. Never overwrite old digests or old approvals. To proceed with a release, generate fresh artifacts and decisions.

## 15. Troubleshooting Mismatches and Remediation

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Digest differs immediately after build | Extra metadata, line endings, or files added to artifact | Identify exact bytes hashed and finalize packaging before approval |
| Source SHA mismatch | Built from different branch, different merge commit, or wrong event | Verify checkout revision, trigger, and producer run; rebuild from approved source |
| Provenance subject mismatch | Attestation bound to different digest or artifact altered | Quarantine artifact, verify builder, and regenerate provenance from clean build |
| Workflow revision mismatch | Reusable workflow/action used mutable ref | Pin immutable revisions, review changes, and re-run pipeline |
| Approval target mismatch | Approval bound to staging while request targets production | Require separate approval for exact environment/target |
| Missing scan evidence | Job skipped, timed out, or report past retention | Re-evaluate exact digest and retain reports per retention policy |
| Artifact ID belongs to another run | Consumer looked up by name/`latest` instead of run ID | Query by exact producer run/attempt and artifact ID |
| Digest changed between staging and production | Rebuild/repackaging occurred or tag moved | Promote identical digest; if transformed, create source-destination record and fresh approval |

Never alter manifests or approvals to hide mismatches. Trace the root cause across source, builder, artifact store, transport, or consumer; preserve originals and logs for investigation.

## 16. Preserving Evidence When Gates Block

When a gate denies, preserve sufficient data to explain the decision and reproduce verification:

- Event ID, CI platform, repository, workflow revision, run ID, and attempt.
- Source commit/ref, trigger, and protected branch status.
- Builder identity, provenance/attestation, and signature verification outcome.
- Artifact ID, location, expected digest, and actual digest.
- Approval ID, approver, target, policy revision, and expiry.
- Scan report/SBOM references and digests of each piece of evidence.
- Decision ID, reason code, timestamp, and consumer identity.
- Quarantine, revocation, or retry actions post-rejection.

Hold suspect artifacts in restricted-access quarantine. Never return rejected artifacts to release registries. Logs must contain zero secrets/tokens; retain only necessary references and principals.

## 17. Extending the Lab into Automated Pipeline Tests

After manual verification, convert each condition into automated tests inside a test pipeline:

1. Create valid producer event and provenance fixtures.
2. Create wrong-source/ref/workflow-revision fixtures.
3. Generate artifact and approval bound to the initial digest.
4. Modify the artifact post-approval and re-run the gate.
5. Verify reason code, exit status, and decision record.
6. Confirm zero publish/deploy steps execute when the gate blocks.
7. Confirm retries never pick another artifact by name/`latest`.
8. Confirm logs and quarantine records contain zero secrets.
9. Re-run the valid case to confirm the gate does not falsely block legitimate releases.
10. Store test results alongside policy revision and workflow revision.

Maintain negative tests for every trust claim: source, workflow, builder, run/attempt, digest, approval, target, and scan evidence. Testing only digest mismatch leaves the system vulnerable to accepting artifacts from untrusted builders.

## 18. Lab Completion Criteria

The lab is complete only when you can demonstrate:

- Valid artifacts from authorized source and pinned workflows are accepted.
- Artifacts from unauthorized sources are rejected even when build jobs report success.
- Self-declared manifests are rejected without verified provenance.
- Artifacts altered post-approval are rejected due to digest mismatch.
- Legacy approvals cannot be reused for different digests, targets, or policies.
- Missing provenance, signatures, scans, or required jobs yield block/incomplete.
- Decision records capture producer, source, artifact, approval, target, and reason code.
- Gates never invoke publish/deploy after rejection.
- Suspect artifacts are quarantined and evidence is preserved.
- Valid cases continue passing without weakening policies.

## 19. Lab Cleanup

After preserving required evidence, you may delete the lab directory. Confirm your current path is `pipeline-artifact-lab` inside the practice directory before deleting.

```bash
cd ..
rm -rf pipeline-artifact-lab
```

On PowerShell:

```powershell
Set-Location ..
Remove-Item -LiteralPath .\pipeline-artifact-lab -Recurse -Force
```

Delete only the lab directory created for this exercise. If submitting results, copy fixtures and decision records to the designated practice repository; never push synthetic artifacts into release registries.

## 20. Post-Lab Operational Checklist

- [ ] Producer events are authenticated via signatures/issuers and reconciled with the CI control plane.
- [ ] Repository, workflow ID/revision, run ID/attempt, trigger, and source SHA are verified.
- [ ] Source refs satisfy protected/allowlist policies.
- [ ] Builder identity and provenance are verified against an independent trust root.
- [ ] Artifacts are fetched by exact ID/run and digests are recomputed.
- [ ] SBOMs, scan reports, and gate decisions bind to the exact digest.
- [ ] Approval records bind digest, source, target, policy revision, and expiry.
- [ ] Digests are recalculated immediately before publish/promote/deploy.
- [ ] Wrong-source or post-approval-modified artifacts block with zero fallback.
- [ ] All mismatches record reason codes, decision records, and preserved evidence.
- [ ] Suspect artifacts are quarantined and cannot be deployed via alternate tags.
- [ ] Retries/re-runs maintain explicit run/attempt/artifact lineage.
- [ ] Zero real secrets/tokens exist in the lab, logs, fixtures, or artifacts.
- [ ] Negative tests cover wrong source, wrong builder, wrong digest, expired approval, and wrong target.
- [ ] Positive tests prove valid artifacts still pass.

## 21. Self-Assessment Questions

1. Why can a run with `conclusion=success` still produce an unreleasable artifact?
2. What does a digest prove, and what does it not prove about source provenance?
3. Why must approvals bind to digest rather than artifact name/version?
4. If an artifact changes after an approver grants approval, which new evidence and approvals must be generated?
5. How do you detect a manifest claiming a valid source commit when the actual builder is untrusted?
6. When provenance is missing or a scanner times out, how should policy handle the state?
7. Why must consumers re-verify digests immediately prior to deployment even after verifying at approval time?
8. Which fields must appear in a decision record to investigate a gate block?

Expected answers must explain that run status reflects only orchestration; provenance binds source to a trusted builder; digests identify content; approvals bind exact digest and target; and any post-approval change requires complete re-evaluation. Gates permit artifact consumption only when all evidence remains valid at execution time.

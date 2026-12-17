# Distinguishing User-Provided Metadata from Platform-Verified Information

Pipelines frequently receive metadata from pull requests, issues, workflow dispatches, webhooks, artifacts, or upstream pipelines. Some fields are generated and authenticated by the CI platform; other fields are user-chosen or modifiable by users. Both groups can appear side by side in the same event payload. If a pipeline treats every field in a payload as trusted data, a sender can control the target, permissions, source reference, or commands executed by a privileged pipeline.

Within the **Pipeline Handoffs** section of the `DEVSECOPS_PIPELINE_SECURITY` module, this lesson focuses on **distinguishing user-provided metadata from platform-verified information**. The goal is to recognize the origin of each field, verify data via an authoritative control plane or identity provider, separate authentication from authorization, and use only verified values for security decisions. User-provided metadata can still be useful for descriptions or selection within an allowlist; it never automatically becomes proof of identity, permission, or origin.

## 1. Why Metadata Origin Matters

A workflow may receive a JSON object containing repository, branch, actor, target, environment, artifact, and approval. Without knowing which fields are platform-verified and which are user-controlled, a pipeline can mistake descriptive data for security evidence.

Examples:

- A pull request title contains the string `deploy production`; that is contributor-controlled text, not an approved command.
- A branch name can be created by a user; the name `release/approved` does not prove the branch passed review.
- A workflow dispatch input can be `production`; a syntactically valid enum value still does not prove the caller has permission to deploy to production.
- An issue comment may contain `/release`; a comment is a user request, not an approval from the release owner.
- A label `approved` may be applied by someone with label permissions or automation; one must verify who applied it, under which policy, and whether it applies to the right commit.
- An artifact filename `signed-release.zip` does not prove the file has a valid signature.
- An upstream workflow may send `repository: trusted-org/app`; the receiver must cross-check repository ID and run metadata from the CI control plane.

Conversely, fields such as run ID, repository ID, or OIDC issuer/subject can be provided by the platform and verified via API/token. They are more useful for identifying origin, yet still require policy and context checks. Platform-verified information does not automatically grant permission for every action.

## 2. Classifying Metadata by Source of Creation

Before using a field in a decision, explicitly record who can set or alter it.

| Category | Examples | Trust Level and Usage |
|---|---|---|
| User-entered content | PR title/body, issue comment, dispatch input, release notes, free-form target | Untrusted input; use only as data after validation/escaping |
| User-created names/refs | Branch name, tag name, artifact filename, label text | Can be changed or collide; never use as sole evidence |
| User-sourced event fields | PR head branch, commit message, author-provided metadata | Event is sent by the platform, but internal values may still be contributor-controlled |
| CI platform-generated context | Run ID, attempt, repository ID, workflow identity, event type, runner metadata | Verify via context/API; check semantics and policy |
| Verified identity token | OIDC issuer, subject, audience, expiry, signed claims | Proves identity/context per issuer; does not prove permission on resources |
| Control-plane record | PR state/review, workflow run, environment deployment approval, ruleset metadata | Query via authoritative API; verify timestamp, scope, and actor |
| Artifact evidence | Content-computed digest, signature, provenance/attestation | Verify cryptographically and against policy; never trust caller-declared references |
| Runtime/control-plane evidence | Registry audit, cloud audit, Kubernetes API audit | Independently cross-check actual actions and targets |

Do not label an entire event payload as trusted. An event emitted by GitHub or a CI platform can contain both platform-generated metadata and user-entered text. Webhook authenticity proves the event came from the platform, not that every value inside the payload is trustworthy for authorization.

## 3. Authentication, Data Integrity, and Authorization Are Three Different Things

| Concept | What Must Be Proven | Typical Questions |
|---|---|---|
| Authentication | Identity of the actor/workload | Was the token issued by the right issuer? Which actor/workflow is calling? |
| Integrity | Whether data was modified in transit or after signing | Is the signature/HMAC valid over the canonical payload? |
| Authorization | Which actions that identity is permitted to perform on which resources | Is this workflow allowed to deploy service A to production? |
| Semantic validation | Whether values match business format/context | Does the commit belong to an approved repository/ref? Is the target in the allowlist? |
| Freshness | Whether evidence is still valid at the time of use | Is approval still valid? Is the token/request expired or replayed? |

A valid OIDC token proves the token was issued by the issuer for a specific subject/audience. It does not prove that subject has permission to write to a registry. A valid webhook signature proves the body was not altered after signing, yet the body can still contain a PR title written by an attacker. A label can be fetched via an official API, yet one must still verify who applied the label and whether that actor is authorized to approve.

Pipeline design must keep these steps separate: verify origin, validate values, check authorization, and only then execute the action.

## 4. Reading GitHub Actions Contexts Properly

GitHub Actions provides contexts such as `github`, `github.event`, `github.actor`, `github.repository`, `github.ref`, `github.sha`, and OIDC claims. They have different origins and semantics:

- `github.event` is the event payload. The payload may contain contributor- or user-supplied data such as title, body, branch name, comments, and dispatch inputs.
- `github.actor` is the account identity GitHub associates with the event/run. This is platform metadata, but authorization must still check the actor's role/permissions for the specific action.
- `github.repository` is the repository name in the current context. Also use repository ID from context/API to avoid relying on names that can be renamed or collide.
- `github.ref` and `github.sha` depend on the event type. Do not assume `github.sha` is always the PR head commit; verify the appropriate source SHA for the event and purpose.
- `github.run_id` and `github.run_attempt` identify the run/attempt on the CI platform; the receiver can use them to query metadata via API.
- OIDC claims such as `iss`, `aud`, `sub`, `repository_id`, `workflow_ref`, `workflow_sha`, `ref`, or `environment` (depending on configuration/issuer) must be verified for signature, issuer, audience, and expiry.

Do not copy raw context directly into authorization decisions. Query metadata from the API with a read-only token when verifying PR state, workflow, reviews, deployment approvals, or artifacts. Read the specific issuer's claim documentation because claim sets can vary by platform, event, and configuration.

## 5. Fields Users Can Control

The following fields should generally be treated as untrusted input, even when appearing in a valid payload:

- PR title/body, commit message, review comments, and issue comments.
- Branch name, tag name, and artifact filename.
- Workflow dispatch inputs and repository dispatch payloads.
- Labels or milestones editable by users.
- Environment name, deployment target, or cloud account submitted by the caller.
- URL, script path, action reference, package name, or version proposed by the caller.
- JSON/YAML files, reports, manifests, or outputs generated by a PR job.
- Username, email, or display name in metadata not authenticated for authorization purposes.

This data may be used as hints or selections after matching against an allowlist. For example, a user may choose `staging` from a fixed list; the pipeline maps that choice to a preconfigured staging target. Never allow users to enter arbitrary URLs, IAM role names, or shell commands.

Escape content before inserting into comments/HTML/logs. Validate length, charset, and schema. Do not use titles/comments as commands, temporary filenames, or permission-controlling expressions.

## 6. Verification Sources from the Control Plane

When a decision depends on platform state, query the control plane rather than trusting fields sent by the caller. Depending on the system, sources may include:

- CI API: repository ID, workflow ID/path, run ID/attempt, event, ref, source SHA, conclusion, and artifact association.
- Source-control API: PR number, head/base repository, head/base SHA, review state, required checks, branch protection/ruleset, and merge status.
- Environment/deployment API: target environment, pending/approved/rejected state, reviewer identity, and deployment reference.
- Identity provider: issuer, audience, subject, token expiry, certificate identity, and session metadata.
- Registry: digest, tag mapping, publisher identity, push/pull audit, and immutable version metadata.
- Attestation/signature service: signer identity, certificate, provenance predicate, source/materials, and transparency evidence.
- Cloud/Kubernetes control plane: role session, API action, target resource, deployment revision, and runtime image digest.

Use a read-only token scoped to the exact repository/service. Never grant admin permissions to a validator solely to query metadata. If the API returns missing, stale, or unverifiable data, hold in pending/deny state for privileged actions.

## 7. Verifying the Actor and Actor Permissions

Actor identity must be distinguished from actor authorization. Knowing which account opened a PR or triggered a workflow is not enough to conclude that account may deploy.

An authorization check must establish:

1. Stable actor ID and actor type (human, bot, workload).
2. Repository/organization in which the actor is operating.
3. Current permissions/role from the control plane.
4. Requested action: comment, label, merge, publish, sign, or deploy.
5. Target resource and environment.
6. Whether policy permits that actor or group to perform the action.
7. Whether independent approval is required and still valid.

Do not use self-declared display names or emails as identity. For bots, verify installation/app identity, repository scope, and granted permissions. If permissions are inherited through teams/groups, verify membership from an authoritative governance source and retain a snapshot or reference for audit.

For high-privilege changes, require a reviewer different from the author and prevent requesters from self-approving. An `approved` label or `LGTM` comment is merely data; approval must be queried from a review/deployment approval record containing actor, state, timestamp, and commit/digest scope.

## 8. Verifying Source References by ID and Digest

Repository names, branches, tags, and artifacts are human-readable labels. Security decisions require immutable or verifiable references:

| Submitted Metadata | Evidence to Verify |
|---|---|
| Repository name | Repository ID, owner ID, and API record |
| Branch/tag | Current ref, protection/immutability policy, and pointed-to commit |
| PR number | PR API record, head/base repository ID, and head/base SHA |
| Workflow name | Workflow ID/path/revision and run record |
| Run ID | CI API record, repository/workflow/event/conclusion/attempt |
| Artifact name | Run-bound artifact ID, content-computed digest |
| Package tag | Registry mapping tag → digest and audit history |
| Release version | Release record, source SHA, signature/provenance, and artifact digest |

If a tag moves between verification and deployment, the receiver could deploy different content than what was approved. Therefore, after resolving a tag, pin the digest and use that digest in subsequent steps. If the source ref must be re-checked, verify that the ref still points to the approved commit immediately before side effects.

## 9. Validating and Normalizing Metadata Before Use

A validator should transform raw input into a normalized object with clear provenance. Procedure:

1. Parse with a standard parser; never use `eval` or dynamic code.
2. Validate schema, data types, required fields, and forbidden fields.
3. Enforce length, charset, and element count limits.
4. Tag which fields are user-entered and which come from platform APIs/tokens.
5. Look up ID/run/PR/artifact from the control plane.
6. Cross-check caller-submitted values against platform-returned values.
7. Map user selections onto a fixed enum/allowlist.
8. Produce a normalized record containing only verified values and provenance references.
9. Log decision, policy version, and reason; retain raw input in a restricted location if needed for investigation.

Do not silently fix bad values and continue. If the caller submits repository ID A while the API confirms repository B, reject and log the mismatch. If the target is outside the allowlist, deny. If an unknown field can affect permissions or side effects, reject the request instead of ignoring it unlogged.

## 10. Avoiding Injection When Passing Metadata to Shells or Workflows

Even metadata retrieved from platform APIs can contain user-controlled content. For instance, a PR title or branch name can still contain special characters. Never interpolate them directly into a shell.

Principles:

- Pass data via environment variables or validated inputs; quote properly.
- Use distinct tool arguments instead of constructing command strings.
- Never use `eval`, `bash -c`, `Invoke-Expression`, or shell interpolation with raw inputs.
- Never use user-controlled data to build `uses`, container images, runner labels, URLs, or script paths.
- Never write raw values to `GITHUB_ENV`, `GITHUB_OUTPUT`, or workflow commands without handling delimiters/control characters.
- Escape markdown/HTML and control characters when posting comments.
- Generate temporary filenames from pipeline-generated request IDs, never directly from titles/branches.
- Never print full payloads or environments during debugging.

Masking secrets in logs does not replace input validation. Non-sensitive data can still forge logs, inject commands, or alter control flow.

## 11. Example Classifying Metadata into Untrusted and Verified

An internal record can track the origin of each field:

```json
{
  "request_id": "req-2026-0184",
  "raw_input": {
    "requested_target": "staging",
    "pr_title": "Prepare release",
    "claimed_repository": "org/service"
  },
  "verified": {
    "repository_id": "98765",
    "pr_number": 412,
    "head_sha": "<FULL_COMMIT_SHA>",
    "base_ref": "refs/heads/main",
    "workflow_run_id": "48152",
    "actor_id": "24680"
  },
  "decision": {
    "target": "staging",
    "target_source": "allowlisted-environment-map",
    "policy_version": "policy-17",
    "status": "pending-approval"
  }
}
```

This example only illustrates structure. `requested_target` and `pr_title` are input data; `claimed_repository` is also untrusted until matched against the repository ID via API. Fields under `verified` must come from verified APIs/tokens, never copied from `raw_input`. Target `staging` is only accepted because the validator maps that value onto a fixed environment. Status `pending-approval` shows that valid data alone is still insufficient to grant deploy permissions.

Do not place tokens, secrets, private keys, or authorization headers into the record. Store request IDs, identity references, and evidence URIs so details can be queried from an access-controlled system.

## 12. GitHub Actions Example: Verifying Metadata Before Handoff

The following example runs on `pull_request` with read permissions. The validator action is pinned by SHA and must query the GitHub API using a read-only token to verify repository/PR/run metadata. The job receives no production secrets, executes no PR code, and performs no publish/deploy.

```yaml
name: validate-handoff-metadata

on:
  pull_request:

permissions:
  contents: read
  pull-requests: read
  actions: read

jobs:
  validate:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      pull-requests: read
      actions: read
    steps:
      - name: Validate platform metadata and normalize request
        id: metadata
        uses: ORG/verified-ci-metadata@<40_HEX_COMMIT_SHA>
        with:
          repository-id: ${{ github.repository_id }}
          pull-request-number: ${{ github.event.pull_request.number }}
          event-head-sha: ${{ github.event.pull_request.head.sha }}
          event-base-sha: ${{ github.event.pull_request.base.sha }}
          event-base-ref: ${{ github.event.pull_request.base.ref }}

      - name: Report validation outcome
        env:
          VERIFIED_SOURCE_SHA: ${{ steps.metadata.outputs.verified-source-sha }}
          NORMALIZED_TARGET: ${{ steps.metadata.outputs.normalized-target }}
        run: |
          set -euo pipefail
          printf 'Verified source: %s\n' "$VERIFIED_SOURCE_SHA"
          printf 'Allowed target: %s\n' "$NORMALIZED_TARGET"
```

Conditions that must be fulfilled before adoption:

1. Replace the placeholder with a reviewed full action commit SHA. The action must fetch the PR record from the API, verifying repository ID, head/base repository, PR state, head/base SHA, and ref; never merely echo inputs.
2. `github.event.pull_request.title`, body, branch name, and user text remain untrusted data even though GitHub emitted the event. Never use them for authorization or commands.
3. The action only emits normalized outputs; outputs must bind to the verified run/PR and commit SHA. If a target is needed, map from an allowlisted enum rather than forwarding arbitrary inputs.
4. If the validator needs to query workflow runs, grant `actions: read` on a dedicated job as shown and verify run ID/workflow/event/conclusion via API.
5. Never grant `id-token: write`, `packages: write`, cloud secrets, or production environments to the metadata validation job.
6. Required status checks must be configured in branch protection/rulesets and bound to a trusted workflow source.
7. Any publish/deploy job must be a separate workflow that re-verifies artifact digest/provenance, approval, and target before granting permissions.

This example only illustrates the metadata verification layer. It does not turn a PR into an approved release and does not replace receiver-side policy.

## 13. Handling Missing, Stale, or Conflicting Data

Metadata may be incomplete or change between event emission and receiver processing:

- The PR receives new commits after the initial event was created.
- A branch/tag is deleted or moved.
- An approval is dismissed or a deployment is rejected.
- A workflow run is re-run with a new attempt.
- An actor loses permissions or a bot installation is disabled.
- An artifact is quarantined or the digest is no longer returned by the registry.
- API caches have not yet updated to the latest state.
- An OIDC token expired or audience mismatches.

Before any side effect, the receiver must re-query mutable state. Compare the current head SHA against the reviewed SHA; if different, require fresh checks/approval. Compare workflow run attempt and artifact digest; do not reuse old results for another attempt. If approval or trust state cannot be verified, keep pending or deny.

Never fall back to user-entered values on API failure. Never replace a missing field with the default branch, latest tag, or production target. For privileged actions, missing/stale/conflicting data must fail closed.

## 14. Negative Testing for Metadata Boundaries

Build a test suite to prove the validator does not confuse user input with platform evidence:

- PR title contains shell commands or workflow command strings.
- Dispatch input selects an environment/role outside the allowlist.
- User sends the right repository name with the wrong repository ID.
- PR head branch is named like `release/approved` but belongs to a fork.
- Valid event, yet actor lacks permissions on target.
- `approved` label applied by an unauthorized bot.
- `github.sha` differs from PR head SHA for the event type being processed.
- Workflow run ID belongs to another repository/workflow or a stale attempt.
- Correct artifact filename, yet digest mismatches.
- OIDC token has valid issuer yet wrong audience/subject/ref.
- Approval was dismissed or target differs from requested target.
- API returns stale metadata, missing fields, or query errors.
- Raw JSON includes unknown fields like `role`, `command`, `url`, or `skip_gate`.
- Sender replays an old request after source or approval changed.

Every case must be rejected, require re-verification, or escalate to review; never escalate privileges. Also test happy paths to ensure the validator accepts legitimate allowlisted workflows/refs/targets without broadening scope.

## 15. Auditing and Metadata Provenance Checklist

Audit records must store enough to explain decisions without storing secrets:

- Request/event ID and receipt timestamp.
- Raw input reference/hash and list of user-supplied fields.
- Platform/API/issuer origin for each verified field.
- Caller identity, actor ID, repository ID, workflow ID/run ID/attempt.
- Event type, source ref, head/base SHA, and review state.
- Artifact ID/digest, provenance/signature reference, and trust state.
- Normalized target, action, policy version, and allowlist revision.
- Approval reference, reviewer identity, timestamp, and status.
- Allow/deny decision, mismatch, stale-data status, and reason.
- Receiver, side-effect/deployment ID, and outcome.

Checklist:

- **Field provenance:** For every field, is it known who creates and who can modify it?
- **User input:** Are PR title/body, comments, dispatch inputs, and branch/tag names treated as untrusted?
- **Platform evidence:** Are run/PR/repository/approval verified via API or signed tokens?
- **Identity:** Is actor/workload identity distinguished from permission to execute the action?
- **Source:** Do repository ID, workflow, event, ref, commit SHA, and run attempt match?
- **Artifact:** Are digest/provenance/signature independently verified?
- **Normalization:** Are target and action mapped from an allowlist; are unknown fields rejected?
- **Injection:** Is raw metadata absent from shells, `eval`, dynamic URLs, or workflow commands?
- **Freshness:** Are approval, token, ref, run, and trust state valid right before side effects?
- **Failure:** Do API errors or conflicting metadata lead to pending/deny?
- **Audit:** Can the provenance of each field and the governing policy be traced?

The security gate must reject handoffs if the origin of a privilege-affecting field cannot be determined, if caller metadata contradicts control-plane records, if the actor is unauthorized, or if source/artifact violates policy. Never turn user-provided data into evidence merely because it resides inside a platform-signed/authenticated event payload.

## Conclusion

Pipeline metadata originates from many sources: users, event payloads, CI context, identity tokens, control planes, and artifact evidence. Classify the origin of every field; treat titles, comments, branches, dispatch inputs, and artifact names as data requiring validation; verify identity, runs, reviews, approvals, source SHAs, and digests via authoritative APIs/issuers; and normalize into requests holding only verified values. Authentication proves who is calling, whereas authorization decides what they may do. When receivers re-check the latest evidence and fail closed before side effects, pipelines can leverage useful metadata without handing authority to user-controlled data.

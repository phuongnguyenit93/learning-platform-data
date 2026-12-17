# Verifying the Caller, Receiver, and Permitted Source References

When one pipeline invokes another, sends a release request, or transfers an artifact to a higher-privilege system, both ends of the communication and the source referenced by the request must be verified. A syntactically valid request does not mean the caller is allowed to request that action; a valid token does not mean the targeted receiver is an authorized service for receiving the data. Likewise, a branch name, tag, or artifact sent by the caller is insufficient to prove that the content came from reviewed source code.

Within the **Pipeline Handoffs** section of the `DEVSECOPS_PIPELINE_SECURITY` module, this lesson focuses on **verifying the caller, receiver, and permitted source references**. The goal is to authenticate the calling workload identity and receiving service, check the caller's authorization for the specific action and target, bind the request to immutable repository/workflow/ref/commit/artifact identifiers, and prevent spoofing, replay, and cross-environment confusion. The receiver must independently verify these conditions before performing privileged actions; it must not rely on assertions made by the caller.

## 1. Three Questions to Answer Before Accepting a Handoff

A pipeline handoff involves at least three distinct trust subjects:

1. **Caller:** Which workload generated the request? Is it a workflow/service identity authorized by the organization?
2. **Receiver:** Is the request sent to the right target service, environment, and API? Does the receiver authenticate the caller and protect its endpoints?
3. **Source reference:** Which repository, workflow, ref, commit, run, and artifact does the request refer to? Do these references belong to an allowed and verified source?

These three questions are not interchangeable. For instance, a caller may be a legitimate release workflow yet send a request to a staging endpoint while the payload requests production. Or the receiver may be the official deployment broker, yet the request points to a commit from a fork. A workflow with repository read permissions also does not automatically have permission to publish packages or deploy to production.

Treat every handoff as a new authorization decision. The receiver must inspect identity, action, resource, source evidence, and current policy before granting permissions or performing side effects.

## 2. Distinguishing Authentication, Authorization, and Source Validation

| Verification Layer | What Must Be Proven | Examples |
|---|---|---|
| Caller authentication | Who is sending the request? | OIDC token, mTLS certificate, signed service identity |
| Receiver authentication | Which exact service is the caller connecting to? | TLS hostname validation, certificate chain, audience |
| Authorization | Which action is the caller permitted to perform on which resource? | Only the release workflow may promote packages for repository A |
| Source validation | Are the source/ref/artifact within trust policy? | Repository ID, protected ref, commit SHA, run ID, digest |
| Request integrity | Was the payload modified after signing? | Signature/MAC over the canonical request |
| Freshness/replay protection | Is the request still fresh and unused previously? | Issued-at, expiry, nonce, idempotency key |

A valid OIDC token proves the token was accepted by the issuer and carries certain claims. It does not by itself decide deployment authorization. A valid request signature proves the key signed the payload, but if that key belongs to an unauthorized caller, the request must still be rejected. A valid commit SHA identifies Git content, but does not prove the commit was reviewed or belongs to a releasable branch.

These layers must be evaluated in an explicit order against policy. Do not collapse all of them into a single condition like "token exists" or "workflow succeeded."

## 3. Verifying Caller Identity via Workload Identity

Prefer workload identities issued by the CI platform or identity provider rather than self-asserted usernames, IP addresses, or runner names. The identity token must be verified against the configured issuer and required claims.

With OIDC, the receiver or broker typically checks:

- Exact issuer, never accepting a self-declared issuer.
- Audience dedicated to the receiver/service.
- Subject or claims identifying the organization, repository, and workflow.
- Repository ID/owner, workflow identity/path, and revision.
- Event type, ref, environment, and actor when required by policy.
- Issued-at time, expiration time, and non-replay of the token per supported mechanisms.
- Additional platform-provided claims identifying reusable workflows or protected environments.

Do not allowlist an entire organization if only specific workflows are allowed to call the service. For example, a repository's test workflow should not share the same privileges as a protected release workflow. Use specific subject/audience values or verified custom claims to differentiate them.

If using mTLS, verify the certificate chain, SAN/subject, issuer, expiry, and revocation status as supported by the system. The certificate must be bound to an issued workload/service identity; do not treat IP or hostname as sufficient identity. mTLS protects the channel and authenticates the peer, while authorization by repository/workflow/action must still be enforced at the application layer.

## 4. Verifying the Receiver and Binding to the Right Destination

The caller must also ensure it is sending requests to the intended receiver. If the endpoint can be altered through unprotected inputs or configurations, an attacker could redirect tokens or release data to a rogue service.

Caller-side controls:

- Use fixed endpoints in protected configuration or trusted service discovery.
- Verify TLS certificates and hostnames; do not disable certificate validation.
- Do not let PR/dispatch inputs choose arbitrary URLs.
- Bind the OIDC token audience to the exact receiver, preventing tokens from being usable across multiple services.
- Enforce allowlists for hostnames/accounts/regions/environments.
- Do not follow redirects to other hosts when requests carry credentials or tokens.
- Do not log authorization headers, tokens, or signed requests.
- Check the response identity/request ID and processing status from the receiver.

Receiver-side controls:

- Expose only necessary endpoints and authenticate the peer before parsing large payloads.
- Separate endpoints by environment or require an explicit target environment.
- Verify the caller is permitted to invoke that API operation.
- Do not trust caller-supplied targets/resources unless mapped through an allowlist.
- Return responses with a request ID, decision, and status; do not leak secrets or internal details.
- Record request/decision audits where the caller cannot tamper with them.

A token with an audience for service A must not be accepted at service B. If a single broker serves multiple environments, policy must validate the environment/target independently of the endpoint.

## 5. Verifying Source References Against an Allowlist

A source reference is the set of metadata locating the content and build process of an artifact. Do not accept only a branch or tag name. Bind at least the following fields:

| Reference | Verification Method |
|---|---|
| Repository | Repository ID and owner must be in the allowlist; verify both source repo and base repo |
| Workflow | Workflow ID/path/revision belongs to a reviewed workflow |
| Event | Accept only appropriate events, e.g., push to a protected branch or release event |
| Ref | Branch/tag is in the allowlist and protected by policy |
| Commit | Full commit SHA; verify the commit belongs to the verified repository/ref |
| Workflow run | Run ID queried from the CI control plane; check repository, workflow, event, conclusion, and head SHA |
| Artifact | Artifact ID/run ID and digest; do not rely solely on filename or tag |
| Provenance | Builder identity, source, materials, and predicate satisfy verifier policy |

Repository names can change or collide across organizations; prefer stable IDs combined with owner. Refs can move if tags are not immutable. A commit SHA is a better content identifier, yet it still requires checking that the commit belongs to an authorized repository and ref. An artifact name is merely a label, not an immutable identifier.

If source code is retrieved via submodules, reusable workflows, actions, or remote build modules, verify those dependency revisions as well. A protected source commit may still invoke mutable action tags or changing image tags; trust policies must cover these inputs whenever they affect the artifact.

## 6. Permitting Only Refs and Events Appropriate for the Action

Not every valid ref is allowed to perform every action.

For example:

- A pull request from a fork may be allowed to run tests in a sandbox, but not publish or deploy.
- A push to a feature branch may create a preview environment, but must not receive production credentials.
- A push to a protected branch may produce a candidate, but requires a release gate before publishing.
- A signed release tag may be allowed for promotion if the tag is immutable and the source commit is verified.
- A workflow dispatch may request redeploying an existing release, but must not pick arbitrary commits to sign or publish.
- A successful workflow run is not equivalent to approval; the success conclusion is only one input to policy.

The receiver should use an explicit mapping table between actions and source conditions:

| Action | Permitted Source/Event | Additional Conditions |
|---|---|---|
| Run tests | Permitted pull request/branch | Isolated runner, no production secrets |
| Create preview | Pull request from approved repository | Fixed preview target, TTL, and cleanup |
| Publish candidate | Protected branch push | Scan, SBOM, provenance, and digest |
| Sign release | Protected release workflow | Signer identity allowlist, approval, and verified digest |
| Deploy staging | Verified artifact | Staging approval/policy and target allowlist |
| Deploy production | Protected release tag/ref | Independent approval, signature/provenance, and exact digest |

If the ref/event cannot be determined or the API returns incomplete metadata, reject the privileged action and log the reason. Do not fall back to the default branch or latest tag.

## 7. Binding Requests to Artifact Digest and Provenance

When a handoff requests publishing or deployment, the source reference must be linked to the actual artifact. Do not let the caller send a package name and have the receiver resolve a mutable tag.

A release request should carry:

- Repository ID and source commit SHA.
- Workflow ID/run ID and builder identity.
- Artifact URI or registry/repository.
- Immutable digest, such as SHA-256.
- Provenance/attestation reference.
- Signature/certificate identity.
- Security gate result and policy revision.
- Target environment/resource.
- Approval reference.

The receiver must independently retrieve or verify metadata via trusted APIs, recompute the digest if possible, verify signatures/provenance, and compare against policy. Do not trust a digest solely because the caller declared it; the digest must match the downloaded content or what the registry returns. If an artifact is copied across registries, recompute the digest at the destination and confirm content remained unchanged.

A request with a valid signature whose digest does not match the artifact, or whose provenance points to a different workflow, must be rejected. Never "fix" provenance to match a request.

## 8. Preventing Spoofing, Payload Tampering, and Replay

A handoff can be spoofed or replayed if the receiver does not verify integrity and freshness.

Measures:

- Use TLS; for high-privilege service-to-service communication, consider mTLS.
- Sign payloads or use MACs when end-to-end integrity beyond TLS is required.
- Canonicalize payloads before signing to avoid serialization discrepancies.
- Bind signatures to method, endpoint, audience, request body digest, and target.
- Include `issued_at`, `expires_at`, nonce, or sequence.
- Store used nonces/request IDs during their validity window to reject replays.
- Use idempotency keys for operations with side effects such as deploy/publish.
- Prevent the same request ID from creating multiple unintended releases/deployments.
- Bound clock skew and record collector/receiver timestamps.
- Rotate signing keys/certificates and maintain a revocation process.

Idempotency does not replace authorization. It only prevents repeating actions for the same request key; the receiver must still validate the caller and policy. If a request has already been processed, return the recorded status rather than repeating side effects.

## 9. Do Not Use Caller Metadata as Independent Evidence

The caller may send fields such as repository, branch, actor, workflow name, approval status, or artifact digest. Those fields are input data, not independent evidence.

The receiver should:

1. Authenticate the caller's token/certificate.
2. Fetch run metadata from the CI control plane via API using the receiver's read-only credentials.
3. Cross-check repository ID, workflow ID, event, ref, head SHA, and conclusion.
4. Retrieve approval/environment status from a trusted governance source.
5. Verify artifact digest, signature, and provenance from the registry/attestation service.
6. Evaluate the caller's permissions for the action/target against policy.
7. Emit an allow/deny decision with policy version and audit record.

If the receiver cannot query the control plane or trust service, do not treat the caller payload as a fallback. For privileged actions, verification failures must fail closed.

## 10. Example Request Envelope for a Handoff

An envelope can represent an authenticated request as follows:

```json
{
  "schema": "pipeline-handoff/v1",
  "request_id": "req-7f2b9a",
  "issued_at": "2026-12-14T10:20:00Z",
  "expires_at": "2026-12-14T10:25:00Z",
  "audience": "deployment-broker.production",
  "caller": {
    "issuer": "https://token.actions.githubusercontent.com",
    "repository_id": "98765",
    "workflow_id": "release.yml",
    "run_id": "48152",
    "ref": "refs/tags/v4.8.2"
  },
  "source": {
    "repository_id": "98765",
    "commit_sha": "<FULL_COMMIT_SHA>",
    "artifact_digest": "sha256:<64_HEX_DIGEST>",
    "provenance_ref": "attestation://release/48152"
  },
  "action": "deploy",
  "target": "production/service-a",
  "approval_ref": "approval-2026-0142",
  "nonce": "<ONE_TIME_NONCE>"
}
```

This is an illustrative structure only. The `caller`, `source`, and `approval_ref` fields in the payload do not become truth merely by being present. The receiver must cross-check them with verified claims, the CI control plane, the artifact registry, and the approval system. The signature/MAC must cover the entire envelope using canonical serialization, and the audience must match the receiver.

Do not place OIDC tokens, passwords, private keys, or credential broker responses inside the envelope. Handoffs should contain queryable references and evidence, not long-lived secrets.

## 11. Example Policy for Verifying Caller, Receiver, and Source Reference

An illustrative policy:

```yaml
policyVersion: "3"
receiver:
  audience: "deployment-broker.production"
  allowedHost: "deploy-broker.internal.example"

callers:
  - repositoryId: "98765"
    workflowId: "release.yml"
    allowedEvents:
      - "push"
    allowedRefs:
      - "refs/tags/v*"
    allowedEnvironments:
      - "production"
    allowedActions:
      - "deploy"

source:
  requireFullCommitSha: true
  requireVerifiedProvenance: true
  requireSignature: true
  requireArtifactDigest: true
  rejectForkRepository: true

request:
  maxAgeSeconds: 300
  requireNonce: true
  requireIdempotencyKey: true
  rejectUnknownFields: true

decision:
  missingEvidence: deny
  identityMismatch: deny
  sourceNotAllowed: deny
  digestMismatch: deny
```

Real-world policies require an engine supporting accurate glob/ref semantics, repository IDs, workflow identities, and approval claims. The `refs/tags/v*` pattern is only an example; tag protection/immutability and verification that the tag points to an allowed commit must be ensured. Do not use broad patterns if an attacker can create matching tags. Policies must be stored in a protected, versioned, and audited source; the caller must not supply a policy revision to choose a weaker rule.

## 12. GitHub Actions Example: Sending a Handoff to a Fixed Receiver

The example below illustrates a release job sending metadata to a broker via a fixed endpoint using an OIDC token with a dedicated audience. Actions/API clients must be pinned and reviewed; the broker independently verifies the token, run metadata, source ref, artifact digest, provenance, and approval.

```yaml
name: request-production-deploy

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  request-deploy:
    runs-on: ubuntu-24.04
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify release artifact
        run: ./trusted-tools/verify-release.sh

      - name: Request deployment from fixed broker
        env:
          BROKER_URL: "https://deploy-broker.internal.example"
          ARTIFACT_DIGEST: ${{ vars.RELEASE_ARTIFACT_DIGEST }}
          SOURCE_SHA: ${{ vars.RELEASE_SOURCE_SHA }}
        run: |
          set -euo pipefail
          set +x
          ./trusted-tools/request-deploy.sh \
            --broker "$BROKER_URL" \
            --audience "deployment-broker.production" \
            --artifact-digest "$ARTIFACT_DIGEST" \
            --source-sha "$SOURCE_SHA"
```

Items that must be completed before adoption:

1. `BROKER_URL` must come from protected configuration; never accept URLs from PR titles, dispatch inputs, or artifacts.
2. The request script must obtain the OIDC token via the official mechanism, use a dedicated audience, and never print the token to stdout/stderr.
3. The broker must verify issuer, audience, repository ID, workflow identity, event, ref, environment, and token expiry.
4. The broker must query the CI control plane to verify run ID, source SHA, conclusion, and protected ref; never trust a caller-declared source SHA.
5. The broker must fetch approval from the environment/deployment approval system and bind the approval to both the target and the artifact digest.
6. Artifact digest and provenance must be independently verified; never use mutable tags as final identifiers.
7. The broker needs nonce/idempotency key, request expiry, and audit records to prevent replay.
8. The caller job only has permission to read source and fetch an OIDC token; the broker grants deployment execution per its own policy without handing cloud credentials directly to the caller.

Workflow dispatch does not itself prove the caller is authorized to deploy. Environment protection and broker authorization must check independently; if approval is missing or metadata mismatches, the broker rejects.

## 13. Handling Verification Failures and Mid-Handoff Changes

A handoff can become invalid after the caller creates the request but before the receiver executes it. For example, a tag may move, approval may be revoked, a key may be revoked, or an artifact may be quarantined.

The receiver should re-verify mutable conditions immediately before side effects:

- Approval is still valid and bound to the exact digest/target.
- Artifact trust state is still Trusted.
- Signature/provenance still satisfies current policy.
- Caller identity has not been revoked or disabled.
- Source ref/tag still points to the approved commit.
- Current policy version has not introduced new requirements.
- Request has not expired and has not been processed previously.

If the source reference changed, do not silently switch to the new commit/tag. Create a new request, re-run gates, and re-acquire approval. If the verifier or control plane is unreachable, keep the request pending/denied per policy; do not deploy using stale cached data if the trust cache has expired.

## 14. Negative Testing and Detecting Invalid Handoffs

Build a test suite covering caller, receiver, and source reference:

- Token with valid issuer but wrong audience.
- Caller is a valid workflow, but repository ID is not in the allowlist.
- Correct repository, but unauthorized workflow ID/path.
- Correct workflow, but event is pull request instead of release event.
- Ref is a feature branch or unprotected tag.
- Commit SHA does not belong to the verified repository/ref.
- Run ID belongs to a different repository or different workflow.
- Run conclusion is failure/cancelled/skipped.
- Correct artifact name, but run ID/digest mismatches.
- Missing provenance, wrong signer identity, or digest mismatch.
- Invalid receiver hostname/certificate or altered endpoint.
- Expired request, used nonce, or conflicting idempotency key.
- Revoked approval or target differs from approved target.
- Caller adds extra fields outside schema or requests an unauthorized action.
- CI control plane is unreachable while caller still sends a success payload.

Every case must have a clear outcome: deny, quarantine, or require new approval. Do not downgrade verifier errors to warnings for production actions. Test retries as well to prove that repeating the same request does not create duplicate side effects and audit records stay linked to the right request ID.

## 15. Auditing and Handoff Verification Checklist

Audit records should link:

- Request ID, nonce/idempotency key fingerprint, and receipt timestamp.
- Verified caller issuer, subject, repository ID, workflow ID, and run ID.
- Receiver identity, audience, endpoint/service, and environment.
- Source repository, event, ref, commit SHA, and workflow conclusion.
- Artifact URI, digest, signature/provenance reference, and trust state.
- Action, target resource, approval reference, and policy version.
- Allow/deny decision, reason, verifier result, and side-effect execution timestamp.
- Retry/replay detection, request expiry, and idempotency status.

Do not log OIDC tokens, secrets, private keys, or authorization headers. For correlation, record key ID, certificate fingerprint, token ID, or redacted claims according to policy.

Checklist:

- **Caller:** Is identity verified from a trusted issuer/certificate and the right workflow?
- **Receiver:** Do endpoint, hostname, certificate, and audience match the target service?
- **Authorization:** Does the caller have exact permission on the specific action and target?
- **Source:** Are repository ID, workflow, event, protected ref, and full commit SHA valid?
- **Run:** Are run ID and conclusion verified via the CI control plane?
- **Artifact:** Do digest, signature, and provenance match the actual content?
- **Approval:** Is approval still valid and bound to the exact digest/environment?
- **Freshness:** Is the request unexpired, nonce unused, and the operation idempotent?
- **Input:** Is schema allowlisting enforced; are unknown fields and dynamic URLs/commands rejected?
- **Failure:** Do missing evidence, verifier outages, or identity mismatches fail closed?
- **Audit:** Can caller, receiver, source, policy, and decision be reconstructed without storing secrets?

The security gate must reject the handoff when caller/receiver identity mismatches, audience is wrong, source reference is outside the allowlist, commit/run/artifact cannot be verified, approval is no longer valid, or the request is replayed. Never accept "workflow success" or branch/tag names as sole proof of permission to publish or deploy.

## Conclusion

A secure handoff requires verifying the caller, the receiver, and the referenced source simultaneously. Use workload identities and dedicated audiences to authenticate caller and receiver; enforce authorization by action and target; verify repository, workflow, event, protected ref, commit SHA, run ID, artifact digest, and provenance from independent sources; and prevent replay with expiry, nonces, and idempotency. The receiver must evaluate policy immediately before side effects and fail closed when evidence is missing. Only when requests are accepted exclusively from the right workload, sent to the right service, and pointed at verified sources/artifacts can pipeline handoffs preserve trust boundaries.

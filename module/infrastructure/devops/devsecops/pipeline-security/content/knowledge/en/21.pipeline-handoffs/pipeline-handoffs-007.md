# Preventing Privileged Pipelines from Acting on Behalf of Untrusted Requests

A CI/CD pipeline may hold permissions to read private repositories, retrieve secrets, sign artifacts, write to registries, or deploy to production. When a pipeline accepts requests from a less-trusted source, it risks becoming a **confused deputy**: a legitimately privileged component exploited to perform actions the caller is not permitted to perform directly. For example, a pull request from a fork submits a parameter requesting deployment; a webhook authenticated with a shared secret asks a broker to deploy an arbitrary digest; or a shared pipeline accepts a caller-provided repository name and uses a service account with organization-wide read access.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, privileged pipelines must be prevented from acting solely because a request was received or a token was authenticated. Systems must preserve the caller's identity and context, independently evaluate authorization by source–action–target, scope delegated capabilities, verify artifacts, and require independent approvals when needed. Each job should receive only the permissions required for its exact step; the receiving pipeline must never implicitly extend its service account's privileges to arbitrary external requests.

## 1. Understanding the Confused Deputy Model in CI/CD

A confused deputy arises when a highly privileged component performs an action requested by a caller without verifying whether the caller is authorized to request that action. The intermediary may operate legitimately under its own credentials while still violating the organization's permission boundaries.

Examples in CI/CD:

- A webhook receiver holds a production trigger token. A request has a valid signature yet originates from an experimental repository; the receiver still invokes the production deploy pipeline.
- A reusable workflow holds read access across many repositories. A caller passes an arbitrary `repository` and the workflow uses its own token to check out that repository.
- A pull-request-processing pipeline receives an artifact-signing secret because a single job is shared for both scanning and release.
- A broker with deploy permissions accepts `environment=production` from a payload without verifying source identity or approval.
- A downstream pipeline trusts `success=true` and `artifact_url` sent upstream, then uses its own credentials to download and deploy unverified content.

In these scenarios, the deputy's credentials may be completely valid. The flaw is that the deputy failed to constrain its actions to the caller's permissions and the target asset's policies.

## 2. Identifying Caller, Deputy, and Target Asset

Before designing controls, identify the three participants:

- **Caller:** user, repository, workflow, service, or system sending the request. The caller may be untrusted code, a reviewed workflow, or a workload identity.
- **Deputy:** pipeline, broker, reusable workflow, trigger service, or deployment controller holding privileges to act on the caller's behalf.
- **Target:** repository, artifact, signing service, registry, cloud resource, namespace, or environment affected by the action.

Do not conflate the initiator with the execution identity. For instance, a user opening a pull request may cause a CI job to run; that job uses its own workload identity; later, a deployment controller uses a different service account. Records must preserve initiator, caller workflow, effective principal, and target.

| Component | Questions to Verify | Common Evidence |
|---|---|---|
| Caller | Who sent the request and from which source? | User ID, repository/project ID, workflow ID, run ID/attempt, OIDC claims |
| Deputy | Which component will exercise privileges to execute? | Service identity, job identity, runner, workflow revision |
| Action | What is the exact action? | Trigger, checkout, read, publish, sign, promote, deploy, delete |
| Target | Which asset does the action affect? | Repository, artifact digest, registry namespace, environment/resource ID |
| Context | Which conditions make the request valid? | Protected ref, review, approval, policy revision, change ticket |

If any of these components cannot be identified, the deputy should not execute sensitive actions.

## 3. Authentication Does Not Replace Authorization

Authentication verifies identity or sending origin. Authorization decides which actions that identity may execute on which targets under which conditions.

A valid webhook HMAC only indicates the request was signed with the corresponding secret. It does not prove the source repository is permitted to deploy to production. An OIDC token with the right issuer and audience is also insufficient if the subject claim allows every workflow in the organization.

The authorization workflow should verify:

1. Principal is authenticated via an approved mechanism.
2. Repository/project and workflow belong to the appropriate allowlist.
3. Trigger/ref/source revision meets required trust levels.
4. Action is permitted for that caller.
5. Specific target lies within the scope the caller is permitted to request.
6. Artifacts or input data have been verified.
7. Additional approvals or policy gates passed if required.
8. Deputy privileges are only sufficient to perform the exact approved action.

Never use a single check like `token_valid`, `signature_valid`, or `run_success` as the sole condition for deploying, signing, or modifying infrastructure.

## 4. Writing Policies Around Source–Action–Target Triples

A helpful way to prevent confused deputies is modeling authorization around **source–action–target** triples, augmented with context conditions and time bounds.

| Source Identity | Action | Target | Additional Conditions |
|---|---|---|---|
| Application repository on protected branch | Build and scan | Isolated CI runner | Reviewed workflow revision |
| Verified release workflow | Request signing | Signing service | Valid digest and provenance |
| Release controller | Promote artifact | Release registry | Security gate passed, digest unchanged |
| Approved workload identity | Deploy | Staging service | Verified artifact and staging policy met |
| Production release identity | Deploy | Specific production namespace | Protected environment, approval, and change record |
| Fork pull request | Secretless lint/test/scan | Ephemeral runner | No write, sign, or deploy permissions |

Do not write policies like "every repository in the organization may invoke every pipeline." If multiple sources are permitted, enumerate them or express them via owned groups with clear conditions. For dynamic targets, use server-side mappings from verified service/repository to allowed resources; never let the caller choose arbitrary resources.

## 5. Avoiding Ambient Authority and Overly Broad Inherited Permissions

Ambient authority is privilege already present in the execution environment that code can exercise even when not explicitly passed to the current task. In CI/CD, this authority can come from default tokens, environment secrets, runner credentials, cloud instance roles, Docker sockets, mounted kubeconfigs, or credential helpers.

Reduce ambient authority by:

- Setting default permissions to the lowest level; open permissions only for jobs that need them.
- Never placing production secrets into the global workflow or runner environment.
- Never mounting host credentials, Docker sockets, or kubeconfigs into jobs processing untrusted code.
- Disabling or restricting cloud instance metadata access from runners when unnecessary.
- Never using an admin service account as the default identity for all pipelines.
- Separating permissions for reading source, reading dependencies, uploading reports, publishing, signing, and deploying.
- Issuing short-lived per-job tokens and revoking them when the job ends.
- Auditing effective permissions of runners, actions/plugins, and reusable workflows.

If a step needs registry write permissions, grant that permission strictly to the publish job. Earlier scan jobs do not need write tokens. If a pipeline includes both scanning and deployment, split jobs or workflows to shrink the lifetime of sensitive credentials.

## 6. Delegating Specific Capabilities Instead of Broad Credentials

When a caller needs a deputy to execute an action, delegate a narrow capability: which action, on which asset, for what duration, and under which conditions. Avoid passing tokens capable of performing unrelated operations.

A delegated capability should bind:

- Caller identity and deputy identity.
- Specific action, e.g., `request-staging-deploy` instead of `admin`.
- Target ID or allowlisted target set.
- Artifact digest or release ID if the action involves artifacts.
- Environment and policy revision.
- Issue time, expiration time, and nonce/request ID.
- Approval reference and revocation conditions.

If the platform lacks dedicated capability tokens, use a broker that checks policy and issues narrowly scoped short-lived credentials. The broker must not become a shared admin service account; its own permissions must also be restricted and audited.

## 7. Preserving Caller Identity Across Intermediary Steps

As a request flows through webhook receivers, queues, brokers, and downstream pipelines, do not replace the caller with a generic identity without preserving request provenance. If only the broker's service account is stored, investigators will not know who requested the action.

Preserve these fields:

- Initiating user/service and authentication source.
- Repository/project ID, workflow ID/revision, run ID/attempt.
- Verified issuer, audience, subject, and claims.
- Event/request ID and correlation ID.
- Deputy/service identity executing the action.
- Target, action, and policy decision.
- Approval/authorization reference.

Downstream must distinguish **initiator** (who triggered), **requesting workload** (workflow submitting the request), **effective principal** (identity actually exercising privileges), and **approver** (who approved the exception/action). Never let callers self-declare these identity fields in payloads without verifying against tokens or the control plane.

## 8. Verifying Workflow and Source Before Exercising Deputy Privileges

Privileged pipelines should not trust a workflow merely because its name or path looks right. The origin and version of execution logic must be verified.

- Pin reusable workflows/actions to commit SHAs or immutable revisions.
- Verify repository ID, owner, workflow ID/path, and workflow revision.
- Verify trigger and ref: protected branch/tag versus pull request/fork.
- Check full commit SHA and review/required check status.
- Distinguish source revision from shared workflow revision.
- Monitor changes to permissions, secret mappings, runners, and deploy logic.
- Do not check out the current branch instead of the event-identified commit.
- Store workflow/source claims in provenance and decision records.

Even a reviewed workflow can receive malicious inputs. Verifying the workflow is the first step; per-request authorization and validation are still required.

## 9. Validating Inputs and Preventing Caller Control of Commands

Payloads, workflow inputs, event fields, and artifact metadata are untrusted data until authenticated and semantically checked.

Validate:

- Schema version, data types, length, size, and element counts.
- Repository, branch, tag, environment, namespace, and registry against allowlists.
- Action within supported enum; never accept arbitrary commands or scripts.
- Target derived or verified from server-side mappings.
- Artifact reference includes exact repository, run/attempt, and digest.
- URL/host restricted to approved endpoints.
- Paths canonicalized and confined to the intended workspace.
- Sensitive values never accepted from regular inputs, such as secrets, signing keys, or role names.

Never concatenate inputs directly into shell commands, URLs, SQL, file paths, or resource names. Prefer parameterized APIs and argument arrays; quote properly for the shell when spawning processes is unavoidable. Also enforce semantic authorization: `environment=production` may be the right data type, yet the caller may lack permission to select that environment.

## 10. Verifying Artifacts Before the Deputy Signs, Publishes, or Deploys

Do not let the deputy exercise signing or deployment privileges merely because a caller sent a URL or tag. Artifacts must be bound to the producer run and verified for content.

1. Retrieve the artifact from the repository/run/attempt identified in the handoff.
2. Verify producer identity, workflow revision, source commit, and trigger.
3. Recompute the content digest after download.
4. Compare the digest against the handoff manifest and provenance subject.
5. Verify signature/attestation against an independent trust root.
6. Verify SBOM, scan results, and policy decisions referencing that exact digest.
7. Confirm the artifact has not been revoked or quarantined.
8. Grant sign/promote/deploy capabilities only after all conditions pass.

Tags like `latest`, `stable`, or `release` are movable labels. Use immutable digests as content identifiers. If an artifact is repackaged, record input digest, output digest, and transformation lineage.

## 11. Isolating Untrusted Code from Privileged Jobs

A common mistake is letting pull-request jobs share runners, workspaces, or environments with signing/deploying jobs. PR code can modify scripts, build hooks, package lifecycles, or configuration files later executed by privileged jobs.

- Run lint/test/scan for forks on ephemeral runners with no production secrets.
- Deny untrusted jobs access to signing keys, registry write tokens, or cloud deploy roles.
- Do not execute scripts from PR-created artifacts inside privileged jobs.
- When transferring reports to trusted jobs, validate schemas and handle them as data, never execute contents.
- Use separate runner pools and caches between PRs/forks and releases.
- Clean up workspaces, processes, credential helpers, and caches after jobs.
- Only release jobs on protected sources may request signing/publishing capabilities under policy.
- Separate report upload from scanning when uploading needs credentials while scanning processes untrusted source.

A PR artifact may be scanned and stored for review, yet must never automatically gain higher trust merely because the source pipeline completed successfully.

## 12. Designing Secure Brokers or Trigger Receivers

Brokers frequently accept requests from multiple callers and invoke downstream systems with their own privileges. This is a prime place to become a confused deputy if the broker only checks authentication.

A broker must:

- Authenticate request origin via webhook signature, OIDC, mTLS, or official mechanism.
- Map the authenticated principal to a source/action/target allowlist.
- Validate payloads and reject fields outside the contract.
- Issue narrow-scoped capabilities or downstream requests.
- Preserve source identity, event ID, and correlation ID in messages.
- Verify approvals/policies before sensitive actions.
- Enforce idempotency to block duplicates/replays.
- Revalidate permissions when messages are processed after queuing delays.
- Audit both allow and deny decisions.
- Never return internal details or tokens in error responses.

A broker should not accept arbitrary `target`, `role`, or `command` values and execute them with its own privileges. Use fixed mappings and server-side policies.

## 13. Limiting Permissions of Reusable Workflows and Shared Pipelines

Reusable workflows called from other repositories must check the caller and scope permissions per job.

- Pin workflows/actions to immutable revisions.
- Allowlist caller repositories/projects using stable IDs.
- Verify caller workflow ID/path, ref, and trigger.
- Declare input schemas and output schemas.
- Pass secrets explicitly; avoid inheriting all secrets.
- Do not let the callee use its own token to access repositories arbitrarily chosen by the caller.
- Separate build/scan jobs from sign/publish/deploy jobs.
- Record caller identity and callee revision in provenance.
- Gate permission and secret mapping changes through review.

If a callee serves multiple callers, establish the maximum privilege level permitted for each caller. Never grant everyone a shared privilege equal to the highest-privileged caller.

## 14. Controlling OIDC and Workload Federation

OIDC can eliminate long-lived secrets, yet overly broad trust policies still create confused deputies. Target services must bind tokens to specific workloads.

Check:

- Exact, managed issuer.
- Audience dedicated to the target service.
- Subject/claims specifying repository, workflow, ref, and environment.
- Short token lifetime; never store tokens in artifacts/caches.
- Trust policy permitting only required actions/resources.
- Never accept tokens merely because the issuer belongs to the CI platform.
- Never let callers arbitrarily set claims or audiences.
- Revalidate target and action at the target service.

An OIDC token authenticates the workload, while authorization remains the target service's decision. Do not share a single trust rule for signing, registry admin, and production deployment when their scopes differ.

## 15. Approvals and Protected Environments Must Bind to Exact Digests

Approval is only meaningful when approvers know which action they are authorizing on which asset. If approval binds to a movable tag or generic request, the artifact can change after approval.

An approval record should bind:

- Caller/source identity and workflow run.
- Specific action, e.g., deploy or promote.
- Target environment/resource.
- Artifact digest and source commit.
- Policy decision, scan/provenance evidence, and change ticket.
- Approver identity, timestamp, justification, and expiration.
- Revocation conditions if digest, target, or source changes.

If the artifact digest changes after approval, require fresh evaluation/approval per policy. Never reuse an old approval for new content merely because the version label stayed the same.

## 16. Preventing Replay, Queue-Based Confused Deputy, and Asynchronous Handling Issues

An event may be valid when enqueued yet invalid when processed by a consumer. Branches can be deleted, tokens revoked, approvals expired, or artifacts quarantined while a message waits.

- Attach event ID, issued time, expiry, and correlation ID.
- Persist idempotency state and processing outcome.
- Limit message TTL and retry budgets.
- Re-verify source/action/target before executing sensitive actions.
- Do not let stale events overwrite newer state.
- Revalidate approval, policy, and artifact trust upon dequeuing.
- Use dead-letter queues with dedicated access controls and retention.
- Do not let messages arbitrarily select consumers, queues, or privileged roles.

If the consumer cannot re-verify permissions or artifact state, keep it pending/blocked for investigation rather than proceeding on stale authority.

## 17. Separating Trigger, Signing, Promotion, and Deployment

Permission to trigger a pipeline must not equate to permission to sign artifacts or deploy to production. Each stage carries distinct risks and authorization rules.

Reference architecture:

```mermaid
flowchart TD
    A[Untrusted or approved caller] --> B[Authenticated trigger receiver]
    B --> C[Authorize source, action and target]
    C --> D{Request allowed?}
    D -->|No| X[Reject and audit]
    D -->|Yes| E[Unprivileged build/scan job]
    E --> F[Validate artifact digest and provenance]
    F --> G[Policy and approval gate]
    G --> H{Approved for release?}
    H -->|No| X
    H -->|Yes| I[Short-lived signing/publish capability]
    I --> J[Promote exact digest]
    J --> K[Deployment controller with target-scoped identity]
    K --> L[Verify runtime digest and record audit]
```

The trigger receiver only ingests and authenticates requests. Build/scan jobs process source with low privileges. The signing service only signs digests satisfying policy. The deployment controller independently verifies approval and target, using its own identity to modify only the right environment.

## 18. Example Authorization Policy for a Broker

The YAML snippet below illustrates policy structure; it is not the schema of a specific CI provider:

```yaml
delegationPolicy:
  caller:
    repository_id: "approved-service-repository"
    workflow_id: "release-workflow"
    ref: "refs/heads/main"
    require_protected_ref: true
  action: "request-staging-deploy"
  target:
    environment: "staging"
    service_id: "service-api"
  artifact:
    require_digest: true
    require_verified_provenance: true
    require_security_gate: true
  capability:
    scope: "deploy:staging/service-api"
    max_lifetime_seconds: 300
    single_use: true
  approval:
    required: false
  audit:
    preserve_initiator: true
    record_effective_principal: true
```

Production policies should have dedicated targets and mandatory approvals per organizational rules. Never allow callers to override `action`, `target`, `scope`, or `approval.required`. The broker loads policies from a governed source, never from request payloads.

## 19. Handling Rejections and Indeterminate States

A secure deputy must emit unambiguous outcomes when evidence is insufficient:

| Status | Meaning | Action |
|---|---|---|
| `ACCEPTED` | Request authenticated and authorized; downstream created | Return event/job ID; do not claim action completed |
| `REJECTED_AUTHN` | Invalid identity, signature, or token | Do not execute; audit and alert appropriately |
| `REJECTED_AUTHZ` | Caller lacks permission for action/target | Do not execute; record policy reason |
| `INVALID_INPUT` | Invalid payload/schema/target | Reject before calling downstream |
| `REPLAYED` | Event/token already used or expired | Do not re-execute |
| `PENDING_APPROVAL` | Additional approval required | Hold state; do not escalate privileges |
| `INCOMPLETE` | Unable to verify artifact/policy/identity | Do not execute sensitive actions |
| `FAILED` | Downstream action failed | Record partial effects and reconcile |
| `UNKNOWN` | Uncertain whether action occurred | Query downstream; do not blindly retry |

`ACCEPTED` only means the request was accepted for processing. Never interpret it as deployment success. When responses are lost after downstream execution, use idempotency keys and query state before retrying.

## 20. Testing to Prove the Deputy Cannot Be Exploited

Testing must cover both positive and negative cases. The objective is proving an authorized caller can only execute actions within its granted scope.

- Allowlisted caller requests permitted action/target and succeeds.
- Another repository or workflow is rejected even with a valid token issuer.
- Protected branch is accepted; fork/unprotected ref cannot use production permissions.
- Caller requesting an out-of-allowlist target is rejected.
- Caller supplying arbitrary roles, commands, URLs, or secret names is rejected.
- Token with right issuer yet wrong audience/subject is rejected.
- Mismatched artifact digest or invalid provenance is quarantined.
- Scan job cannot read signing secrets or deploy tokens.
- Replayed/duplicate events produce no duplicate side effects.
- Old approvals do not apply to new digests.
- Queued messages are revalidated after approvals/tokens expire.
- Broker logs exact initiator and effective principal without leaking tokens.
- When policy service/identity provider is unavailable, status becomes incomplete/blocked per policy.

Test with canary tokens and staging targets. Never use real production privileges to test privilege escalation. Record test results, policy revisions, and reviewers.

## 21. Responding When a Privileged Pipeline Is Exploited

When confused deputy abuse or credential misuse is suspected:

1. Identify caller, deputy, effective principal, action, and target.
2. Pause related triggers or workflows; revoke capabilities/tokens if needed.
3. Inspect events, payloads, OIDC claims, broker decisions, and downstream runs.
4. Enumerate read, published, signed, or promoted artifacts; verify digests/provenance.
5. Check deployments, resources, and data that may have been impacted.
6. Isolate runners or service identities showing signs of compromise.
7. Rotate credentials and tighten broadened trust policies/allowlists.
8. Roll back or quarantine artifacts/resources per incident response decisions.
9. Preserve logs, decision records, queue messages, and audit events.
10. Run negative tests after remediation before reopening flows.

Do not merely patch the workflow to reject future requests. Determine all actions already executed using deputy privileges during the exposure window.

## 22. Confused Deputy Prevention Checklist in CI/CD

- [ ] Caller, deputy, effective principal, action, and target are identified separately.
- [ ] Authentication and authorization are two independent steps.
- [ ] Policies use explicit source–action–target triples and clear context conditions.
- [ ] Admin service accounts or group-wide tokens are not used as default privileges.
- [ ] Ambient authority on runners/jobs is eliminated or constrained.
- [ ] Delegated capabilities carry specific scope, target, TTL, and request ID.
- [ ] Caller identity is preserved across webhooks, brokers, queues, and downstream steps.
- [ ] Workflows/reusable workflows are pinned and verified for revision.
- [ ] Inputs are validated for schema, semantics, and allowlists; arbitrary commands/roles are rejected.
- [ ] Artifacts are fetched by ID/run and verified for digest, signature, provenance, and SBOM.
- [ ] PR/fork code never executes inside jobs holding secrets, signing keys, or deploy roles.
- [ ] Trigger, build, scan, sign, promote, and deploy permissions are separated.
- [ ] OIDC trust policies bind issuer, audience, subject, repository, workflow, and ref.
- [ ] Approvals bind to specific digests and targets; digest changes require re-evaluation.
- [ ] Queues/events enforce anti-replay, deduplication, and revalidation before sensitive actions.
- [ ] Rejections/incompletes are audited; no silent fallbacks or fail-open behavior.
- [ ] Negative tests cover invalid callers, targets, tokens, and artifacts.
- [ ] Playbooks exist for credential revocation, artifact quarantine, and downstream effect investigation.

## 23. Records to Retain for Auditing

For every request executed or rejected by a deputy, retain:

1. **Caller:** user/workload identity, repository/project ID, workflow ID/revision, run ID/attempt, trigger, and issuer/audience/subject.
2. **Deputy:** service identity, workflow/job, runner ID/pool, credential/capability ID, and effective permissions.
3. **Request:** event/request ID, correlation ID, timestamp, schema version, action, and payload digest.
4. **Target:** repository, artifact digest, registry namespace, environment/resource ID, and blast radius.
5. **Authorization:** policy ID/revision, allowlist, source–action–target conditions, and decision reason.
6. **Artifact evidence:** producer run, source commit, workflow revision, digest, signature, provenance, SBOM, and scan results.
7. **Approval:** approver identity, timestamp, justification, change ticket, approved digest/target, and expiry.
8. **Execution:** downstream job/deployment ID, effective principal, final state, partial effects, and idempotency key.
9. **Response:** rejections, replays, exceptions, incidents, credential rotations, quarantines, and remediations.
10. **Integrity/retention:** storage location, record digest/signature, read/modify/delete permissions, retention, and holds.

Review whenever adding brokers, reusable workflows, cross-repository triggers, cloud federations, or deployment controllers. Privileged pipelines should only execute actions the caller is authorized to request and policy permits; a deputy's identity must never be used to expand the caller's privileges. Preserving caller context, scoping capabilities, verifying artifacts, and auditing the entire chain are essential for safe pipeline handoffs.

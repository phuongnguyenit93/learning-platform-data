# Verifying Expired Exceptions and Input Changes Invalidate Approvals

A security exception or approval in a CI/CD pipeline is valid only for the exact content, scope, conditions, and time window approved. A vulnerability waiver may apply solely to one artifact digest; a deployment approval may apply solely to one manifest, environment, and change window; a runner exception may permit only a specific workflow group during remediation. Once the validity period ends, the exception must cease taking effect. Whenever critical inputs change, the prior decision no longer proves the new content was evaluated.

Risk emerges when pipelines check approval status only when creating the request. While queued, an artifact might be rebuilt, a tag might move to another digest, a dependency lockfile might change, a manifest might be re-rendered, a policy might update, or an approver might lose authority. A job retry might also reuse an old approval after a change window closed. If a system checks only an `approved=true` flag, it can execute an action that was never approved.

This lesson explains how to verify expiration, revocation, and validity of exceptions/approvals at execution checkpoints. Key areas include binding decisions to immutable payloads, identifying which inputs invalidate approvals, checking evidence freshness, verifying approver authority and targets, handling clocks/revocations/caches, and testing edge cases. The goal is guaranteeing every privileged action occurs only while decisions remain valid and actual content matches what was approved.

## Learning Objectives

After completing this lesson, learners can:

- Distinguish approvals, waivers, exceptions, risk acceptances, and break-glass access.
- Specify validity windows, start/end boundaries, and revocation states.
- Identify immutable inputs requiring binding inside approval payloads.
- Classify invalidating material changes vs. non-impacting metadata changes.
- Verify expiry, revocation, approver authority, and policy version prior to actions.
- Confirm artifacts/configurations/evidence still match the approved payload.
- Design revalidation across retries, promotions, multi-stage rollouts, and deployments.
- Handle clock skew, caching, outages, and stale evidence.
- Audit decisions, validation checks, and invalidation causes.
- Test expiry boundaries, replays, mutations, revocations, and bypass attempts.

## 1. Distinguishing Approvals, Exceptions, and Waivers

### Approvals for Specific Actions

An approval authorizes a defined change or action within an explicit scope. Examples:

- Approving a release candidate with a specific artifact digest.
- Approving a deployment plan for a cluster/namespace.
- Approving an OIDC trust policy change.
- Approving a runner image or network profile update.
- Approving promotion of a digest from candidate registry to release registry.

Approvals must state who holds decision authority, what content is approved, which environments/resources are affected, which actions are permitted, and the validity period.

### Exceptions and Waivers

An exception/waiver is a bounded exemption from a control or policy. Examples:

- Temporarily accepting a specific finding in an artifact.
- Temporarily permitting a runner to use a dedicated network route.
- Exempting a scan rule while remediating a false positive.
- Allowing a release to use compensating controls while an auxiliary scanner is down.

Exceptions do not replace approvals for all related actions. A vulnerability waiver does not grant production deploy rights; a runner exception does not authorize publishing artifacts.

### Risk Acceptance and Break-Glass

Risk acceptance is a formal decision by an authorized risk owner regarding residual risk. Records must specify threat, asset, impact, compensating controls, scope, expiry, and review conditions. Risk acceptance does not automatically alter technical gate states; the policy engine must know exactly which control is exempted and within what bounds.

Break-glass is tightly scoped, short-lived emergency access triggered under incident policy. It requires an incident ID, verified principal, emergency approver/authority, action, target, expiry, and post-incident review. Never use break-glass to extend an expired waiver.

| Type | Question answered | Required evidence |
|---|---|---|
| Approval | Is this specific change permitted to execute? | Payload, approver, scope, policy, validity |
| Waiver | Which control/finding is exempted, and within what bounds? | Finding/control ID, subject, compensating control, expiry |
| Risk acceptance | Who accepts residual risk and why? | Risk statement, impact, owner, expiry |
| Break-glass | Who is permitted to perform which emergency action? | Incident, principal, scope, authority, audit |
| Revalidation | Does the old decision still fit current state? | Current inputs, digest comparison, expiry/revocation check |

## 2. Defining Validity Windows

### Use Explicit Boundary Intervals

A record should carry `notBefore` and `expiresAt`. A clear, verifiable rule is a half-open validity interval:

~~~text
notBefore <= trusted_current_time < expiresAt
~~~

At `notBefore`, the record becomes active. At `expiresAt`, the record is expired. Never round timestamps to minutes or days if doing so unintentionally extends validity.

Use UTC timestamps with explicit timezones, such as ISO 8601. Never rely on timezone-less date strings, local runner clocks, or job-supplied timestamps as decision inputs.

### Set Expiry by Purpose

- Release approvals: bound to change windows or short durations sufficient for rollout.
- Vulnerability waivers: until committed remediation date, with mid-term reviews where needed.
- Runner/network exceptions: bounded to the incident/change and lifespan of the special configuration.
- Trust policy exceptions: short durations, frequent reviews, and revocation conditions.
- Break-glass: shortest window necessary for the emergency action.
- Evidence: separate freshness windows, potentially shorter than approval expiry.

Never configure long expiries merely to avoid re-approval workflows. If an extension is needed, issue a fresh decision or renewal record per policy after re-evaluating evidence and risk.

### No Silent Renewals

When a record approaches expiration:

- Notify owner and approver.
- Require review before expiry.
- Verify findings/compensating controls remain accurate.
- Verify artifacts, environments, and scopes remain unchanged.
- Issue a new record with a new expiry if approved.

Never push `expiresAt` forward automatically merely because a pipeline is still running. Never mutate signed or historical records; renewals must generate new events linked to prior records.

### Validate at the Right Time

Check expiry at minimum:

1. When creating the request or queuing the approval.
2. When the approver renders the decision.
3. When the gate prepares to grant downstream access.
4. Immediately before publishing, promoting, signing, or deploying.
5. Before each rollout wave or follow-on step if change windows might expire mid-flight.
6. Upon retrying after timeouts or worker restarts.
7. Upon resuming a paused pipeline.

Checking only at request creation is insufficient because state can change before execution occurs.

## 3. Binding Approvals to Immutable Payloads

### Payloads Must Describe Exactly What Was Approved

Approval payloads must include fields governing content and scope:

- Change/request ID.
- Service, repository, and source revision.
- Workflow definition/reusable workflow revision.
- Artifact/package coordinate and digest.
- Dependency lockfile or materials digest where applicable.
- SBOM, provenance, signature, and scan evidence references/digests.
- Deployment configuration revision and rendered manifest/plan digest.
- Environment, account, cluster, namespace, and resource.
- Permitted actions.
- Policy ID/version.
- Exception/waiver ID and exempted controls.
- Approver identity/authority.
- `notBefore`, `expiresAt`, nonce, and execution intent.

Not every approval type needs every field. Schemas must specify required fields by action and risk tier. Never omit security-relevant fields merely to simplify payloads.

### Canonicalization and Digests

Before computing digests:

- Use an explicit schema version.
- Normalize encodings and timestamps.
- Normalize key, resource, and action ordering.
- Explicitly define which fields are material inputs.
- Preserve all values affecting permissions, artifacts, or targets.
- Strip presentation fields proven not to affect execution per policy.
- Never place secret values, tokens, or private keys inside payloads.
- Compute digests over the canonicalized representation.

Approval records must store the payload digest, schema/canonicalization version, and references to immutable contents. If any material payload field changes, the new digest differs and the prior approval cannot apply.

### Approvals Bind to Both Subject and Scope

An approval for image digest A in staging cannot automatically apply to digest B in production. A waiver for a specific package cannot cover a package sharing the same name with a different digest. An approval for namespace A must not expand to namespace B.

Subject identifies content; scope identifies where and which action. Both must be independently verified.

### Never Use Mutable Tags as Sole Identity

Tags/versions aid lookup yet can move. For artifacts, bind digests. For source, bind commits/revisions. For workflows/actions, pin revisions or immutable references per policy. For manifests, bind rendered digests/plans. For configurations, bind versions or snapshot digests.

## 4. Input Changes That Invalidate Approvals

### Artifact and Build Material Changes

The following changes normally require invalidation:

- Artifact digest or platform manifest digest changes.
- Package repository, namespace, or coordinate changes.
- Rebuilds sharing a version yet producing a different output digest.
- Base images or compilers/toolchains change when governed by build policy.
- Dependency lockfiles, resolved dependencies, or submodule revisions change.
- Build parameters affecting outputs change.
- Provenance subject or builder identity no longer matches.
- Signatures, signer identities, or trust roots are revoked.
- SBOMs or scan reports reference a different subject.
- Artifacts are quarantined, revoked, or acquire new findings above thresholds.

Never treat matching version strings as proof artifacts are identical.

### Source, Workflow, and Runner Changes

Approvals may become invalid when:

- Source commits change.
- Workflow files or reusable workflow revisions change.
- External action/plugin references change.
- Job permissions or token scopes change.
- Runner image digests, agent versions, or trust tiers change.
- Build scripts or commands change.
- Cache/materials provenance changes in ways affecting outputs.
- Runners shift to pools with different isolation/network profiles.
- Identity claims or environment protections change.

A new workflow revision can alter the exact conditions that built the artifact. Bind the exact executed revision, not just repository and branch.

### Deployment Configuration and Scope Changes

The following require re-review/re-approval per policy:

- Rendered manifest or Terraform plan digest differs.
- Helm values, Kustomize overlays, or chart packages change.
- Image digests inside manifests change.
- Resources, actions, namespaces, clusters, accounts, or regions change.
- Service accounts, IAM roles, capabilities, or network rules change.
- Migrations, hooks, or rollout strategies change.
- Change windows or target environments change.
- Secret references/versions change when affecting content or privileges.
- Admission/deployment policy versions change and require re-evaluation.

If a recalculated output plan differs from the approved plan, never apply the new plan under the old approval.

### Policy, Approver, or Trust Context Changes

Approvals must be denied or invalidated when:

- Policy versions are revoked or introduce rules requiring re-approval.
- Approvers lose roles/authority before execution.
- Approvals are revoked.
- Trust roots, signer allowlists, or identity providers are compromised.
- Exceptions are revoked or finding severity shifts.
- Evidence exits its freshness window.
- Targets enter quarantine or incident hold.
- Approvals are used for a different execution intent.

Introducing a new policy version does not always invalidate every existing approval. Policies must define compatibility and revalidation rules. Whenever compatibility with older versions cannot be proven, fail closed.

## 5. Distinguishing Material Changes from Metadata Changes

### Not Every Change Requires Fresh Approval

Changes affecting display only might not alter decisions. Examples:

- Editing titles or descriptions not used during execution.
- Adding documentation links.
- Updating comments that do not affect scripts or templates.
- Editing classification labels unused by policies.

Exclude fields from canonical payloads only when schemas and policies explicitly confirm those fields do not affect execution. Never guess that a field is mere metadata because its name sounds minor.

### Classifying Material Inputs

- Identity inputs: subject, issuer, audience, principal, signer.
- Content inputs: source, artifact, dependencies, build materials.
- Execution inputs: workflow, action, runner image, commands, toolchain.
- Configuration inputs: manifests, plans, values, policies, environment variables.
- Scope inputs: targets, resources, actions, environments, accounts.
- Evidence inputs: provenance, SBOMs, scans, tests, approvals, attestations.
- Validity inputs: time windows, expiry, revocation, nonces, policy compatibility.

When an input group changes, validators need clear rules for invalidation, evidence refreshes, or additional reviews.

### Controlled Change Classification

| Change type | Behavior |
|---|---|
| Non-material metadata | Retain approval if schema confirms zero impact on execution |
| Evidence refresh for same subject | Revalidate evidence; may retain approval if policy permits |
| Evidence subject/digest change | Invalidate or require new approval |
| Artifact/config/scope change | Invalidate and require fresh review |
| Policy/authority change | Apply compatibility/re-approval rules |
| Expiry/revocation | Deny execution |
| Unknown/ambiguous | Pause or fail closed |

Never allow proposers to self-declare change classifications to keep approvals. Classification must be enforced by the policy engine or authorized reviewers.

## 6. Verifying Active Exceptions and Waivers

### Exception Records Require Specific Scope

An exception record should specify:

- Exception ID and exempted policy/control.
- Finding/risk ID.
- Subject artifact/config digest or resource identity.
- Repository/service/environment.
- Permitted actions and prohibited actions.
- Compensating controls.
- Risk owner and approver.
- `created`/`notBefore`/`expiresAt`.
- Review date and remediation deadline.
- Revocation status/reason.
- Evidence references and audit ID.

Never apply a repository-wide waiver across all artifacts when risk was assessed only for one specific digest.

### Checking Status and Revocation

Before executing actions, validators must verify:

- Record exists and signatures/integrity are valid.
- Record is neither revoked nor suspended.
- Exception matches the exact control/finding.
- Subject and scope match.
- Current time falls within the validity window.
- Risk owner/approver still holds authority per policy.
- Compensating controls remain active.
- Remediation deadlines have not lapsed per rules.
- Zero active incident holds or newer policy overrides apply.

If services cannot verify revocation status or record integrity, never assume exceptions remain valid.

### Exceptions Do Not Widen Privileges

A waiver temporarily accepting a finding never permits:

- Changing artifact digests.
- Bypassing signatures/provenance unless explicitly stated.
- Deploying to different environments.
- Expanding resource scope.
- Elevating credential permissions.
- Skipping approvals on unrelated changes.
- Reusing waivers across different releases.

Every exemption waives solely the exact control, subject, and scope recorded.

## 7. Verifying Evidence Freshness

### Evidence Carries Its Own Lifespan

An unexpired approval does not guarantee all evidence remains current. Examples:

- Vulnerability scans may require reruns when databases update or artifacts change.
- Approvals may expire when change windows end.
- Provenance can remain valid if subject digests stay unchanged and signer trust remains active.
- Threat intelligence or revocation lists may need refreshing prior to deployment.
- Test results may no longer apply if source/configs change.

Record creation times, subject digests/revisions, tool/versions, policy versions, database/feed versions, freshness windows, signatures/integrity, and revocation states separately.

### Freshness Policies by Evidence Type

| Evidence | Verification criteria |
|---|---|
| Provenance | Subject, builder, materials, and signatures match |
| SBOM | Bound to exact artifact digest and valid schema |
| Vulnerability scan | Subject matches, scanner/database current per policy |
| Secret scan | Source revision/artifact matches and scan coverage complete |
| Test attestation | Source/artifact and test suite revision match |
| Approval | Payload digest, approver authority, and expiry valid |
| Exception/waiver | Subject/control/scope match, unexpired/unrevoked |
| Trust/revocation data | Trust roots/signers still accepted at execution time |

### When Evidence Is Stale

- Never convert stale evidence into a pass.
- Determine whether evidence can refresh without altering the subject.
- If the subject changed, generate fresh evidence and re-evaluate approvals.
- If tool/database versions changed while the subject held steady, apply policy compatibility rules.
- If freshness cannot be verified, pause/block per requirement level.

## 8. Revalidation at Every Trust Boundary

### Do Not Validate Only at Approval Time

Approvals may originate in a release service while actions occur at registries or deployment APIs. Every boundary must verify the data it governs:

- Registries check digests, publishers, and promotion authorization.
- Signing services check builder identities, provenance, and policies.
- Credential brokers check approvals/exceptions and scope before minting tokens.
- Deployment APIs check targets, actions, plan digests, and validity.
- Admission controllers check artifact identities, signers, and runtime policies.
- GitOps controllers check revisions and authorization prior to reconciliation.

An upstream gate never substitutes for enforcement where privileged actions actually execute.

### Standard Validation Sequence

1. Fetch approvals/exceptions from authoritative sources.
2. Verify signatures/integrity and schema versions.
3. Check revoked/suspended status.
4. Retrieve trusted current time and verify `notBefore`/`expiresAt`.
5. Verify approver/risk owner authority.
6. Compute or fetch the current payload's digest.
7. Compare subject, configuration, and scope.
8. Verify policy compatibility/version.
9. Verify evidence freshness and revocations.
10. Check for incident holds/quarantines.
11. Issue least-privilege access if all conditions hold.
12. Emit decision events linked to execution IDs.

Ordering may vary by architecture, yet no mandatory condition may be omitted.

### Revalidate Before Every Side Effect

Side effects are actions altering state or privileges: publishing, signing, promoting, granting credentials, deploying, updating policies, or modifying resources. Revalidate immediately before side effects to shrink the TOCTOU window between approval and execution.

For multi-wave deployments, each wave must verify approvals remain unexpired, targets remain in scope, and artifacts/configs still match.

## 9. Handling Retries, Resumes, and Replays

### Retries Do Not Mint New Privileges

When requests time out, clients may not know whether servers applied side effects. Use operation IDs/idempotency keys to query state. Retries count as the identical execution only when payload digests remain unchanged, subject/scope remain unchanged, approvals stay valid, exceptions stay unrevoked, operation IDs match the original request, and policy permits retries within the validity window.

Once expired, never proceed merely because an operation started earlier—unless policy defines explicit rules for in-flight operations producing no new side effects.

### Resuming Paused Pipelines

Upon resume:

- Re-read approvals/exceptions from authoritative sources.
- Check current expiry and revocation status.
- Verify source/artifact/config digests.
- Check evidence freshness.
- Verify identities and targets.
- Check change windows and policy versions.
- Record fresh decision events for the resume.

Never rely on approval state serialized inside workspaces or stale environment variables.

### Preventing Replays

Use unique nonces/request IDs bound to payload digests and execution intent. Approvals consumed by one release must not apply to another. When redeployments are needed, policy must classify whether it is an idempotent retry of the same request or a new change needing fresh approval.

## 10. Clocks, Caching, and State Verifiability

### Trusted Time Sources

Expiry checks must use time from control planes or trusted time services. Never rely on runner clocks if runners can be altered or drift. Record UTC timestamps and monitor clock drift.

Define maximum tolerated clock skew, behavior when time sources are unreachable, handling of timezone-less timestamps, `notBefore`/`expiresAt` boundaries, maximum cache lifetimes for validity decisions, and logging of clock sources/observed times.

If clock uncertainty exceeds thresholds, pause sensitive actions instead of stretching validity windows.

### Caching Approvals and Revocations

Caching improves availability yet risks serving revoked or expired records. When caching is used:

- Cache only signed immutable records.
- Include both approval ID and payload digest in cache keys.
- Never let TTLs exceed record expiry.
- Revocation checks must run online or use bounded-freshness revocation snapshots.
- Disable caching during incident holds or trust compromises.
- Prevent jobs from modifying cache entries.
- Record cache hits and verification timestamps.

If revocations cannot be verified within freshness limits, fail closed for critical actions.

### Approval Service Outages

When approval services or policy engines are unreachable:

- Never assume approvals remain valid by default.
- Never fabricate approvals on runners.
- Pause and allow only steps without side effects.
- Use fallbacks only if policy-approved signed snapshots/verifiers exist.
- Fallbacks still require expiry, revocation freshness, and auditing.
- Post-recovery, reconcile all decisions and executions attempted during the outage.

## 11. Handling Changes Occurring Post-Approval

### Detecting Changes

Changes can stem from new commits/force pushes, workflow/reusable action updates, runner image rollouts, fresh dependency resolutions, artifact tag movements/registry overwrites, altered manifest renders, policy updates, permission/role shifts, secret version rotations, trust root/signer revocations, environment/resource drift, fresh findings, or altered vulnerability thresholds.

Every change event must link to pending or issued approvals/exceptions.

### Invalidation and Re-Approval

When material inputs change:

1. Mark affected approvals/exceptions `INVALIDATED` or `SUSPENDED`.
2. Block subsequent side effects.
3. Record old and new inputs, digests, and source events.
4. Determine which evidence must be regenerated.
5. Construct fresh payloads.
6. Rerun reviews and mandatory gates.
7. Request fresh approvals from proper authorities.
8. Record lineage linking old and new records.
9. Resume only once all bindings validate.

Never edit approved payloads or swap digests inside historical records.

### Mid-Rollout Changes

If policies, approvals, or exceptions are revoked mid-rollout:

- Halt subsequent waves.
- Issue zero additional credentials.
- Revoke active credentials where possible.
- Inventory altered vs. unaltered resources.
- Assess rollback vs. forward-fix under incident/change authority.
- Issue fresh approvals if proceeding is necessary.
- Verify actual state before resuming.

Never assume rollbacks are always safe; database migrations or irreversible changes require dedicated decisions.

## 12. Typical Invalidation Examples

### Artifact Rebuilt Under Same Version

An image tagged `v5.1` passed scans and approval. Later it rebuilds under the same tag, producing a new digest due to dependency or build environment changes.

- Prior approval references the previous digest.
- Old scans/provenance do not apply to the new digest.
- Registries must refuse to promote the new digest with the old approval.
- Generate fresh evidence and approvals for the new digest.

### Manifest Changed Post-Approval

A deployment manifest was rendered and approved. Before applying, values changed to elevate privileges or add resources.

- Rendered digest differs.
- Approval becomes `INVALIDATED`.
- New plan requires review and approval.
- Deployment API rejects the new plan using the old approval.

### Vulnerability Waiver Expired

A waiver for a specific finding expires while a release waits in queue for a production window.

- Gate checks expiry right before promotion/deployment.
- Waiver is no longer active.
- Finding reverts to blocking status per policy.
- Risk owners may review a new record, yet silent renewal is barred.
- Zero production credentials issue without valid decisions.

### Approver Lost Authority

Someone approved a release while holding authorized group membership, then lost permissions before deployment. If policy mandates active authority at execution time, the approval becomes invalidated or requires re-approval. Validators verify current authority, not merely historical signatures.

### Trust Root Revoked

An artifact held a valid signature at build time, yet the trust root was revoked prior to release. Verifiers check current trust/revocation state; if policy flags the chain untrusted, the release pauses/blocks for re-evaluation per incident/security policy.

## 13. Designing Expiry and Invalidation Policies

| Condition | Decision | Next action |
|---|---|---|
| Approval unexpired, payload matches | `VALID` | Proceed within scope |
| Approval expired | `EXPIRED` | Block, require fresh approval |
| Exception revoked | `REVOKED` | Enforce baseline gate |
| Artifact digest differs | `INVALIDATED` | Rescan/re-attest/re-review |
| Config/plan digest differs | `INVALIDATED` | Re-render/review/approve |
| Target/scope differs | `INVALIDATED` | Issue scoped approval |
| Evidence stale | `PENDING`/`INVALID` | Refresh evidence or block |
| Approver lost authority | `INVALIDATED` per policy | Re-approval by valid principal |
| Policy version revoked | `INVALIDATED` if incompatible | Re-evaluate under current policy |
| Revocation service unavailable | `UNKNOWN` | Fail closed for critical actions |
| Schema-permitted metadata-only change | `VALID` | Audit, keep payload unchanged |
| Unclear input classification | `UNKNOWN` | Pause and review |

States requiring distinction: `VALID`, `EXPIRED`, `REVOKED`, `INVALIDATED`, `PENDING`, `UNKNOWN`, and `REJECTED`. Never map `UNKNOWN` or `PENDING` to `VALID`. Never rely on a single boolean when systems need to separate root causes and remediation actions.

When policy versions change, specify whether old versions are grandfathered, which changes force re-approval, which evidence requires refresh, migration deadlines, who decides compatibility, and how affected approvals/exceptions are revoked. Never let individual workflows pick whichever version is convenient.

## 14. Audits and Verification Evidence

### Log Every Validation Check

Each check should record:

- Approval/exception ID.
- Payload digest and schema version.
- Subject artifact/config/source digest.
- Policy ID/version.
- Current time and time source.
- `notBefore`/`expiresAt`.
- Revocation status and source.
- Approver/risk owner identity and authority status.
- Evidence references, digests, and freshness.
- Target/environment/action.
- Decision status and reason code.
- Cache hit/revocation snapshot age if applicable.
- Pipeline run/job/execution ID.
- Executing principal and credential grant ID.

Never log tokens, secret values, or private keys.

### Log Invalidation Events

When records become invalid, record record ID and before/after status, trigger event and source, old and new fields/digests, detection timestamp, side effects already incurred, credentials requiring revocation, notified owners, remediation/re-approval, and incident/change links.

### Protecting Audits

Store audits outside runners/workspaces with write/delete permissions separated from executors and proper retention. If audit stores become unreachable and auditing is mandatory, pause privileged actions per policy. Prevent executors from editing approval history or deleting invalidation events.

## 15. Runbook for Expired or Invalidated Approvals/Exceptions

### Upon Detecting Expiration

1. Block actions that have not started.
2. Withhold or revoke associated credentials.
3. Log expiry decision and trusted timestamp.
4. Notify owners/approvers.
5. Inspect remediation status and residual risk.
6. If proceeding is required, open a fresh request with current evidence.
7. Rerun approvals and mandatory gates.
8. Verify payload/scope prior to resuming.

### Upon Detecting Input Changes

1. Halt subsequent side effects.
2. Record old/new inputs and digests.
3. Identify approvals/exceptions dependent on those inputs.
4. Invalidate related records.
5. Determine which evidence still applies.
6. Regenerate scans/provenance/tests/plans as needed.
7. Review diffs and updated scope.
8. Obtain fresh approvals.
9. Revalidate before issuing privileges.
10. Record audits and update inventories/threat models if changes are significant.

### When Revocation Status Is Unverifiable

- Pause or block critical actions.
- Reject cached `VALID` decisions outside freshness windows.
- Escalate to approval/policy service owners.
- Restore verification paths or switch to approved fallbacks.
- Post-recovery, reconcile paused runs and any potential side effects.

## 16. Testing Expiry and Invalidation

Test inside sandboxes/staging using simulated clocks and identities. Never test by altering production clocks or weakening real trust roots.

| Scenario | Expected outcome |
|---|---|
| Time prior to `notBefore` | Deny |
| Time equal to `notBefore` | Active if other conditions pass |
| Time immediately before `expiresAt` | Active |
| Time equal to `expiresAt` | Expired |
| Time after `expiresAt` | Deny |
| Timestamp missing timezone | Deny or normalize per explicit schema |
| Runner clock skewed beyond threshold | Pause/block |
| Approval revoked after creation | Deny |
| Exception expires while queued | Revalidate and deny |
| Waiver bound to digest A while artifact is B | Invalidate |
| Tag unchanged while digest changed | Invalidate |
| Config/plan digest changed | Require new approval |
| Scope/target/environment changed | Reject old approval |
| Workflow/action revision changed | Revalidate per materiality policy |
| Dependency lockfile changed | Regenerate evidence and re-approve per policy |
| Scan evidence past freshness | Refresh or block |
| Policy version revoked | Invalidate per compatibility rules |
| Approver loses authority pre-execution | Deny or re-approve |
| Approval cache missed fresh revocation | Reject stale cache |
| Approval service unavailable | Fail closed for critical actions |
| Retry with same operation ID, unchanged payload, unexpired | Permit idempotent retry if policy allows |
| Retry post-expiry | Deny or require fresh request |
| Schema-excluded metadata-only change | Retain approval and log audit |
| Unknown input classification | Pause for review |
| Revocation mid-rollout | Halt next wave, revoke credentials |
| Approval replayed onto another release | Deny |
| Break-glass expired | Credentials cease functioning |

### Acceptance Criteria

- Every approval/exception carries explicit validity windows and scope.
- Expiry is verified against trusted time at the moment of side effects.
- Revocations are checked against authoritative sources or fresh snapshots.
- Payloads bind all material inputs.
- Artifact/config/scope/policy changes enforce explicit invalidation rules.
- Metadata-only fields are schema-defined, never proposer-selected.
- Evidence carries subject digests and freshness metadata.
- Retries/resumes never bypass expiry, revocation, or revalidation.
- Approval caches cannot hold valid status beyond expiry/revocation freshness.
- `UNKNOWN`/`PENDING` never map to pass.
- All critical trust boundaries enforce checks.
- Audits record decisions, reasons, digests, timestamps, and executors.
- Negative tests confirm expiry, mutation, revocation, replay, and clock skew are blocked.

## 17. Example: Waiver Expiring Before Deployment

An image with digest A passed scanning. A high-severity finding was temporarily accepted by the risk owner via an expirable waiver. The release pipeline received deployment approval for a change window.

1. Pipeline retrieves approval and waiver records from authoritative sources.
2. Validator verifies signatures, schemas, and revocation status.
3. Trusted time shows the waiver has passed `expiresAt`.
4. Gate marks the waiver `EXPIRED` and the finding reverts to blocking status per policy.
5. Deployment service receives no production credentials.
6. Pipeline logs decision event, waiver ID, finding ID, digest A, and timestamp.
7. Owner is notified to remediate or request fresh risk review.
8. If issuing a new waiver, evidence, compensating controls, and scope must be re-evaluated.
9. The old deployment approval is also checked for expiry; if the change window closed, fresh approval is required.
10. Proceed only once both approval and exception are valid and subject remains digest A.

Never extend old waivers by editing expiration dates. If the artifact rebuilds as digest B, a waiver bound to digest A does not apply to B; findings and evidence must be re-evaluated against B.

## 18. Example: Configuration Changed Post-Approval

A deployment plan was approved for image digest A, namespace `payments`, action update. Before execution, a values file updates, modifying the service account and adding a network rule.

1. Deployment controller re-renders the manifest/plan.
2. New rendered digest differs from the digest inside the approval payload.
3. Validator classifies the change as material because it affects privileges and networking.
4. Prior approval transitions to `INVALIDATED`.
5. Zero JIT credentials issue and the new plan is not applied.
6. System stores the diff between approved and current plans.
7. Security/platform reviewers assess IAM/network impacts.
8. Proposer submits a new change request and evidence.
9. Approver approves the new payload.
10. Deployment service revalidates and applies only the matching plan digest.

If the edit were purely a comment excluded from rendering/execution and permitted by schema, the approval could remain valid. Classification decisions require explicit rules and auditing.

## 19. Sample Approval and Exception Records

### Approval Record

~~~yaml
approval:
  id: "APR-0001"
  schema_version: "1"
  subject:
    source_revision: "git:..."
    workflow_revision: "git:..."
    artifact_digest: "sha256:..."
    config_digest: "sha256:..."
    plan_digest: "sha256:..."
  scope:
    environment: "production"
    targets:
      - "cluster-a/namespace/service-a"
    actions:
      - "deploy"
  evidence:
    provenance_digest: "sha256:..."
    sbom_digest: "sha256:..."
    scan_report_digest: "sha256:..."
  policy:
    id: "production-release"
    version: "8"
  decision:
    approver: "authorized-principal"
    authority: "production-release-approval"
    result: "approved"
  validity:
    not_before: "2026-12-14T10:00:00Z"
    expires_at: "2026-12-14T12:00:00Z"
    nonce: "unique-request-id"
  payload_digest: "sha256:..."
~~~

### Exception/Waiver Record

~~~yaml
exception:
  id: "EXC-0001"
  control_id: "required-vulnerability-threshold"
  finding_id: "FIND-0001"
  subject:
    artifact_digest: "sha256:..."
  scope:
    service: "service-a"
    environment: "production"
    actions:
      - "release"
  risk:
    owner: "authorized-risk-owner"
    rationale: "Documented temporary residual risk"
    compensating_controls:
      - "restricted-rollout"
      - "enhanced-runtime-monitoring"
  validity:
    not_before: "2026-12-14T10:00:00Z"
    expires_at: "2026-12-15T10:00:00Z"
  state:
    status: "active"
    revoked_at: null
    revocation_reason: null
  evidence_refs:
    - "risk-review"
    - "scan-report"
~~~

These are illustrative schemas. Organizations must define canonicalization, signatures, authoritative stores, revocation APIs, schema validation, and policy enforcement. Never store secret values or credentials in records.

## 20. Checklist for Verifying Expiry and Invalidation

- [ ] Approvals and exceptions carry ID, owner, scope, action, and policy version.
- [ ] `notBefore`/`expiresAt` use UTC with explicit validity boundaries.
- [ ] Trusted time is used instead of untrusted runner clocks.
- [ ] Expiry is checked at publish/promote/sign/deploy execution time.
- [ ] Revocations are checked immediately before side effects.
- [ ] Approval payloads bind source, workflow, artifact, config, plan, and target per action.
- [ ] Artifacts are identified by digest, never solely by tag/version.
- [ ] Evidence references exact subjects and remains within freshness windows.
- [ ] Material input changes trigger invalidation or review per policy.
- [ ] Metadata-only exceptions are schema-defined.
- [ ] Approver/risk owner authority remains valid at execution time.
- [ ] Policy compatibility and revoked versions follow explicit rules.
- [ ] Retries/resumes re-check expiry, revocations, subjects, and scopes.
- [ ] Caches enforce TTLs and bounded revocation freshness.
- [ ] Outages never turn `UNKNOWN` into `VALID`.
- [ ] Mid-rollout revocations halt subsequent waves and handle credentials.
- [ ] Audits store reason codes, digests, time sources, actors, and execution IDs.
- [ ] Renewals create fresh records rather than altering history or silently extending.
- [ ] Boundary times, clock skew, mutations, replays, stale evidence, and revocations are tested.

Verifying that expired exceptions and input changes invalidate approvals guarantees security decisions remain bound to the exact content and exact moment. Approvals/waivers need explicit validity windows, subjects, scopes, policies, and owners; validators must inspect expiry, revocations, authority, evidence freshness, and digests right before privileged actions. Whenever material inputs change, prior records must be invalidated and review workflows rerun. Whenever status cannot be verified, pipelines hold or reject actions per policy. This approach prevents stale approvals from being reused across different artifacts, configurations, permissions, or environments while leaving an audit trail explaining why every action was allowed or blocked.

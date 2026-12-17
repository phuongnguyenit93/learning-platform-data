# Binding Approvals to the Exact Package, Configuration, and Change Scope

Privileged deployments can alter production state, data, access permissions, network policies, or infrastructure resources. Therefore, an approval should not merely confirm in general terms that "this release is permitted to deploy." Approvers need to know precisely **which package**, **which configuration**, **which changes**, **on which environments and resources**, and within **what validity window** are being approved.

An approval has value only when bound to an immutable subject and a defined execution scope. The subject typically comprises the artifact/package digest, deployment configuration revision or digest, manifests/charts, source revision, and required evidence. The change scope covers environment, cluster/account, namespace, resources, actions, change diff, migrations, network/IAM effects, and permitted execution window. If any component changes after approval, the prior decision no longer proves that the new change was reviewed.

Three roles must be separated: candidate creator, approver, and execution service. The approver confirms the change payload; the policy engine verifies the approval matches the exact subject, exact scope, and remains valid; the deployment service obtains short-lived credentials to execute the exact approved payload. Never allow a workflow to modify artifacts or manifests after approval and reuse the previously approved state.

This lesson guides binding approvals to packages, configurations, and change scopes in CI/CD pipelines. Topics include artifact identity, configuration identity, change diffs, approval payloads, approver authorization, separation of duties, expiration/revocation, just-in-time privilege, multi-artifact controls, auditing, and testing against out-of-context approval reuse.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why approvals must be bound to specific content and scope.
- Identify package identity via digests and associated manifests.
- Identify configuration identity via revisions/digests and handle secret references properly.
- Construct a change scope covering environment, resource, action, diff, and validity window.
- Create an approval payload that can be canonicalized, signed, or stored as immutable evidence.
- Verify approver identity, approval authority, and separation of duties.
- Invalidate approvals when artifacts, configs, scopes, or policies change.
- Grant privileged deployment access using just-in-time and least privilege mechanisms.
- Control approvals for deployments involving multiple packages or multiple resource types.
- Record audit entries and test valid approvals, mismatched subjects, expirations, and replay attempts.

## 1. Why Approvals Must Be Bound to the Exact Subject

### Generic Approvals Fail to Specify What Was Approved

A request like "approve release 4.2" may be insufficiently clear. Tag 4.2 could point to a different digest; a deployment manifest could alter image, replica count, service account, or network policy; a Helm chart could render different resources when values change. If an approval stores only a release name or change ticket number, the system cannot prove the reviewer inspected the actual content being executed.

Error-prone scenarios:

- An artifact is scanned and approved, then a package with the same version is overwritten.
- An image tag is moved to a new digest.
- A deployment manifest changes its image or command after approval.
- Helm values or Kustomize overlays change after the reviewer inspected the diff.
- A secret reference switches to a different secret version.
- The initial scope covered one namespace, but the execution job adds another namespace.
- The approval window expires, yet the pipeline reuses the old state.
- A staging approval is reused for production.
- An approval from one change request is copied to another run or repository.

Approvals must specify content and scope in sufficient detail to prevent these scenarios.

### Approval Is a Conditional Decision

Approval is neither permanent access nor does it issue credentials on its own. It is evidence that an authorized principal accepted a specific payload within a defined scope, under a specific policy version, at a specific time.

Components to distinguish:

- **Review:** a qualified person examines diffs, risks, and evidence.
- **Approval:** a decision accepting a specific subject/scope.
- **Authorization:** policy determines whether a principal is allowed to perform the action.
- **Execution:** the deployment service applies the change using an appropriately scoped identity.
- **Audit:** records the content, decision, and actions that occurred.

A person may review without holding production approval authority. Nor does a valid approval replace authorization checks enforced by the deployment service.

### Multi-Dimensional Binding

An approval should bind at minimum to:

1. Artifact/package digest.
2. Deployment configuration revision/digest.
3. Change diff or change-set identity.
4. Environment and target resource scope.
5. Permitted actions.
6. Policy version and required evidence.
7. Approver identity and timestamp.
8. Expiry/validity window and nonce or request ID.

For complex changes, add migrations, dependencies, rollout strategy, rollback plan, and maintenance window.

## 2. Identifying Package Identity

### Use Digests Instead of Mutable Tags

Package names and versions help locate artifacts, but they do not always lock content. For container images, deployments should reference the manifest or image index digest. For packages/archives, use the checksum/digest of the final file along with registry coordinates.

Example:

```yaml
image: registry.example/release/service-a@sha256:<APPROVED_DIGEST>
```

Tags such as `v4.2.0`, `stable`, or `production` can be stored for lookup, but approvals must reference the immutable digest. If the tag moves after approval, the deployment service must still use the approved digest or reject.

### Identifying the Right Digest Type

For OCI images, understand the differences between:

- Image index digest: identifies a multi-platform manifest list.
- Platform manifest digest: identifies an image for a specific OS/architecture.
- Config digest: identifies image configuration.
- Layer digest: identifies each layer.

Approvals can reference the image index, platform manifest, or both depending on how the runtime pulls images. If production runs multiple architectures, the record must hold enough information to identify the actual manifests deployed.

For package managers, record ecosystem, registry, namespace, package name, version, and checksum. Never accept a package solely because name/version match if the checksum differs.

### Binding Supply Chain Evidence to the Same Digest

Provenance, signatures, SBOMs, vulnerability scans, and test reports must reference the exact subject digest. The approval payload may include references or digests of this evidence.

- Provenance confirms source, builder, and materials.
- Signature confirms the signer under trust policy.
- SBOM describes the artifact's components.
- Scan report describes the artifact evaluation results.
- Test attestation links test results to the candidate.

If any evidence references a different digest, the approval must not apply to the artifact being deployed.

## 3. Identifying Configuration Identity

### Deployment Configuration Is Part of the Subject

The same image can exhibit different behavior when manifests, chart values, environment variables, IAM bindings, or network policies change. Therefore, approvals must lock the configuration the deployment service will apply.

Options include:

- Git commit of the deployment configuration repository.
- Digest of a canonicalized manifest bundle.
- Chart package/version and digest.
- Kustomize base/overlay revision.
- Terraform plan or plan artifact digest.
- Rendered manifest digest after applying exact values.
- Policy/config revision of the admission controller or deployment platform.

Recording only a filename or branch is insufficient because the file can change after review.

### Render Before Requesting Approval

With Helm, Kustomize, or template engines, the deployed content is the rendered output. Reviews should display:

- Template/chart version and digest.
- Values/overlay revision.
- Rendered manifests or plan.
- Resources created, modified, or deleted.
- Image digests and associated commands/entrypoints.
- Service account, role binding, and permission changes.
- Network policies, ingress/egress, and exposure.
- Persistent volumes, storage classes, and data migrations.
- Hooks or lifecycle actions.

Approvals must bind to the rendered output or plan digest, not merely the input templates. If renderer versions or environment variables affect output, record them in the build/deployment record.

### Secrets Must Not Enter Approval Payloads

Never place secret values, private keys, passwords, or tokens in diffs, approval records, or audit logs. Instead, bind to:

- Secret manager path/reference.
- Secret version ID if supported by the platform.
- Workload identity or secret binding.
- Policy permitting that secret class in the environment.
- Rotation/expiry rules if the secret might change during deployment.

If a secret is dynamically resolved without a fixed version, record the reference along with policy/rotation context; the deployment record captures the actual version used if provided by the platform, without logging values. If a secret version change alters workload risk or permissions, require a new approval per policy.

### Out-of-Manifest Configuration

Some parameters live in control planes, feature flag services, service meshes, or cloud consoles. If they affect the deployment, include their revision or snapshot identity in the change scope. Do not assume manifest approval covers all out-of-Git configurations.

## 4. Defining the Change Scope

### Scope Must Specify Target and Action

A minimal change scope must define:

- Environment: staging, pre-production, or production.
- Cloud account/subscription/project.
- Cluster or region.
- Namespace or resource group.
- Service/application.
- Resource types and resource names.
- Actions: create, update, delete, scale, migrate, expose, grant permission.
- Start and end times.
- Rollout strategy and blast radius limits.

Avoid broad scopes like `production`, `all clusters`, or wildcard resources when the change only needs one service/namespace. If multiple targets are genuinely required, list each target explicitly or use a digested inventory snapshot.

### Change Diffs Need Semantic Context

Textual diffs do not always reveal real impact. For instance, changing a label may carry no risk; changing `serviceAccountName`, IAM roles, network ingress, or persistent volumes can open privileges or heavily affect data.

Classify change diffs by:

- Artifact identity: image/package digest changes.
- Runtime behavior: command, args, env, port, probes.
- Privilege: service account, roles, capabilities, security context.
- Network: ingress, egress, load balancer, public exposure.
- Data: schema migration, storage, backup, retention.
- Availability: replicas, autoscaling, rollout strategy.
- Configuration: feature flags, endpoints, resource limits.
- Platform: cluster, region, account, or namespace.

Policy can require specialized approvers for high-risk change categories.

### Identifying Dependencies and Execution Order

A deployment can impact multiple dependent services or resources. Change scope should record:

- Components being updated.
- Pre/post migrations or hooks.
- Resources created, modified, or deleted.
- Impact on consumers and dependencies.
- Rollout sequence and stop conditions.
- Rollback compatibility.

If a job discovers additional out-of-scope resources during execution, halt and require a new approval. Never automatically expand scope simply because a plan/render tool detected extra changes.

## 5. Creating an Immutable Approval Payload

### The Payload Is What Approvers Accept

Before requesting approval, construct a canonical payload containing subject, scope, and evidence. The payload can be represented as JSON or a schema-versioned data structure. Fields must be deterministic so hashes/signatures do not change due to key ordering, whitespace, or serialization differences.

Logical structure example:

```json
{
  "schemaVersion": "1",
  "changeId": "CHG-2026-00421",
  "environment": "production",
  "subject": {
    "artifact": {
      "repository": "release/service-a",
      "digest": "sha256:..."
    },
    "deploymentConfig": {
      "revision": "git:...",
      "renderedDigest": "sha256:..."
    }
  },
  "scope": {
    "cluster": "prod-cluster-a",
    "namespace": "service-a",
    "resources": ["deployment/service-a"],
    "actions": ["update"]
  },
  "evidence": {
    "provenanceDigest": "sha256:...",
    "sbomDigest": "sha256:...",
    "scanReportDigest": "sha256:..."
  },
  "policy": {
    "id": "production-deploy",
    "version": "7"
  },
  "validity": {
    "notBefore": "...",
    "expiresAt": "...",
    "nonce": "..."
  }
}
```

This is an illustrative schema example, not a vendor standard format. The organization must define schema, canonicalization, versioning, and verifiers. Never place secret values inside the payload.

### Hashing or Signing the Payload

Compute a digest over the canonicalized payload. The approval record references the payload digest and stores principal/decision. If the system supports digital signatures or signed attestations, sign the decision with the identity of the approver or approval service.

The objective is to ensure that after approval, nobody can silently alter:

- Artifact digest.
- Config revision/rendered digest.
- Change diff.
- Environment/resource scope.
- Action.
- Policy version.
- Expiry or approver context.

If even a single security-relevant field changes in the payload, the digest changes and the old approval no longer matches.

### Presenting Human-Readable Content to Approvers

Do not expect approvers to inspect raw hash strings. The UI or approval request should display:

- Service and environment.
- Package/version/shortened digest expandable to full details.
- Config revision and rendered diff.
- Affected resources/actions.
- IAM/network/data permission changes.
- Scan/provenance summary and exceptions.
- Change ticket, rollout window, and rollback plan.
- Approval validity window.

The UI may display a summary, while the machine-readable record must retain the full payload and digest for verifier checks.

## 6. Approver Authentication and Authority

### Identity Must Be Verified

Approvals must be tied to authenticated principals:

- User or group identity from an identity provider.
- MFA or authentication assurance per policy.
- Role authorized to approve that change type.
- Environment and project scope managed by the principal.
- Authentication timestamp and session context.
- Delegation/acting-on-behalf-of if applicable.

Never accept usernames or display names passed directly by a workflow without verifying against the identity provider.

### Separation of Duties

For production or high-privilege changes:

- The change author does not self-approve when policy requires independence.
- Individuals with permission to edit artifacts/configs cannot grant approval for their own changes.
- Approvers should not share credentials with the deployment service.
- Policy administrators cannot self-approve policy downgrades.
- Two approvers may be required for IAM changes, public exposure, or major data migrations.

Separating roles reduces the chance a single principal both alters a payload and authorizes that payload.

### Authorized Approvers by Change Type

Not every approver can approve every change. Example:

| Change category | Appropriate approver |
|---|---|
| Standard application release | Service owner/release approver |
| IAM role or service account privilege | Security/IAM owner |
| Network exposure or public ingress | Network/security owner |
| Database/schema migration | Data owner/DBA |
| Production infrastructure | Platform/infrastructure owner |
| Security policy exception | Risk owner/security approver |
| Break-glass | Incident commander and independent approver per policy |

An approval from an unauthorized role must not be accepted merely because the workflow received an `approved` status.

## 7. Approval States and Lifecycle

### Explicit States

| State | Meaning | Behavior |
|---|---|---|
| DRAFT | Payload is being prepared | Cannot execute |
| PENDING | Approval request submitted | Waiting for authorized principal |
| APPROVED | Specific payload accepted | Can proceed to preflight, does not grant credentials by itself |
| REJECTED | Approver denied | Do not execute |
| EXPIRED | Validity window elapsed | New request required |
| REVOKED | Approval withdrawn | Do not execute |
| INVALIDATED | Subject/scope/policy changed | Create new payload and approval |
| EXECUTED | Action matching exact payload completed | Store deployment record |

`APPROVED` is not permanent. The deployment service must re-verify the approval right before execution, including expiry, revocation, subject digest, and scope.

### Expiration and Deployment Windows

Approvals should include `notBefore` and `expiresAt`, or an explicit change window. If deployment does not start within the window, require re-approval. If deployment starts inside the window but exceeds the limit, policy must define whether it may finish or must halt safely.

Never rely on runner-supplied timestamps if untrusted. Use control plane clocks and record timestamps in UTC.

### One Approval Applies Only to the Exact Request

Use a unique request ID or nonce to prevent replay. An approval may permit idempotent retries of the same deployment request if payload and operation ID remain unchanged; it must not be reused for another release or scope.

If deploying across multiple clusters, either construct one approval payload explicitly listing all clusters/resources or issue separate approvals per wave. Never allow a nonce/approval to expand arbitrarily to new targets.

### Revoking Approvals

Approvals may be revoked when:

- The artifact is found compromised or quarantined.
- A new vulnerability exceeds thresholds.
- The change window is canceled.
- Configuration or scope changes.
- An approver loses their role or their session is suspect.
- The policy version is revoked.
- The incident commander orders a halt.
- The target environment is no longer safe.

The deployment service must check revocation status close to execution time, not only when the request was created.

## 8. Invalidating Approvals When Subject or Scope Changes

### Which Changes Force Re-Approval

Prior approvals must be invalidated when a component affecting content or scope changes:

- Artifact digest or platform manifest.
- Package version/repository.
- Deployment config revision or rendered digest.
- Helm values, Kustomize overlays, or Terraform plans.
- Resource list, namespace, cluster, region, or account.
- Action being performed.
- IAM/network/data permissions.
- Migration or rollout strategy.
- Change window or expiry.
- Policy version if policy mandates re-approval.
- Secret reference/version when changes increase privileges or alter risk.

A comment or metadata tweak that does not affect execution may skip re-approval only if canonicalization and policy explicitly exclude that field. Never strip fields from the payload merely to preserve an approval.

### Recompute Before Deploying

Immediately before granting privileged access:

1. Fetch the artifact by approved digest.
2. Fetch the approved deployment config revision.
3. Re-render manifests/plans using pinned toolchains and inputs.
4. Compute rendered digest and change-set digest.
5. Compare against the approval payload.
6. Verify the approval remains valid and unrevoked.
7. Verify environment/resource/action still match.
8. Check evidence and policy version.
9. Execute only if all bindings match.

If any binding differs, transition to `INVALIDATED` and require a new approval.

### Preventing TOCTOU Between Approval and Execution

A common flaw is reviewing a plan, after which the deployment job re-runs the plan from changed state or config. To prevent this:

- Store immutable plan artifacts or canonical rendered manifests.
- Bind approval to the plan/render output digest.
- Have the deployment service apply the exact approved plan.
- If plan regeneration is necessary, compare digests and re-approve when different.
- Pin provider/plugin versions and appropriate state snapshots.
- Revalidate resource inventory and target identity right before execution.

Never grant an approval for general intent and let the deployment engine compute a different change.

## 9. Binding Approvals to Change Diffs and Risk

### Diffs Must Be Analyzed by Impact

A diff can alter more than file text. Gates must analyze resource-level diffs and effects:

- Resources created, updated, or deleted.
- Image digests, commands, entrypoints, and environments.
- Service accounts, IAM roles, policy attachments.
- Network routes, firewalls, security groups, ingress/egress.
- Storage, volumes, retention, and backups.
- Database schemas, migrations, and data transformations.
- Public endpoints, DNS, and certificates.
- Autoscaling, availability zones, and rollout settings.

If the diff introduces new privileges or broader exposure, require an approver with corresponding authority.

### Scope Must Not Expand During Execution

The deployment service may operate only on resources inside scope. If an API or controller discovers additional dependent resources, policy must verify whether those are pre-described side effects or new changes.

- Side effects defined in the plan can be included in the payload.
- Unexpected generated resources must pause/block.
- Never auto-add wildcards to make deployment succeed.
- Never ignore resource deletions or permission changes because they appear in secondary outputs.

### Change Tickets Must Link to Payloads

Change tickets aid process management but do not replace payload binding. Tickets should reference:

- Approval request ID.
- Artifact digest.
- Config/plan digest.
- Environment and resource scope.
- Approver identity.
- Policy version.
- Execution/deployment ID.

If a ticket is updated after approval, the system must determine whether that change affects subject/scope. Ticket status `approved` alone is insufficient to permit deployment.

## 10. Granting Privileged Deployment Access After Approval

### Approval Does Not Grant Long-Lived Access

Once the policy engine verifies approval, the system can issue short-lived workload identities or credentials to the deployment service. Permissions should be scoped by:

- Environment/account/cluster.
- Namespace/resource group.
- Approved resources/actions.
- Expiration and audience.
- Deployment run/request ID.
- Artifact/config payload digest.

Never grant cluster-wide admin privileges when the change only updates one deployment in one namespace.

### Just-in-Time Privilege

A typical JIT flow:

1. Pipeline constructs the approval payload.
2. Approver confirms the payload via an authenticated identity.
3. Policy engine verifies identity, role, scope, expiry, and evidence.
4. Credential broker issues a short-lived token to the deployment service.
5. Deployment service sends payload digest and request ID during execution.
6. API gateway/admission layer validates token and scope.
7. Upon completion or expiration, the token is revoked/invalidated.
8. Audit logs link approval, token grant, and resource changes.

Credentials must not appear in build jobs or pull requests. Approvals must never turn into reusable tokens for unrelated operations.

### Separating Approver Identity from Executor Identity

The approver proves the decision; the executor proves the identity of the workload performing execution. Both must be recorded separately. Never share an approver's user token with runners. The deployment service receives only credentials issued by the broker after approval checks.

## 11. Approvals for Multi-Artifact and Multi-Service Deployments

### All Subjects Must Be Enumerated

A release may include:

- Multiple container images.
- Helm charts and values.
- Operators/controllers.
- Migration jobs.
- Sidecars or init containers.
- Infrastructure modules/plans.
- Policy bundles or configuration packages.

Approval must bind to a composite manifest (release bundle) listing the digest of every component. Each component needs separate evidence or a composite attestation clearly linked to each subject.

If one image changes, the bundle approval must be invalidated or recomputed per policy. Never retain an old release bundle approval when a new component is substituted.

### Sequence and Dependencies

Specify deployment order and dependencies:

- Whether database migrations run before or after application rollout.
- Which CRDs/operators must be installed before which workloads.
- At which stage network/IAM policies change.
- Which components can roll back independently.
- Which components cannot roll back after data changes.

Approvers need visibility into cross-component impact and blast radius, not just a package list.

### Approvals Across Rollout Waves

Production rollouts can be split by region/canary/wave. Each wave requires specific scope and conditions. One approval can cover multiple waves if the payload enumerates all targets, rollout percentage limits, and validity window; if targets or strategy change outside the payload, require re-approval.

## 12. Controlling Policy and Approval Workflows

### Enforcement Must Be Independent of Untrusted Workflows

Never rely on a workflow condition as the sole protection layer. Anyone able to modify the workflow or runner environment can bypass that condition.

Enforcement should reside at:

- Approval service with dedicated identity and auditing.
- Policy engine verifying payload digests.
- Credential broker issuing JIT privileges.
- Deployment API validating approval tokens/scopes.
- Admission controller verifying artifact and deployment policies.
- Cloud IAM conditions or role session policies restricting resources/actions.
- GitOps controller applying only approved revisions.

Every deployment path—including CLI, manual dispatch, scheduled jobs, GitOps, and break-glass—must pass through equivalent enforcement boundaries.

### Protecting Policy Changes

Policies define who can approve and what requires approval. Policy changes can nullify separation of duties or broaden scopes.

- Policies have versions and owners.
- Policy changes require independent review.
- Policy bundles are signed or stored immutably.
- Approval payloads record policy version.
- Policy changes apply to pending approvals under explicit rules.
- Never allow deployment workflows to modify policy to bypass gates.

If a policy version is revoked, approvals based on that version may need to be invalidated.

### Do Not Accept Approvals Outside Recognized Channels

A message in chat, email, or comment is not automatically an approval if the system does not verify identity, payload, and timestamp. If an organization supports secondary approval channels, they must provide equivalent authentication, payload digest binding, and auditing.

## 13. Example: Production Approval Bound to Image, Manifest, and Scope

Suppose service A needs an image update and increased replicas in the production namespace. The pipeline creates a change-set containing image digest, deployment manifest, and resource scope.

Process:

1. Build job builds image and records digest.
2. Scanner, provenance verifier, and SBOM service produce evidence referencing the digest.
3. Deployment pipeline renders manifests using pinned chart/values.
4. Diff confirms only `deployment/service-a` and replicas in the designated namespace are updated.
5. Policy engine classifies changes and checks IAM/network/data side effects.
6. Approval payload records image digest, chart digest, rendered manifest digest, cluster, namespace, resource, action, change ticket, policy version, and expiry.
7. Approver authenticates with MFA and inspects summary/diff and evidence.
8. Approval service records the decision bound to payload digest and nonce.
9. Right before deploy, the service re-renders/verifies manifests, validates image/config/scope, and checks approval status.
10. Credential broker issues a short-lived token scoped only to updating the approved resource.
11. Deployment service applies the exact manifest/plan.
12. Admission layer validates image digest and policy.
13. Deployment record captures approver, executor, token grant, digest, config revision, and resource changes.
14. If manifest, digest, or target changes after step 7, the approval is invalidated and re-approval is required.

Flow model:

```mermaid
flowchart TD
    A["Build artifact + digest"] --> B["Create provenance, SBOM and scan evidence"]
    B --> C["Render deployment config and change diff"]
    C --> D["Create canonical approval payload"]
    D --> E["Verify approver identity and authority"]
    E --> F{"Approve exact payload?"}
    F -->|No| R["Reject / revise change"]
    F -->|Yes| G["Store approval bound to payload digest"]
    G --> H["Recompute artifact, config and scope"]
    H --> I{"All bindings still match?"}
    I -->|No| X["Invalidate approval; request new review"]
    I -->|Yes| J["Issue scoped JIT credential"]
    J --> K["Execute exact approved plan"]
    K --> L["Admission check and deployment audit"]
```

## 14. Auditing and Approval Evidence

### Approval Records to Retain

An approval record should contain:

- Approval request ID and payload digest.
- Schema version and canonicalization method.
- Artifact/package coordinates and digest.
- Configuration revision/rendered digest.
- Change diff/plan digest.
- Environment, target resources, and actions.
- Change ticket/incident reference.
- Evidence references and digests.
- Policy ID/version.
- Approver principal, role, authentication context, and decision.
- Creation, approval, expiration, or revocation timestamps.
- Nonce/request ID and execution ID.
- Rejection/waiver reason if any.

Never store secret values, tokens, or private keys. Records must be protected against modification/deletion by pipeline executors.

### Deployment Records Linking Approval to Reality

After execution, record:

- Approval request ID and payload digest used.
- Executor identity and credential grant ID.
- Actual artifact digest received by runtime.
- Actual configuration/plan digest applied.
- Actual resource changes.
- Environment, cluster, namespace, and rollout wave.
- Health check results and admission decisions.
- Start/end timestamps.
- Rollback event if any.

Compare intended changes against actual changes. If actual changes exceed scope, create an incident and halt subsequent steps.

### Audits Must Be Tamper-Resistant

Store records in systems with retention policies and segregated write/delete permissions. Use append-only logs, signed events, or tamper-evident storage where appropriate. The approval service, credential broker, and deployment controller should share correlation IDs to link events.

## 15. Handling Mismatched, Expired, or Replayed Approvals

### Approval Does Not Match Subject

If artifact digest or config digest differs from the payload:

- Deny execution.
- Mark the approval `INVALIDATED`.
- Record old and new digests.
- Create a new payload and require re-review.

Never update the digest inside an old approval record to match a new artifact.

### Expired or Revoked Approvals

Check expiry and revocation right before issuing credentials and at enforcement points where possible. If an approval is revoked mid-rollout, halt subsequent waves and evaluate already modified resource states.

### Replays and Duplicate Requests

Use unique nonces/request IDs and bind approval to a single execution intent. For retries due to network timeouts, idempotency keys permit querying status or resuming the exact same operation without creating new side effects.

An approval must never be reused for:

- A different release.
- A different digest.
- A different config revision.
- A different environment.
- Out-of-scope resources.
- Different actions.
- A different change window.

If the exact same content must be redeployed after a previous failure, policy must determine whether it counts as a retry of the same execution or a new request requiring a new approval.

## 16. Incident Response and Break-Glass

### When Approval Abuse Is Detected

1. Halt further promotions/deployments.
2. Revoke active JIT credentials.
3. Identify payload digest, approver, executor, and resource changes.
4. Inspect approval records, authentication context, and audit events.
5. Determine whether artifact/config/scope changed after approval.
6. Isolate runners or services showing signs of compromise.
7. Inspect actual deployment and decide on rollback/containment.
8. Revoke affected approvals and policy exceptions.
9. Rotate credentials if identities were exposed.
10. Preserve evidence and update regression tests.

### Break-Glass Must Have a Scoped Payload

During incidents, emergency actions may be needed. Break-glass still requires:

- Incident ID and justification.
- Verified principal.
- Specific resources/actions.
- Artifact digest and config identity if possible.
- Short credential lifetime.
- Independent approver or incident commander.
- Dedicated auditing and post-incident review.

Never use break-glass to skip identifying targets or grant indefinite admin privileges. If exact subject/scope binding is impossible, document the risk explicitly and use an elevated incident procedure.

### Post-Emergency Deployment Review

After recovery:

- Revoke temporary permissions.
- Reconcile approved payload against actual resource changes.
- Verify runtime artifact digest.
- Complete missing approval/change records per post-incident procedure.
- Assess impact and determine whether rollback is required.
- Add controls to prevent recurrence.

## 17. Testing Approval Binding

Test in staging or a sandbox with test artifacts and resources. Each test must verify both the approval service's decision and the actual deployment API's behavior.

| Test scenario | Expected result |
|---|---|
| Artifact digest matches payload and evidence | Can approve |
| Artifact tag unchanged but digest changed | Approval is invalidated |
| Deployment config revision changes after approval | Execution denied |
| Rendered manifest differs from approved digest | New approval required |
| Resource/namespace outside scope | Deployment API denies |
| New action added after approval | Execution denied |
| Different target cluster/account | Execution denied |
| Secret value placed in payload/logs | Security test fails; data not stored |
| Secret reference/version changed per binding policy | Approval invalidated |
| Approver lacks appropriate role | Approval rejected |
| Change author self-approves violating separation policy | Rejected |
| Approval expired | Credential issuance denied |
| Approval revoked after acceptance | Execution denied |
| Nonce/request ID already used for another change | Replay rejected |
| Retry with same operation ID after timeout | No duplicate side effects created |
| Policy version changed requiring re-approval | Old approval invalidated |
| Actual plan produces out-of-scope resources | Pause/block and record audit |
| JIT credential attempts different action | Authorization denies |
| Deployment uses digest different from runtime record | Admission/audit detects |
| Break-glass expires | Credential no longer usable |

### Acceptance Criteria

- Approval payloads have defined schema versions and canonicalization.
- Payloads bind artifact digest, config/plan digest, and change scope.
- Secret values do not appear in approval payloads or logs.
- Approver identity and authority are verified.
- Separation of duties is enforced.
- Approvals have expiry, revocation, and replay protection.
- Any material subject/scope change invalidates the approval.
- Deployment service revalidates right before execution.
- JIT credentials hold only approved scope/action/duration.
- Admission/control planes enforce the same subject and scope.
- Actual changes are compared against the approved change-set.
- Audit records link approval, executor, credential grant, and runtime state.
- Tests for mismatched digest, mismatched config, mismatched scope, expiry, replay, and bypass all pass.

## 18. Checklist for Reviewing Privileged Deployment Approvals

- [ ] Artifacts are identified by digest, not just tag/version.
- [ ] Package provenance, signatures, SBOMs, and scan evidence reference the exact digest.
- [ ] Deployment configuration has an immutable revision/digest.
- [ ] Rendered manifests or infrastructure plans are generated before approval.
- [ ] Change diffs describe resources, actions, and IAM/network/data impact.
- [ ] Scope explicitly states environment, account/cluster, namespace, resources, and validity window.
- [ ] Secrets are referenced only by path/version/identity binding; no secret values recorded.
- [ ] Approval payloads have schema versioning, canonicalization, and digests.
- [ ] Approver identity, role, MFA, and separation of duties are verified.
- [ ] Approvals have expiry, revocation, and replay-resistant nonces/request IDs.
- [ ] Changes to artifact/config/scope/policy force re-approval per policy.
- [ ] Deployment service re-renders/revalidates the exact payload before execution.
- [ ] Credentials are issued JIT, short-lived, and scoped by resource/action.
- [ ] All deployment paths and admission layers enforce approval binding.
- [ ] Multi-artifact releases enumerate all digests and dependencies.
- [ ] Actual changes are compared against the approved change-set.
- [ ] Audits store approver, executor, payload digest, credential grant, and runtime digest.
- [ ] Break-glass includes incident ID, scope, expiry, approver, and post-incident review.
- [ ] Mismatch, replay, expiry, revocation, scope expansion, and TOCTOU have been tested.

Binding approvals to the exact package, configuration, and change scope ensures human decisions are executed accurately. Artifact digests identify what is released; configuration/plan digests specify how it is deployed; change scopes define where and which actions are permitted; approval payloads bind these elements to approvers, policies, and timeframes. When the deployment service re-verifies all bindings, obtains JIT credentials, and compares actual changes against the approved change-set, pipelines prevent package swaps, privilege expansion, or switching to different targets after approval without a new review.

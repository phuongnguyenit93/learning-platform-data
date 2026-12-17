# Revalidating When Input Sources Change After Approval

In the **DEVSECOPS_PIPELINE_SECURITY** module, a deployment approval decision is valid only for the specific set of inputs, artifacts, configurations, identities, and environments evaluated at the time of approval. If any of those factors change before or during deployment, the actual content may differ from what the reviewer inspected. This risk is especially critical for privileged deployments, because deploy jobs often hold permissions to alter workloads, infrastructure, secret references, network policies, or production resources.

For example, a reviewer approves image digest A and an inspected infrastructure plan. Afterward, the image tag is moved to digest B, a Terraform module is updated, a policy bundle changes, or the deployment identity's permissions are expanded. If the job still uses the old approval, the system could deploy an unreviewed change. A secure approval must therefore be bound to an identifiable input snapshot; when the snapshot changes, the pipeline must determine which parts need re-verification and when a new approval is required.

This lesson focuses on detecting post-approval changes, computing input fingerprints, distinguishing non-material changes from material changes, re-verifying evidence, and controlling when privileged permissions are issued. The goal is to ensure what gets deployed still matches the approved content and scope.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why approvals must be bound to a specific input snapshot.
- Enumerate sources that can change between approval and deployment.
- Generate input fingerprints from artifacts, sources, manifests, plans, policies, identities, and environments.
- Classify changes as non-impacting, requiring revalidation, or invalidating approval.
- Design revalidation and re-approval workflows proportional to impact.
- Prevent TOCTOU when tags, dependencies, IaC plans, permissions, or secret references change.
- Constrain the duration and scope of deployment approvals and privileged credentials.
- Record evidence, maintain audits, and respond when input changes are detected.

## 1. Why Can an Approval Become Invalid?

An approval is a decision based on information available at a point in time. Reviewers may have examined the source commit, artifact digest, rendered manifest, IaC plan, policy version, environment, and execution identity. If this data changes after the reviewer approves, the prior decision does not automatically cover the new content.

Common scenarios:

- An image tag or package version points to a different digest after scanning.
- An artifact is rebuilt or repackaged after approval.
- Dependencies, base images, actions, or build tools are updated.
- Helm values, Kustomize overlays, manifests, or deployment templates change.
- A Terraform/Pulumi plan is regenerated after state or modules change.
- Policy bundles, admission rules, or security thresholds are updated.
- A secret reference points to a new version or credential scope changes.
- A deployment role is granted additional permissions or trust policies are relaxed.
- Target environment, cluster, account, namespace, or region changes.
- The approval has expired or the release was revoked/quarantined after acceptance.
- An automated step injects sidecars, swaps images, or modifies manifests after review.

If a pipeline only stores a boolean `"approved=true"` without recording the approved object, it cannot prove the current deployment still falls within the original decision's scope. Approvals must bind to comparable data and automatically invalidate when critical components change.

## 2. Distinguishing Approval from Pipeline State

The following states are not synonymous:

| State | Meaning | Question to answer |
|---|---|---|
| Checks passed | Checks ran and met policy on a set of inputs | Which commit, artifact digest, and policy version were checked? |
| Approved | An authorized person/workload accepted a specific change | Which digest, plan, target, and timeframe does the approval cover? |
| Ready to deploy | Deployment conditions at the current moment remain valid | Does the current input fingerprint still match the approval? |
| Deploy authorized | A privileged identity is allowed to perform the defined action | Do the token/role have appropriate scope and TTL? |
| Deployed | The action was executed on the target | Does actual runtime/infra state match the approved intent? |

A job can have passing tests while not yet approved. A release can be approved yet no longer ready because inputs changed afterward. A deployment identity can be issued a token yet deployment must still be blocked if the digest or plan no longer matches the approval. Separating these states prevents the pipeline from assuming an old PASS grants an indefinite deployment license.

## 3. Binding Approval to an Input Snapshot

Before requesting approval, the pipeline should construct a snapshot describing precisely what will be deployed. A snapshot does not have to be a single file; it can be a collection of immutable manifests and references linked by a composite fingerprint.

A snapshot should contain these categories of information:

- Source repository, commit SHA, release ref, and workflow revision.
- Artifact name, version, registry, and digest.
- Provenance, signer identity, SBOM, and security scan results.
- Rendered deployment manifests and configuration digest.
- Generated IaC plan or deployment plan, along with plan hash.
- Module/provider/chart/action and dependency versions/digests.
- Policy bundle version and security gate results.
- Target environment, account, cluster, region, namespace, and service.
- Deployment identity, role, trust policy version, and permission scope.
- Secret/config references and version IDs, without secret values.
- Snapshot creation timestamp, approval expiry, and release/change ID.

The approval record must reference the snapshot ID or fingerprint. At deploy time, the pipeline computes a fingerprint from current inputs and compares it against the approved fingerprint. If any required component cannot be computed or verified, the state must be `unverifiable`; never default to matching.

### Approvals Should Not Bind Only to Release Names

Names like `release-2026.12`, `service-api:3.4.0`, or `production-plan` do not identify immutable content. The same name can be reused, tags can move, and plans can be regenerated. Use digests, commit SHAs, plan hashes, policy versions, and target identities to bind decisions.

## 4. Identifying Input Sources That Can Change

Before designing gates, catalog input sources by change type and impact.

| Category | Examples | Change indicators to track |
|---|---|---|
| Source | Commit, submodule, Git LFS, generated source, release tag | Commit SHA or source archive digest changes. |
| Artifact | OCI image, package, binary, archive | Subject digest, signature, or provenance changes. |
| Dependency | Lockfile, package registry, base image, plugin | Version, source, digest, or resolved graph differs. |
| Deployment config | Manifest, Helm chart/values, Kustomize overlay, startup args | Rendered output or config digest changes. |
| Infrastructure plan | Terraform/Pulumi plan, provider, module, state | Plan hash, resource actions, or state serial differs. |
| Policy | Security policy, admission rule, exception, approval rule | Policy bundle version/digest or decision logic differs. |
| Identity/access | OIDC claims, role, trust policy, permission boundary | Subject, audience, scope, role policy, or session context differs. |
| Secret/config | Secret reference, secret version, config map, certificate | Version ID, rotation state, or binding differs. |
| Environment | Cluster, account, namespace, region, endpoint | Target ID, environment class, or control plane differs. |
| External service | Registry, deployment API, mirror, admission service | Endpoint, signer, certificate, or service version differs. |
| Time/state | Approval expiry, release revocation, state drift, maintenance window | Approval expires or target state changes. |

Not all changes carry the same impact. For example, updating a display label might not change behavior; changing an image digest or IAM role can completely alter deployed content and permissions. Change classification rules are needed to decide between revalidation and re-approval.

## 5. Creating an Input Fingerprint

An input fingerprint is a composite identifier of the components determining deployment content and scope. It can be generated by canonicalizing a manifest and hashing it, or by creating an immutable release snapshot record containing component references/digests.

A useful fingerprint needs to:

- Have an explicit schema and version.
- Include all material inputs, not just the source commit.
- Canonicalize field ordering and data representation before hashing.
- Use an appropriate cryptographic digest.
- Exclude secret values while preserving necessary references/versions.
- Record data sources and collection timestamps.
- Be generated by a trusted system, not solely self-reported by scripts from PR sources.
- Be stored alongside both the approval record and the deployment record.

Snapshot structure example:

    releaseSnapshot:
      schemaVersion: 1
      source:
        repository: org/service-api
        commit: FULL_COMMIT_SHA
      artifact:
        reference: registry.example.internal/team/service-api
        digest: sha256:APPROVED_DIGEST
      deployment:
        renderedManifestDigest: sha256:MANIFEST_DIGEST
        planDigest: sha256:PLAN_DIGEST
        target: production-cluster-a
      policy:
        bundleDigest: sha256:POLICY_DIGEST
      identity:
        deploymentRole: service-api-production-deployer
        trustPolicyVersion: 12
      approval:
        changeId: CHANGE-REFERENCE
        expiresAt: APPROVAL_EXPIRY

This is an illustrative structure. Real systems must use versioned schemas, validate data types, and generate digests from canonical representations. Never write passwords, access tokens, private keys, or secret values into snapshots. Placeholder fields must be replaced with real values obtained from authoritative systems.

### Composite Fingerprints and Component Digests

Retain both individual component digests and the composite fingerprint. When the composite changes, the system can pinpoint which group changed rather than merely reporting a mismatched overall hash. This aids change classification and avoids forcing reviewers to re-inspect everything when only non-material metadata changes.

## 6. Normalizing Data Before Computing Fingerprints

Hashes over unnormalized JSON/YAML can change solely due to key order, whitespace, or serialization formatting. Conversely, over-normalization can erase meaningful differences. Define canonicalization rules for each input type.

Examples:

- JSON: canonical key ordering, encoding, and number/string rules.
- YAML: parse into data structures, check for duplicate keys, then serialize to a canonical schema.
- Kubernetes manifests: normalize resource identity and policy-defined fields; never omit security contexts or images.
- Terraform plans: use the exact plan artifact and hash the file; never reconstruct hashes from partial text output.
- OCI images: use registry digests and distinguish clearly between index and manifest digests.
- Packages: hash raw bytes and preserve package identity/version.
- Policies: pin bundle digests and policy engine versions.

Never strip "unimportant" fields from fingerprints without explicit policy owner definition. Fields excluded from fingerprints must be documented in the schema with justification, so reviewers understand the approval does not cover them.

## 7. Classifying Changes After Approval

A new change does not always require full re-approval. However, the pipeline must prove the change does not affect the approved scope before proceeding.

| Change category | Examples | Action |
|---|---|---|
| No impact on content/privileges | Adding ticket description or display label unused in deployment | May retain approval if policy classifies field as non-material and audit records it. |
| Requires revalidation | New scanner database, valid certificate renewed per procedure, registry mirror metadata updated while digest unchanged | Re-run relevant verifications; approval remains valid only if checks still pass. |
| Invalidates approval | Artifact digest, source commit, manifest, IaC plan, target, policy, or deployment role changes | Halt deployment; create a new snapshot and require a new approval. |
| Unverifiable | Registry fails to return digest, trust service errors, missing audit, or secret version indeterminable | Halt or set state to `unverifiable` per policy; do not assume safe. |

For instance, a vulnerability feed update after approval may introduce a new advisory affecting the same artifact. The artifact digest did not change, yet the risk decision may change; scans and policies must be re-evaluated. If a new policy alters thresholds, determine which policy version is authoritative and whether new approval is needed under policy governance.

### Small Changes Are Not Necessarily Harmless

A single-line change can widen IAM permissions, switch namespaces, or alter a production endpoint. Conversely, a large volume of documentation might not affect deployment. Classify based on semantics and impact, not diff line count.

## 8. Changes That Must Trigger Re-Evaluation

Typically, the following changes must invalidate approval or trigger re-approval per policy:

- Artifact digest or package bytes change.
- Source commit, submodule, or generated inputs change.
- Rendered deployment manifests change runtime-affecting fields.
- IaC plans change resources, permissions, networks, secrets, or data.
- Target environment/account/cluster/namespace changes.
- Deployment role, trust policy, or permission boundary is expanded.
- Secret reference/version or certificate binding changes in a behavior-affecting way.
- Policy/security gate or admission rules change in a decision-affecting manner.
- Provenance/signature can no longer be verified or signer is revoked.
- Release is revoked/quarantined or a new advisory exceeds thresholds.
- Approval expires or change window closes.

Even if a change only reduces permissions or narrows scope, revalidation is still needed to prove the new deployment plan satisfies policy. Reducing privileges is often lower risk than expanding them, yet access changes should not automatically be treated as immaterial.

## 9. How Revalidation and Re-Approval Differ

**Revalidation** re-runs checks on current inputs to confirm previously approved conditions still hold. **Re-approval** requests a new decision from an authorized person/workload when content, privileges, scope, or risk changes exceed the old approval's bounds.

Examples of revalidation:

- Re-resolving digest and verifying it still matches the release record.
- Checking signatures/provenance and revocation status.
- Re-running policy evaluation under the same policy version.
- Verifying approval has not expired and target remains accurate.
- Verifying IaC state has not drifted beyond permitted conditions.

Examples requiring re-approval:

- New image digest.
- New Terraform plan with different resource actions.
- Deployment target switches to a different production account.
- Role gains additional write/delete or administrative permissions.
- Manifest changes service account, privileged context, host mount, or network exposure.
- Policy exception is broadened or extended.

Revalidation must never automatically convert into automated re-approval. If policy requires human approval, machine jobs can only evaluate and submit a new request, not approve on a human's behalf.

## 10. Verifying Artifacts and Provenance Right Before Deploy

Artifacts must be re-verified at the point of use, even if checked at publish time. This prevents tags, mirrors, caches, or registry metadata from changing between scan and deploy.

Before granting deploy privileges:

1. Retrieve artifact digest from the approved release record.
2. Resolve current reference and verify actual digest.
3. Verify signature and signer identity.
4. Check that provenance subject matches digest.
5. Verify source commit, builder identity, and workflow revision.
6. Verify SBOM/scan results reference the exact digest.
7. Re-evaluate advisory/revocation state per freshness policy.
8. Verify approval remains valid and applies to the current target.
9. Record results in the deployment authorization record.

If digests differ, halt immediately. Never automatically update the approval record to match the new digest. New artifacts must go through build/scan/attestation/approval per standard process.

## 11. Re-Checking Rendered Manifests and Configurations

Input manifests can be transformed by Helm, Kustomize, template engines, operators, or admission mutations. Reviewers must approve the final content sent to the control plane, or approve an immutable rendering rule capable of reproducibly generating the exact output.

Compare:

- Source commit of chart/template.
- Chart/package digest and dependencies.
- Values files and environment overlays.
- Renderer/tool versions and plugins.
- Rendered manifest digest.
- Admission policy and mutating webhook versions.
- Image digest, service account, security context, volumes, capabilities, and network policies.

If rendered output differs from the approved snapshot, produce a semantic diff and re-run policy checks. Sensitive fields include images, command/args, service accounts, `hostPath`, `privileged` flags, capabilities, `hostNetwork`, secret references, ingress, and network policies.

Do not hash only the values file and treat it as the deployment hash. Identical values can generate different outputs if charts, plugins, or renderers change.

## 12. Re-Checking IaC Plans and Remote State

With Terraform, Pulumi, or other IaC tools, approvals are often based on plans. Plans can become stale when remote state, providers, modules, or external resources change.

Before applying:

- Identify exact commits and versions of modules/providers.
- Use the reviewed plan artifact; never silently generate a new plan and apply it under an old approval.
- Verify plan hash and run identity.
- Check remote state version/serial or state lock per tool mechanisms.
- Identify resource actions: create, update, replace, delete, and related permissions.
- Revalidate drift and external dependencies per policy.
- Check target account, region, workspace, and backend.
- Confirm the plan has not expired relative to the change window.

If a new plan must be generated because state changed, compare the new plan against the approved plan. Any change to resource actions or permissions exceeding policy requires a new approval. Never apply an old plan when the tool warns it is stale.

### Note on Plans Containing Sensitive Data

Plan files may contain sensitive values or internal configurations. Store plans in artifact stores with restricted access, encryption, and appropriate retention. Hash plans to bind approvals without exposing plan contents or secrets publicly. Never put raw secrets in approval records.

## 13. Re-Checking Deployment Identity and Privileged Permissions

Even when artifacts and plans do not change, execution permissions may have shifted. Deployment identities must be checked at token or session issuance time.

Factors to verify:

- Issuer and audience of the workload identity.
- Subject claims: repository, workflow, ref, environment, and runner/service identity.
- Granted role/permission set.
- Current permission boundaries, trust policies, and policy attachments.
- Credential lifetime and expiration time.
- Target account/project/cluster and namespace.
- Approval reference bound to the exact service and environment.
- Active break-glass state or exceptions.

If a role was expanded after approval, do not use the old approval to execute new actions. If identity claims do not match the approved workflow or repository, deny credential issuance. Short-lived tokens limit abuse duration but do not replace scope checks.

### Just-in-Time Privilege

Grant privileged permissions right before needed operations and revoke/expire immediately afterward. Deploy jobs should not hold production permissions from the start of build. Role issuance must bind to deployment request, artifact digest, environment, and TTL. If the input fingerprint changes before the token is used, cancel the request and do not reuse the credential.

## 14. Secrets and Configuration Changing After Approval

While secret values should not enter snapshots, secret versions/references can affect outcomes. For example, a deployment using a new secret version may connect to a different endpoint, present a different certificate, or acquire different permissions.

Record:

- Secret manager/path/reference and version ID if available.
- Credential type and scope/role.
- Certificate/key ID, issuer, and expiry.
- Config map/version or external config revision.
- Rotation events and effective timestamps.
- Owner and consuming environment.

Never write secret values, passwords, tokens, or private keys into fingerprints, logs, or approvals. If a secret manager uses aliases like `current`/`latest` rather than pinned versions, determine whether policy requires resolving the version at approval time. For auto-rotating credentials, revalidation may need to confirm new scopes and identities remain valid; if permissions or endpoints changed, require a new approval.

## 15. Policy and Scanner Data Changing After Approval

An approval may have been granted under policy version P1. Before deployment, policy P2 is activated or a vulnerability feed adds a new advisory. Determine which evaluation result is authoritative.

Cases:

- **Stricter new policy:** re-evaluate the snapshot against the new policy; if failing, halt and resolve findings.
- **Relaxed new policy:** do not automatically use a new policy to clear a previously blocked release; policy change approval is required per governance.
- **New advisory:** check artifact packages/materials; if affected, revoke or require remediation.
- **New scanner engine/rules:** re-run or re-evaluate per freshness policy; store new version and report.
- **Modified exceptions:** verify owner, scope, expiry, and new approval.

Never alter policy bundles or suppressions right before deployment to turn a gate green without independent review. Policy versions must be recorded in snapshots and deployment records.

## 16. Approval Expiration and Deployment Windows

Approvals should carry an expiry or change window. A plan approved today may no longer be suitable days later if dependencies, state, policies, or environments change.

Establish:

- Snapshot creation timestamp and approval timestamp.
- Maximum approval duration by change type.
- Permitted deployment change windows.
- Invalidation conditions: input change, policy revocation, signer revocation, target change, or risk alert.
- Revalidation mechanisms immediately prior to deploy.
- Who is authorized to extend and what evidence is required.

Never extend an approval solely by updating its expiry field. Extensions require re-checking the snapshot, threat/advisory state, target drift, and approval authority. Privileged releases may require shorter durations than low-risk config changes.

## 17. Preventing TOCTOU Between Approval and Execution

TOCTOU occurs when a system checks one set of inputs and then operates on a different set. In privileged deployments, the interval between review and apply is a critical boundary.

Measures:

- Create an immutable snapshot before approval.
- Bind approval to a specific fingerprint and target.
- Do not re-resolve mutable tags after approval.
- Never rebuild artifacts inside deployment jobs.
- Apply the exact approved plan artifact; if stale, stop and create a new plan.
- Perform a final fingerprint check right before issuing credentials.
- Use concurrency locks or deployment queues to avoid competing releases.
- Check target state and policy immediately prior to execution.
- Record digests/plan hashes in execution requests and audits.
- After deployment, reconcile actual state against the snapshot.

If the platform cannot fully lock all inputs, shrink the interval between revalidation and use, rely on immutable references, and check at the point of execution. Do not rely on a single check performed hours earlier.

## 18. Pre-Deployment Revalidation Procedure

A pre-deploy gate can follow this sequence:

1. Load the approved approval record and snapshot.
2. Verify approval remains valid, matching change ID, service, and environment.
3. Gather current fingerprints from registry, SCM, deployment config, IaC, policy, and identity provider.
4. Compare composite fingerprint and component digests.
5. Classify all differences according to policy.
6. Verify artifact signatures, provenance, SBOMs, and revocation status.
7. Re-run security/policy checks affected by changes.
8. Verify plan, target state, and deployment role.
9. If material changes occurred, halt and require a new snapshot/approval.
10. If no material changes occurred and all revalidations pass, issue short-lived deployment authorization.
11. Record verification results and used fingerprint in the deployment record.
12. Execute the exact verified digest/plan; check runtime/infra state post-deploy.

Each step must return an explicit status: `match`, `changed-and-revalidated`, `approval-required`, `expired`, `revoked`, or `unverifiable`. Never collapse these into a generic boolean that loses root-cause context.

## 19. Fingerprint Comparison Gate Logic Example

Pseudocode example:

    approved = load_approval(change_id)
    current = collect_trusted_input_snapshot(deployment_request)

    if approved.is_expired or approved.is_revoked:
        deny("approval expired or revoked")

    if current.target_id != approved.snapshot.target_id:
        deny("deployment target changed")

    if current.artifact_digest != approved.snapshot.artifact_digest:
        require_new_approval("artifact digest changed")

    if current.plan_digest != approved.snapshot.plan_digest:
        require_new_approval("infrastructure plan changed")

    if current.policy_digest != approved.snapshot.policy_digest:
        revalidate_policy_and_require_approval_if_needed()

    if current.identity_scope != approved.snapshot.identity_scope:
        require_new_approval("deployment privilege changed")

    verify_signature_provenance_and_revocation(current)
    verify_security_gate_freshness(current)
    issue_short_lived_deploy_authorization(current)

The pseudocode illustrates decision logic only. In real implementations, data must come from trusted sources, follow schema versioning, and handle errors properly. Never use objects sent directly by the request caller as the sole source for artifact digest, role scope, or target ID. `deny` must halt the pipeline and log an audit entry; `revalidate` must never self-grant human approvals.

## 20. Manifest and Approval Record Example

A deployment request can reference a release record and snapshot:

    deploymentRequest:
      changeId: CHANGE-2026-0042
      releaseSnapshotId: release-snapshot-0184
      artifact:
        reference: registry.example.internal/team/api
        digest: sha256:APPROVED_DIGEST
      deployment:
        target: production-cluster-a
        namespace: api
        renderedManifestDigest: sha256:MANIFEST_DIGEST
        planDigest: sha256:PLAN_DIGEST
      policy:
        bundleDigest: sha256:POLICY_DIGEST
      identity:
        workloadSubject: repo:org/api:environment:production
        role: api-production-deployer
      approval:
        approvalId: APPROVAL-REFERENCE
        expiresAt: APPROVAL_EXPIRY

Approval records must store the snapshot fingerprint and approver identity. When a request arrives, the control plane validates this record and issues a time-bounded credential. Values above are placeholders; do not use as actual configurations. Never include secret values in records.

## 21. Handling Non-Material Changes

Humans should not have to re-approve every metadata adjustment. Yet the pipeline must prove the changed field does not affect behavior, permissions, targets, or deployed content.

Skipping re-approval may be considered when:

- Only descriptions/ticket annotations unused during deployment changed.
- Ordering or formatting changes after canonicalization do not alter semantics.
- A mirror updates internal metadata while the verified artifact digest remains identical.
- Scanner databases update and re-evaluation confirms the artifact still satisfies current policy.

Conditions:

- The field is classified as non-material in the schema.
- Tests prove canonical output/digest did not change.
- Policy permits automatically retaining the approval.
- Audits record before/after values and justification for not requiring re-approval.
- No hidden changes occurred in artifacts, permissions, or targets.

If these conditions cannot be proven, fall back to revalidation or require a new approval. Do not rely on claims that something is "just metadata" without verifying how the system uses that field.

## 22. Handling Material Changes and New Approvals

When material inputs change, the workflow must create a new release/deployment candidate rather than modifying the approved snapshot.

1. Halt jobs waiting to deploy and revoke unused deployment authorizations.
2. Create a new snapshot from current inputs.
3. Re-verify source, artifacts, dependencies, policy, and target.
4. Run affected security checks.
5. Generate a diff between old and new snapshots.
6. Document the reason for the change and any new risks.
7. Request re-review from appropriate reviewers/approvers.
8. Revoke or mark the prior approval `superseded`.
9. Issue deploy privileges only after the new approval is valid.
10. Store links between the old approval, new snapshot, and final deployment.

Never edit digests or plan hashes inside an old approval record to match new inputs. Doing so corrupts the audit trail and makes it impossible to tell what content the reviewer approved.

## 23. Protecting Approvals and Deployment Authorizations

Approval records and deployment tokens are sensitive assets. Attackers may attempt to alter approvals, reuse old approvals, or acquire tokens after inputs have changed.

Controls:

- Approvals are recorded by a dedicated identity with strong authentication and auditing.
- Approvers cannot self-approve changes they authored if policy mandates separation of duties.
- Approvals bind snapshot ID, target, action, expiry, and change ID.
- Approval records maintain integrity; modifications generate new revisions and audits.
- Deployment tokens are issued only after revalidation.
- Tokens have short TTLs, specific audiences, and narrow scopes.
- Tokens are canceled if requests expire, fingerprints change, or approvals are revoked.
- Never store tokens in artifacts, logs, or shared workspaces.
- Break-glass requires justification, independent approvers, expiry, and post-incident review.

If the approval service or identity provider is unavailable, never bypass checks to perform a privileged deployment. Use a pre-approved emergency procedure with evidence and auditing; if none exists, halt deployment.

## 24. Audit Trail for Revalidation and Re-Approval

Every input comparison must record sufficient data to reconstruct the decision:

- Approval ID and approved snapshot/fingerprint.
- Current fingerprint and collection timestamp.
- Changed components, old/new values or old/new digests.
- Data sources and collecting identity.
- Materiality classification and policy version.
- Step-by-step revalidation results.
- Decision: retain approval, require new approval, deny, or exception.
- Approver, owner, and change/ticket reference.
- Deployment authorization ID, role scope, and expiry.
- Actual digest/plan hash executed.
- Deployment outcome and post-deploy verification.

Never log secret values or tokens. For secret rotations, record reference/version IDs and scope verification results. Audits should be sent to a system independent of runners and deployment jobs; never grant jobs with production privileges permission to delete their own logs.

## 25. Responding When Input Changes Are Detected Mid-Deploy

If inputs are found to have changed after revalidation but before or during execution, halt unexecuted parts and evaluate already applied state.

1. Halt subsequent steps and issue no further permissions.
2. Cancel active tokens/sessions if the request is no longer valid.
3. Record the approved fingerprint, observed fingerprint, and detection timestamp.
4. Identify which operations have run and which resources changed.
5. If no real changes occurred, build a new candidate and require revalidation/approval.
6. If partially applied, inspect target state and decide on rollback or completion per incident/change procedures.
7. Preserve logs, plans, artifact digests, registry audits, and control-plane events.
8. Inspect permissions or credentials used during the discrepancy window.
9. Revoke identities/tokens if signs of abuse appear.
10. Generate a deployment record accurately reflecting the final state.

Never run blind rollbacks if doing so could delete data or worsen infrastructure state. Choose recovery actions based on plan, state, and actual impact; require authorized decision-makers when production risk exists.

## 26. Scenario Examples

### Scenario A: Image Tag Changes After Approval

A reviewer approves `service-api:3.4.0` after the scanner checked digest A. Before deploy, the registry returns digest B for that tag.

Handling:

- Compare current digest against the release record.
- Halt deploy because digest B is unapproved.
- Inspect registry audit logs and publisher identity.
- Retain digest A along with its approved signature/provenance.
- If B is a valid new release, run scans and obtain a new approval.
- Deploy by specific digest; do not continue using the tag.

### Scenario B: IaC Plan Becomes Stale Due to Remote State Change

An approved plan creates one resource and updates one policy. Before apply, the state serial changed due to another change.

Handling:

- Do not apply the stale plan.
- Generate a new plan from current state.
- Compare resource actions and permission diffs against the old plan.
- If material changes exist, request a new approval.
- Record plan hash and state version in a new snapshot.

### Scenario C: Deployment Role Permissions Expand

An old approval restricted the deployer to one namespace. The trust policy was later modified allowing the role to alter multiple namespaces.

Handling:

- Revalidate role policy and trust policy version.
- Halt token issuance under the modified role.
- Restore minimal scope or obtain a new approval for the requested scope.
- Check audit logs to verify whether the expanded role was already used.
- Separate roles by service/environment if permission scope is overly broad.

### Scenario D: Vulnerability Feed Adds New Advisory

The artifact digest did not change, yet a new feed flags a dependency as affected.

Handling:

- Re-evaluate the SBOM of the exact digest.
- Verify affected version range and applicability.
- Apply the latest or governance-authoritative policy.
- If thresholds are exceeded, revoke approval or require a time-bounded exception.
- If unaffected, retain evidence and keep approval per policy.

## 27. Testing Change-Detection Mechanisms

Run tests in a test environment to confirm approvals are never reused when material inputs change.

| Scenario | Expected result |
|---|---|
| Artifact tag points to a different digest | Revalidation detects mismatch and requires new approval. |
| Source commit changes | Snapshot fingerprint differs; old approval does not apply. |
| Rendered manifest changes service account or image | Gate requires re-review. |
| IaC plan hash differs due to remote state | Old plan not applied; new plan and approval created if needed. |
| Deployment target switches cluster/account | Halted because approval binds to old target. |
| Role permissions expand | Credential issuance denied until scope is approved. |
| Secret reference switches version | Policy revalidation runs; re-approve if semantics/privileges changed. |
| Vulnerability feed adds CVE affecting artifact | Re-evaluate and revoke/block per policy. |
| Policy bundle changes | Re-run gate with authoritative policy; new approval if governance requires. |
| Approval expires | Deployment token not issued. |
| Approval is revoked | Deployment halted even if prior scans PASSED. |
| Revalidation service unavailable | State `unverifiable`; fail closed per policy. |
| Inputs change after token issuance | Cancel token/request and halt unexecuted steps. |
| Formatting-only change after canonicalization | Keep approval only if schema/policy prove semantics unchanged and audit records it. |

Test both positive and negative cases. Do not verify only that the pipeline blocks; verify audits accurately record old/new inputs, approval ID, decision, and the identity performing comparison.

## 28. Operational Metrics

Monitor revalidation mechanism quality:

- Percentage of deployments with complete input snapshots and fingerprints.
- Percentage of approvals bound to artifact digest, plan hash, and target ID.
- Count of approvals invalidated due to input changes.
- Count of detected tag, manifest, plan, or permission drift events.
- Percentage of revalidations completing before issuing privileged credentials.
- Count of deployments blocked due to expired or revoked approvals.
- Time from change detection to re-approval.
- Count of exceptions/break-glass uses and percentage reviewed on time.
- Count of failed revalidations due to verifier/registry/state service unavailability.
- Percentage of deployment records containing fingerprints and post-deploy evidence.

Do not optimize the rate of invalidated approvals to zero. Detecting real changes and halting promptly is a sign that controls are working. Focus on reducing out-of-band changes and shortening evaluation turnaround while preserving evidence.

## 29. Checklist for Revalidating When Input Sources Change After Approval

- [ ] Approvals bind to versioned, immutably stored snapshots/fingerprints.
- [ ] Snapshots record source commit, artifact digest, dependencies/materials, and provenance.
- [ ] Rendered deployment manifests and IaC plans have stored digests/hashes.
- [ ] Target environment/account/cluster/namespace is bound in the approval.
- [ ] Policy bundle, scanner/rule versions, and gate results are recorded.
- [ ] Deployment identity, trust policy, role scope, and permission boundary are verified.
- [ ] Secret/config references and versions are recorded without storing secret values.
- [ ] Revalidation gathers inputs from trusted registries, SCMs, IaC states, policies, and identity providers.
- [ ] Changes are classified material/non-material per policy; do not rely on diff line count.
- [ ] Changes to artifact digest, source, plan, target, or privileges invalidate approvals per policy.
- [ ] New advisories/policies trigger re-evaluation before granting deploy privileges.
- [ ] Stale plans or state drift halt apply and trigger generating a new plan.
- [ ] Deployment tokens are issued only after revalidation, with constrained TTL/audience/scope.
- [ ] TOCTOU is mitigated via immutable references, concurrency controls, and check-right-before-use.
- [ ] Approval expiry/revocation is checked at execution time.
- [ ] Re-approvals create new records; never edit old snapshots/approvals to fit new inputs.
- [ ] Audits store old/new fingerprints, diffs, data sources, decisions, and identities.
- [ ] Post-deploy runtime/infra state is reconciled against the executed snapshot.
- [ ] Procedures exist to halt, revoke tokens, preserve evidence, and handle partial deployments.

If an item is unmet, record the unverified input, target, permission, or evidence, along with owner and conditions required before privileged deployment. Prioritize changes that can swap artifacts, expand privileges, switch targets, or alter resource actions.

## Conclusion

Approvals protect only the exact set of inputs reviewers evaluated. Prior to privileged deployment, pipelines must re-collect fingerprints across artifacts, sources, manifests, IaC plans, policies, identities, secret references, and targets; compare against the approved snapshot; and then revalidate or require a new approval based on impact. Changes to digests, plans, targets, or privileges must not inherit old approvals. Privileged credentials are issued only after the final check, with constrained scope and TTL; all changes and decisions must be audited. When revalidation occurs immediately before use and post-deploy state is reconciled, pipelines reduce TOCTOU risks and ensure production actions stay within approved bounds.

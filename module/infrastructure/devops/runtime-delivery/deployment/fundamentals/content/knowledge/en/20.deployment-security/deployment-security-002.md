# Separating Change Proposal, Approval, and Application Permissions

A production deployment typically involves multiple decisions: choosing an artifact, identifying the target environment, modifying resources, adjusting traffic, and handling data. If a single person or credential can propose a change, approve it themselves, and then apply it without independent control, an operational mistake or compromised account can directly impact the live system serving users.

**Separation of duties (SoD)** is the principle of dividing critical permissions among different roles or identities so that no single actor can execute an entire sensitive chain of actions alone. In software deployment, permissions to **propose**, **approve**, and **apply** changes must be clearly separated. Separating these permissions reduces the risk of unauthorized changes, unintended violations, and difficulty tracing accountability.

## 1. Three actions that must be distinguished

### Propose change

The proposer (person or system) creates a deployment request, updates manifests, selects an artifact, modifies configurations, or defines the rollout scope. They provide justification, test evidence, expected impact, and a recovery plan. Proposing creates a candidate change for review; it does not grant permission to push that change into production.

### Approve change

An authorized party evaluates the proposal content, evidence, and risks, then permits or rejects it. Approval must be bound to specific content—such as release ID, artifact digest, environment, scope, and deployment plan revision. A generic agreement to "this release" is insufficient if the artifact or scope can change afterward.

### Apply change

A pipeline, deployment service, or GitOps controller executes the approved change. The executing identity must hold appropriately scoped permissions and verify both approval and policies before acting. Neither the proposer nor the approver should have a way to silently alter what gets applied after the decision is made.

```mermaid
flowchart LR
    A[Proposer creates change] --> B[Review evidence and plan]
    B --> C{Authorized approval?}
    C -- No --> D[Reject or revise proposal]
    D --> A
    C -- Yes --> E[Bind approval to plan revision]
    E --> F[Deployment identity verifies approval]
    F --> G[Apply approved change]
    G --> H[Record outcome and audit evidence]
```

Separating the three actions does not necessarily mean each action is always performed by a different individual. Groups, automated systems, and policies can be used to achieve the right level of control. What matters is that the person or identity with permission to author content cannot grant themselves permission to approve and execute the entire production change without independent guardrails.

## 2. Roles and responsibilities

A controlled deployment model typically defines the following roles:

| Role | Responsibility | Required permissions | Permissions that should not be granted by default |
|---|---|---|---|
| Proposer / Release author | Create release requests, select artifacts, and declare scope | Create branches, pull requests, or deployment plans | Self-approve their own production changes |
| Reviewer | Inspect diffs, tests, compatibility, security, and impact | Read evidence, request changes, comment | Modify content after approval without creating a new revision |
| Approver | Accept risk and authorize changes per policy | Approve within assigned environments and scopes | Automatically hold runtime or secrets admin privileges |
| Deployment identity | Apply an approved plan | Machine permissions scoped by service, namespace, or target | Arbitrary interactive access to all environments |
| Operator / Incident responder | Monitor, diagnose failures, and execute emergency procedures | Observe, diagnose, and controlled rescue privileges | Use emergency privileges for routine day-to-day work |
| Auditor | Inspect evidence and change history | Read audit logs, approvals, and deployment records | Modify or delete audit evidence |

One person may hold multiple roles in low-risk environments, but production requires clear independence rules. For example, a pull request author cannot self-approve that pull request; a deployment identity must not bypass approval simply because the pipeline was triggered by that same person.

## 3. Controlled change flow from proposal to application

A production deployment flow can be structured into the following steps:

1. **Create release request:** record service, release ID, artifact digest, environment, target, and change reason.
2. **Generate deployment plan:** render configuration, compute diffs, identify resources to create/update/delete, rollout strategy, and related migrations.
3. **Run automated checks:** verify artifact, signatures, test evidence, policies, schema, capacity, secret references, and scope.
4. **Independent review:** reviewers inspect changes and warnings, requesting revisions if evidence is missing.
5. **Approval:** an authorized approver confirms the exact plan revision and production scope.
6. **Pre-apply verification:** the deployment system verifies that approval is still valid, the plan is unchanged, the target is accurate, and policies still pass.
7. **Apply:** the deployment identity executes operations within its granted permissions.
8. **Post-apply verification:** monitor rollout, readiness, traffic, errors, and business metrics.
9. **Record:** store the outcome, proposer, approver, executing identity, and any recovery actions.

Separation allows approvers to evaluate a concrete plan while enabling the execution system to verify that decision before altering the environment.

## 4. Approvals must bind to immutable content

An approval is meaningful only when you know exactly what it authorizes to be applied. A deployment plan should minimally include:

- Release ID and artifact URI with digest/checksum.
- Source commit, build run, and test/scan/provenance evidence.
- Environment ID, account/project, region, cluster, and namespace.
- Service, resource selector, tenant, or rollout scope.
- Diff of resources and configurations to be changed.
- Secret references and access policies, excluding secret values.
- Data migrations, API changes, and version compatibility.
- Rollout strategy, traffic weights, batch sizes, and timeouts.
- Guardrails, stop criteria, and rollback or roll-forward plan.

Bind the approval to a plan revision or hash of the resolved content. If the artifact digest, target, scope, critical configuration, or rollout parameters change after approval, the plan must produce a new revision and be re-evaluated under policy.

For example, an approver authorizing deployment of `orders-api` digest A to staging does not mean digest A is approved for production. Similarly, approving a 5% canary does not automatically authorize scaling to 100% if policy requires a separate decision.

## 5. Independent review and no self-approval rules

Reviews must check both technical correctness and operational impact. Depending on the change type, reviewers may verify:

- Does the artifact match the digest and have required checks passed?
- Is the diff within the requested scope?
- Are there changes to permissions, network policies, secret access, or sensitive data?
- Are there migrations or API changes affecting currently running versions?
- Are capacity, rollout strategy, and health gates sufficiently safe?
- Are stop criteria and a viable recovery plan defined?

For production, enforce a **self-approval prohibited** rule: the change author cannot be the sole approver of that change. High-risk changes may require two independent approvers or one approver from the service-owning team alongside one from operations/security.

Do not equate the number of approvals with review quality. Two people clicking approve without inspecting the diff or evidence provides no real control. The system should require reviews on the exact revision and record identity, timestamp, and approved content.

## 6. Permissions of the deployment identity

Applying changes should be performed by a dedicated machine identity, such as a service account, workload identity, or short-lived token issued for the job. This identity needs minimal permissions strictly sufficient for its assigned task.

A well-designed deployment identity should:

- Be bound to a specific pipeline or controller.
- Have a scope restricted by environment, namespace, service, or resource type.
- Receive permissions only for the required duration if the platform supports JIT access.
- Not be shared with personal accounts or system-wide admin accounts.
- Not be allowed to self-approve releases or modify audit logs.
- Support credential rotation/revocation and log every usage.

Pipelines must verify approval before using an identity with apply privileges. Never grant production credentials to build/test jobs or allow arbitrary scripts to obtain credentials merely because they run inside the same CI system.

If using GitOps, merge permissions for production configuration and controller reconciliation permissions must also be separated. Pull request authors should not self-merge when policy requires an independent reviewer; the controller should only watch its assigned source and path with correspondingly scoped RBAC.

## 7. Least privilege and environment-based separation

Privilege rigor should increase with environment sensitivity:

| Environment | Typical controls applied | Example execution permissions |
|---|---|---|
| Development | Broader automation in a sandbox, still using dedicated identities | Deploy to development namespace |
| Test | CI auto-deploys after test gates; data is isolated | Update test resources and run integration tests |
| Staging | Release review and production-like checks | Deploy services within staging scope |
| Production | Independent approval, policy gates, auditing, and short-lived permissions | Apply only approved plans to a specific service/namespace |

Never use one credential with admin permissions across all environments for every job. Separating identities and targets limits blast radius when a runner, token, or repository is compromised.

Least privilege must also apply at the operation level. A pipeline updating an image and replica count does not necessarily need permission to read every application's secrets, create cluster roles, or delete namespaces. If a release requires database or IAM changes, use a separate step and permissions suited to that scope.

## 8. Policy gates before granting apply permissions

Policy gates automatically check mandatory conditions before altering an environment, reducing reliance on reviewers catching every mistake manually.

Common gates include:

- Artifact digest matches the release record and signature/provenance is valid.
- Tests, security scans, and compatibility checks meet requirements.
- Target and scope are within the pipeline's allowlist.
- The deployment plan was generated from a reviewed revision.
- Approval matches the required role, target environment, and has not expired.
- The proposer did not self-approve where policy prohibits it.
- No post-approval changes invalidated the plan.
- Capacity, rollout limits, and change windows meet conditions.
- Migrations, backups, and recovery plans are declared if data is modified.

Gates must return machine-readable results and record clear rejection reasons. There should never be a `skip_approval=true` parameter that any pipeline runner can toggle. Exceptions must be governed by roles, expirations, and a separate audit trail.

## 9. Time-bound approvals and re-verification

A plan's state can change after approval: an artifact is revoked, credentials expire, targets drift, new policies take effect, or the change window passes. Therefore, approval must not be treated as permanent authorization.

Before applying, the system must verify:

- The approval is still within its validity window.
- The plan revision and hash match the approved content.
- The artifact still exists, is trusted, and has not been revoked.
- Target and scope still match the deployment request.
- Policy gates still pass at execution time.
- No new risk changes have occurred since review.

If any condition changes, the pipeline must halt, generate a new plan, or request re-approval. This is especially important when approvals are granted well ahead of execution or across multi-step deployments.

## 10. Separating permissions in push deployment and GitOps

### With push-based deployment

Developers can create release requests or pull requests; reviewers/approvers inspect and approve; pipeline runners use a deployment identity to apply. The person triggering the pipeline does not necessarily need direct cluster access. The pipeline must verify approval before obtaining credentials or calling administrative APIs.

Runners should be separated by environment or receive short-lived target-scoped credentials. Never allow build jobs from untrusted branches to access production secrets. Production deploy steps must run only from protected sources, branches, or releases.

### With pull-based GitOps

Proposers open pull requests updating desired state. Reviewers verify diffs, artifact digests, targets, and policies. Authorized approvers merge or approve according to repository rules. The GitOps controller watches protected branches/paths and reconciles using a dedicated identity.

Merge permissions and controller permissions are two distinct layers. Those with merge rights can alter desired state; the controller holds rights to apply those changes in the cluster. Restrict both, protect repositories, and bound reconciliation scope.

## 11. Emergency access and break-glass

During severe incidents, standard approval workflows may slow down recovery. Break-glass is a controlled emergency access mechanism used only when operational conditions demand it.

A break-glass process should include:

- Clear activation criteria, such as major impact to availability or data safety.
- Dedicated emergency identities, strongly protected and not used daily.
- Permissions restricted by duration, scope, and required operation types.
- Logging justification, incident ID, requester, and verifier when circumstances permit.
- Independent audit logging and immediate alerts upon use.
- Revoking permissions once the incident is contained.
- Post-incident review and updating desired state/deployment records to reflect applied changes.

Break-glass must never become a routine bypass for standard release approvals. If a team frequently relies on emergency access, it signals that processes or operational permissions need redesigning.

## 12. Audit trails and accountability evidence

To audit a deployment, you must be able to reconstruct who proposed it, who approved it, which identity applied it, and what changed in the system.

Deployment records should retain:

- Authenticated identities of proposer, reviewer, and approver.
- Release ID, source commit, artifact digest, and evidence references.
- Plan revision/hash, environment ID, target ID, and scope.
- Reviewed diff and approval timestamp.
- Deployment identity, job/run ID, and permissions used.
- Apply timestamp, step outcomes, and affected resources.
- Readiness, smoke test, health gate, and post-deployment results.
- Any retries, rollbacks, roll-forwards, or break-glass actions.

Audit logs must be protected against modification or deletion by the deployment identity itself. Forward logs to centralized storage or an audit system with append-only write access and independent read controls. Never log tokens, passwords, or secret values; store only safe references and required metadata.

## 13. Example: releasing Orders API to production

Suppose a development team finishes `orders-api` version `4.2.0`. CI builds the image, runs tests and scans, and publishes the artifact with an immutable digest. The release author creates a production deployment request specifying the digest, commit, migrations, rollout strategy, and service scope.

The pipeline renders the deployment plan, verifies the production target, computes the diff, and checks capacity. Results are attached to the pull request or release request. An independent reviewer verifies API compatibility, schema migrations, security scans, routing, and the recovery plan. A production approver inspects the exact plan revision and authorizes the change per policy.

When the pipeline begins applying, the deployment service confirms the approval is still valid, the plan hash is unchanged, and the target remains accurate. It issues a short-lived token to a deployment identity scoped solely to update `orders-api` in the production namespace. The identity applies the manifests, monitors the rollout, and runs smoke tests. Once readiness and guardrails pass, the pipeline records the release with proposer, approver, executing identity, and results.

If the digest changes after approval, the pipeline halts and requires a new plan. If the rollout fails, the operator can halt expansion and trigger the prepared rollback plan. If an incident forces an emergency change, break-glass usage is logged with the incident ID, permissions are revoked after mitigation, and the change is reconciled back into the desired-state source.

## 14. Common mistakes in separating duties

**One person both creates and self-approves:** review is not independent. Enforce self-approval prohibition for production changes.

**Approval not bound to a plan:** artifacts or scopes can change after approval. Bind approvals to digest, target, and plan revision/hash.

**Approvers hold broad apply permissions:** changes can be made outside controlled pipelines. Separate approve permissions from deployment identities.

**Runners share generic admin credentials:** a single compromised job can affect multiple environments. Use dedicated identities, narrow scopes, and short-lived tokens.

**Untrusted build jobs hold production secrets:** code from untrusted branches or pull requests can steal credentials. Supply secrets only at protected stages and sources.

**GitOps controller holds unnecessary cluster-wide rights:** a manifest error can impact the entire cluster. Restrict RBAC and reconciliation scope.

**Stale approvals reused after policy changes:** plans no longer meet current rules. Re-evaluate gates immediately before applying.

**Unrevoked break-glass access:** emergency rights become standing access. Enforce expirations, alerts, and post-incident reviews.

**Audit logs deletable by deployment identity:** accountability evidence cannot be trusted. Separate log write access from log administration.

## 15. Separation of duties design checklist

Before enabling production deployments, verify:

- [ ] Propose, review, approve, and apply permissions are clearly distinguished.
- [ ] Change authors cannot self-approve their own production changes when policy requires independence.
- [ ] Approvals bind to artifact digest, target, scope, and plan revision/hash.
- [ ] Content changes after approval force a new revision or re-approval.
- [ ] The deployment identity is a dedicated, least-privilege, revocable machine identity.
- [ ] Runners/controllers cannot exceed their assigned service or environment scope.
- [ ] Untrusted build/test jobs have no access to production secrets.
- [ ] Policy gates verify artifact, test evidence, target, approval, and rollout limits before applying.
- [ ] Approvals are time-bound and re-checked immediately prior to execution.
- [ ] Push runners and GitOps controllers have clear permission boundaries.
- [ ] Break-glass has conditions, expiration, auditing, and post-incident review.
- [ ] Audit trails completely record proposer, approver, deployment identity, plan, and outcomes.
- [ ] Audit evidence is protected from modification or deletion by deployment identities.
- [ ] Rollback and emergency change procedures are rehearsed commensurate with risk.

Separating proposal, approval, and application permissions ensures production changes pass through accountable, evidence-backed checkpoints. When approvals bind to immutable plans, deployment identities hold minimal permissions, and audit trails remain independent, organizations can automate releases while retaining clear control over who authorized each change, who executed it, and how the system was affected.

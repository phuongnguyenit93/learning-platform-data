# Preventing One Person from Proposing, Approving, and Granting Sensitive Permissions

In protecting source code repositories and CI/CD pipelines, a dangerous change can pass through multiple control gates while still being controlled by a single individual. That person opens a pull request, self-approves it, edits branch protection rules, grants secrets to a workflow, and then uses deployment permissions to push the change to production. Each individual action may look valid within the system, but when one principal proposes, decides, and expands their own permissions to carry out the action, the control gates are no longer independent.

This risk is commonly known as conflict of duties or lack of **separation of duties**. The goal is to ensure no single person can unilaterally complete an entire sensitive chain of actions. The proposer supplies the change and rationale; an independent approver evaluates the evidence; and an identity governance person or system grants permissions according to controlled policy. Pipeline execution identities receive only the required permissions after conditions are met.

In protecting the entire CI/CD pipeline—from source code and workflow definitions to runners, dependencies, secrets, and release artifacts—you must protect both code contents and the mechanisms governing who can change code, who can approve, and who can grant permissions. A good review rule becomes ineffective if the same person can alter the rule or add themselves to a bypass group.

## Learning objectives

After completing this lesson, learners will be able to:

- Identify action chains in which a single principal can propose, approve, and grant permissions to themselves.
- Design separation of duties among contributors, reviewers, environment owners, repository administrators, and identity administrators.
- Protect branch protection rules, `CODEOWNERS`, workflows, secrets, and administrative privileges from unilateral changes.
- Apply least privilege, independent approvals, and time-bound permission grants for sensitive actions.
- Design controlled emergency exceptions and audit evidence to trace decisions.
- Evaluate residual risk when small organizations cannot staff separate individuals for every role.

## 1. Understanding conflict of duties properly

### Three actions that must be independently controlled

A pipeline change can pass through three groups of actions:

1. **Propose:** create or edit code, workflows, build configs, release rules, or request secrets or access rights.
2. **Approve:** confirm the change meets technical, security, and operational requirements; authorize merging or deployment.
3. **Grant permissions:** assign or modify repository permissions, admin rights, secret access, runner permissions, registry permissions, or cloud permissions so the action can take place.

One person may participate in multiple stages for low-risk tasks. What must be prevented is a single person controlling an entire sensitive action end-to-end without independent verification. For example, a pull request author must not count as an independent reviewer for that same pull request. A requester for production admin rights must not self-approve and self-grant those rights when policy requires two-person control.

Separation of duties does not mean every operation requires a committee. Identify actions that can shift trust boundaries, elevate privileges, bypass security gates, or affect production; then require an independent principal to review those specific actions.

### Distinguishing users, roles, and execution identities

- **User:** an individual authenticated on the SCM platform, IAM system, or deployment tool.
- **Role:** a set of responsibilities and permissions granted by policy, such as contributor, reviewer, repository administrator, environment approver, or identity administrator.
- **Execution identity:** the principal that a job, runner, bot, or service account uses to call APIs and operate on resources.
- **Resource owner:** the team accountable for a repository, environment, secret, registry, or cloud account.

One person can hold multiple roles in a system, so checking only role names is insufficient. Policies must check the actual principals of the requester and approver, the relationship between them, and the identities granting or exercising permissions. Even a bot with a different name than the user provides no independence if the proposer can configure or control that bot to self-approve their requests.

### Common conflict scenarios

| Action chain | Why it is dangerous | Required controls |
|---|---|---|
| Pull request author self-approves | The author validates their own work | Exclude the author from eligible reviewers; require independent reviewers |
| Maintainer modifies branch rules and self-merges | Someone with admin rights can bypass review policies | Protect admin configurations, restrict bypasses, and log policy changes |
| Proposer adds themselves to `CODEOWNERS` or reviewer team | Can manufacture an approver on paper | Independent review for ownership and reviewer-team changes |
| Workflow author grants secrets or cloud roles to their workflow | Code they control gains elevated privileges without evaluation | Separate workflow editing, secret management, and permission approval |
| Production access requester self-approves and self-assigns role | No independent verification for new privileges | Access request workflow with independent approver and policy-driven provisioning |
| Releaser swaps artifact after approval | Deployed object may differ from approved object | Bind approval to an immutable digest and re-verify before deployment |

## 2. Designing a separation-of-duties matrix

A responsibility matrix helps uncover where one principal might hold conflicting permissions. Use RACI or a simple permission table, provided it identifies who proposes, who approves, who executes, and who can modify policies.

| Activity | Proposer | Independent approver | Executor / granter | Evidence |
|---|---|---|---|---|
| Application code change | Contributor | Non-author reviewer or `CODEOWNER` | Platform merges per branch rules | Pull request, commit SHA, review, check status |
| Workflow or pipeline change | Maintainer / contributor | Pipeline `CODEOWNER` and security reviewer as needed | CI platform runs accepted workflow | Workflow diff, action versions, token permissions, check results |
| Branch protection change | Repository administrator requests | Repository owner or independent security administrator | Delegated administrator applies config | Change request, before/after config snapshot, audit event |
| Repository or IAM access grant | Access requester or direct manager | Resource owner and/or security/IAM approver per risk | IAM/PAM or delegated administrator | Access request, scope, duration, decision, provisioning log |
| Secret or environment access grant | Workflow/job owner proposes | Secret/environment owner | Secret manager or CI system grants access | Secret reference, authorized principals, job, and environment |
| Production release | Release manager or automation requests | Independent environment approver | Deploy job using dedicated workload identity | Digest, provenance, security gate, approval, and deployment log |

The matrix must match the real organizational structure. Do not merely write a generic group name like "DevOps" if every member of that group can approve one another unilaterally or self-approve. Define eligible reviewer criteria, permitted actions, and how the system verifies independence.

### Defining conflicting permission pairs

Certain permission pairs must be evaluated as conflicts:

- Modifying release workflows and self-approving those workflow changes.
- Modifying branch protections or `CODEOWNERS` lists and self-merging changes.
- Requesting IAM permissions and self-approving or self-granting IAM permissions.
- Modifying secret/environment policies and reading secrets or deploying directly.
- Building artifacts, altering provenance, or signing artifacts and self-certifying release eligibility.
- Administering privileged runners while simultaneously controlling untrusted code running on them.

One person might hold two roles within an organization, yet must not be allowed to use two conflicting permissions to complete the same transaction. Enforce per-transaction checks: the proposing principal, approving principal, permission-granting principal, and exercising principal must be recorded distinctly.

## 3. Protecting control points in the repository

### Branch protection and merge rules

For release or main branches:

- Require pull requests instead of direct pushes; limit who can write directly.
- Enforce risk-appropriate review counts and exclude the author from eligible reviewers for that change.
- Require `CODEOWNER` reviews for workflow directories, build scripts, security configs, and release policies.
- Require mandatory status checks and security gates to complete before merging.
- Dismiss stale approvals when new commits alter reviewed content, if supported by the platform.
- Restrict bypass rights. When bypass is needed, require a justification, independent approver, and audit log.
- Prevent proposers from altering protection conditions currently governing their own changes.

Specific option names and behaviors vary across Git platforms. When implementing, verify the provider's equivalent features and confirm repository admins cannot silently disable mandatory rules.

### Using CODEOWNERS and reviews for sensitive areas

`CODEOWNERS` can designate teams responsible for reviewing critical repository areas. Example:

```text
# Illustrative example; replace group names with actively governed teams
/.github/workflows/       @org/pipeline-security
/build/                   @org/build-platform
/deploy/                  @org/release-engineering
/infra/iam/               @org/identity-security
/secrets-policy/          @org/security-operations
```

The `CODEOWNERS` file itself is configuration code affecting approval authority. Therefore, changes to this file must be reviewed by an independent owning team. Never allow a pull request that adds the submitter to `CODEOWNERS` to be approved by that same submitter. Designated teams must be governed via separate membership and permission processes with conflict-of-duties checks.

`CODEOWNERS` also does not replace branch protection. Configure the repository to actually enforce code owner reviews while restricting bypasses and rule-editing permissions.

### Protecting workflows and pipeline configurations

Workflows can change how tokens are issued, secrets are retrieved, runners are chosen, and deployments occur. Treat changes in pipeline directories as privileged changes:

- Mandate independent reviews for changes to workflows, reusable workflows, composite actions, build scripts, and deploy scripts.
- Pin critical actions and dependencies to immutable versions or digests where supported.
- Review any change increasing token permissions, adding secrets, expanding triggers, changing runners, or allowing runs from untrusted sources.
- Use minimal default permissions and declare specific permissions per job.
- Prevent unreviewed workflows from modifying branch protections, `CODEOWNERS`, IAM, or secret policies.
- Separate workflows testing contributed code from high-privilege release workflows.

Reviews must focus on the impact of the change. A single line of YAML can open repository write access, switch runners to a cloud-privileged pool, or run untrusted pull requests in a privileged context.

## 4. Preventing self-granting of sensitive permissions

### Lifecycle-based permission management

Sensitive permissions need a dedicated lifecycle from request to revocation:

1. **Request:** user states resource, action, business justification, needed duration, and task to accomplish.
2. **Identify owner:** system identifies the owner of the repository, environment, secret, or cloud account.
3. **Independent evaluation:** owner or delegated approver checks necessity, scope, duration, duty conflicts, and risk level.
4. **Provisioning:** IAM/PAM or delegated administrator assigns the exact role and scope per decision; the proposer cannot edit memberships or policies to grant themselves access.
5. **Usage:** permissions activate for the required timeframe with appropriate authentication and action logging.
6. **Revocation and review:** temporary permissions expire automatically; standing permissions are periodically reviewed and revoked when no longer needed.

Where supported, prefer Just-in-Time (JIT) or Privileged Access Management (PAM) so administrative rights are activated only briefly. Avoid broad standing privileges for developers, runners, or service accounts.

### Separating management rights from usage rights

Someone managing secrets does not necessarily need to read secret values. An IAM admin can configure policies without needing production deployment rights. A runner admin should not automatically hold permission to modify release code. Separate the following rights where appropriate:

- Managing secrets and secret access policies.
- Reading or using secrets inside jobs.
- Managing workload identities and cloud roles.
- Using cloud roles to deploy.
- Administering runners, runner images, and runner groups.
- Editing workflows or reusable workflows.
- Modifying branch protections, `CODEOWNERS`, and environment policies.

Separating privileges reduces the chance that one principal can both open a permission and exploit it for unauthorized actions. Systems must log who changed policy, who approved, who provisioned access, and which job exercised the permission.

### Rules for secrets and environments

- Secrets must be scoped only to workflows/jobs and environments with clear need.
- A workflow change proposer must not unilaterally grant production secrets to that job.
- Adding or modifying who can read secrets requires owner approval and an audit event.
- Production environments should have protection rules or independent approval gates.
- Only deploy jobs should receive workload identities with deployment privileges; build/test jobs must not inherit production rights.
- Changes to environment or secret policies must be reviewed as privileged changes.

Never treat secret masking in logs as proof that access is controlled. Prevent ineligible principals from receiving secrets in the first place.

## 5. Controlling approval independence

### Approvals must bind to specific identities and content

An approval decision is valid when the system knows who approved and exactly what they approved. Evidence should include:

- Authenticated proposer principal and approver principal.
- Pull request or access request ID, repository, and commit SHA.
- Change contents, especially workflow files, `CODEOWNERS`, branch rules, and permission configs.
- Approve/reject decision, timestamp, and justification.
- Security gates, check results, and applicable policies.
- Authorized environment, artifact digest, or permission scope.
- Principal executing the merge, permission grant, or deployment.

Never treat an "LGTM" comment from the pull request creator as independent review evidence. Nor rely on user-supplied display names or commit emails; use verified actor IDs or principals from the authentication system.

### Automated conflict checks

Approvals can be automatically rejected when the approving principal matches the requester. Illustrative pseudocode:

```text
if request.proposer_id == approval.approver_id:
    deny("Self-approval is not allowed")

if approval.approver_id not in policy.eligible_approvers:
    deny("Approver is not authorized")

if request.resource in approval.approver_conflict_scope:
    require_independent_approver()

if request.scope exceeds policy.max_scope:
    require_security_owner_approval()
```

This is illustrative logic, not a turnkey provider configuration. In real implementations, check linked identities, group memberships, delegated approvers, and automation accounts. One person must not evade rules by submitting requests under a bot account they control.

### Preventing approvers from altering conditions

Approvers must remain independent from both the proposer and the policy change under review. For instance, when requesting elevated production access, an approver must not edit the approver list to add themselves and then approve. When updating `CODEOWNERS`, the existing reviewer team must review changes under preexisting rules.

For foundational policy changes—such as branch protections, administrator lists, workload identity trust policies, or bypass permissions—enforce two-layer control: one proposer and one independent authorized approver, with execution performed through an authorized admin account and logged.

## 6. Handling exceptions and emergency situations

There will not always be enough personnel available for routine workflows. A production incident may demand swift action. Exceptions must be designed upfront rather than creating a shared account or turning off all branch protections.

A controlled break-glass process should include:

- A dedicated emergency account or role, protected by strong authentication and unused in daily operations.
- Minimal privilege scope sufficient to resolve the incident and short activation duration.
- Reason, incident ID, requester, approver, or predefined emergency approval mechanism.
- Immediate alerts to security/operations teams when the privilege is activated.
- Immutable logs of principal, commands or API actions, target resources, and timestamps.
- Post-incident review by an independent party; revoke access, rotate credentials if needed, and record corrective actions.

If genuinely only one on-call person is available, emergency approval may follow pre-approved organizational policy, followed by mandatory independent post-event review within a defined deadline. Never turn this exception into a routine path for self-approval. Every usage requires justification and evidence.

## 7. Applying controls in small teams or distributed organizations

Small teams may lack headcount to staff every role separately. Mitigate risk by:

- Using reviewers from another team or organization-level `CODEOWNERS` for sensitive changes.
- Requiring two people for actions that can elevate privileges or deploy to production.
- Using a policy engine to automatically verify objective criteria while keeping human approval for high-risk decisions.
- Centralizing access provisioning in IAM/PAM so project leads cannot unilaterally add themselves to roles.
- Using temporary, narrowly scoped, auto-expiring permissions.
- Sending audit logs to an independent team or storage system that pipeline operators cannot alter.
- When one person must handle an exception, requiring post-review and privilege revocation under defined procedures.

Automation reduces manual checking overhead, but does not inherently create independence if the proposer can alter policies or inputs to the automation engine. Protect policies, data sources, and automation identities with separate permissions, reviews, and logging.

## 8. Example: workflow change requiring production access

Suppose a maintainer wants to add a new deployment step to a workflow. That step needs to read deployment secrets and call cloud APIs. If the maintainer could edit the workflow, self-approve the pull request, add the secret, and assign the cloud role themselves, a code change could escalate privileges without independent evaluation.

Appropriate control flow:

1. Maintainer opens a pull request describing rationale, target resources, required API permissions, and rollback plan.
2. Pipeline `CODEOWNER` reviews workflow changes; security reviewer evaluates secret, token, and runner usage. The author is excluded from reviewing their own change.
3. Security gates check token permissions, actions/dependencies, triggers, code origin, and whether the job can run from untrusted pull requests.
4. Production environment owner evaluates the access request. IAM/security approver confirms scope and lifetime of the workload identity.
5. Delegated administrator or IAM automation provisions the scoped role to the deploy job. The proposer cannot modify the trust policy to claim that role.
6. Deploy job runs only after artifact digest and provenance are verified, security gates pass, and environment approval is valid.
7. System logs pull request, commit, reviewers, permission decisions, deploy principal, digest, and environment.
8. Once completed, temporary permissions expire or are revoked; standing permissions enter scheduled review.

If the pull request alters the workflow after review, reviews must be refreshed per policy. If the artifact digest changes, release approval must re-apply to the new digest. If required permissions exceed the approved scope, the pipeline must halt for additional approval.

## 9. Audit evidence and monitoring

To prove separation of duties is effective, correlate events using a request ID or correlation ID:

| Event | Recommended fields to store |
|---|---|
| Change proposal | Actor ID, repository, pull request, commit SHA, modified sensitive files, timestamp |
| Review | Approver ID, relationship to proposer, review status, reviewed scope, timestamp |
| Policy change | Requester, approver, applying administrator, before/after configuration, reason |
| Access grant | Receiving principal, approver, resource/scope, role, duration, ticket/request ID |
| Privilege usage | Workload principal, job/run ID, token audience, accessed resource, action |
| Release | Artifact digest, provenance, security gate, approver, environment, deploy principal, and outcome |
| Emergency exception | Incident ID, activator, scope, duration, alert, post-review, and revocation |

Forward audit logs to a centralized system with dedicated write permissions and tamper protections. Those with deployment rights must not be able to delete traces of their own deployments. Monitor for indicators such as:

- One person repeatedly self-approving or getting added to approver lists right before approving.
- Branch protections, `CODEOWNERS`, environment protections, or IAM policies relaxed immediately before a merge/release.
- A principal requesting and receiving sensitive permissions without an independent approver.
- Long-lived tokens or roles granted to runners/jobs that do not require them.
- Bypasses used outside incident windows or without an incident ID.
- Deployed artifacts whose digests differ from approved digests.

Alerts must bind to concrete actions and resources so responders can verify them. Avoid alerting solely by username when more reliable actor IDs, principals, or resource IDs exist.

## 10. Checklist for evaluating separation of duties

- [ ] Pull request authors cannot count as independent reviewers for their own changes.
- [ ] Changes to workflows, build/deploy scripts, `CODEOWNERS`, and branch protections are reviewed under preexisting policies.
- [ ] Proposers cannot modify approver lists or approval criteria for their own requests.
- [ ] Bypass rights are restricted, justified, logged, and post-reviewed.
- [ ] Requests for repository, secret, runner, or cloud permissions have an approver independent from the requester.
- [ ] Policy managers are separated from users exercising sensitive privileges where appropriate.
- [ ] Production and administrative permissions are granted with least-privilege scope, preferring JIT and time limits.
- [ ] Build/test jobs and deploy jobs use distinct execution identities when risk boundaries demand it.
- [ ] Approvals bind to commit SHA, artifact digest, environment, and security gate evidence.
- [ ] Emergency exceptions use dedicated accounts/roles, expirations, alerts, and post-reviews.
- [ ] Audit logs link proposer, approver, granter, execution principal, and actions on target systems.
- [ ] Scheduled access reviews and revocation mechanisms exist when roles, duties, or needs change.

A well-protected repository ensures proposing changes, approving decisions, and granting sensitive permissions remain independently verifiable responsibilities. Only when no single person can rewrite the rules, approve their own exceptions, and expand their own privileges do branch protection, security gates, and deployment processes form a meaningful trust boundary.

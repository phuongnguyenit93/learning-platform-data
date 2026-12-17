# Reviewing Excessive and Residual Permissions After Role Changes

In the **DEVSECOPS_PIPELINE_SECURITY** module, access permissions are typically granted when a person or workload needs to execute a specific task. Over time, duties change, projects end, teams reorganize, pipelines are replaced, and new credentials are created. If old permissions are not revoked, an identity can retain more authority than needed or continue accessing resources it is no longer responsible for.

Excessive and residual permissions pose a direct risk to the CI/CD chain. A maintainer who transferred to another team may retain legacy branch bypass rights; a service account may keep publishing packages after its pipeline was replaced; an old deploy key may still access a repository; or a workload identity with an overly broad trust policy may continue obtaining production credentials from a workflow that is no longer approved. Permission reviews must cover humans, service accounts, integrated apps, and workload identities, while inspecting effective permissions across groups, inherited policies, and active credentials.

## Learning Objectives

After this lesson, learners can:

- Distinguish excessive privilege, stale access, orphaned identities, and unintended inherited permissions.
- Inventory identities, permissions, credentials, resources, and owners across SCM, CI/CD, registries, and deployment environments.
- Design periodic permission review processes and event-driven reviews when users change duties or leave the organization.
- Determine effective permissions instead of inspecting only directly assigned permissions.
- Safely narrow or revoke permissions, verify pipeline impact, and retain audit evidence.
- Track metrics to detect unused permissions, ownerless identities, and inappropriate credentials.

## 1. Why old permissions persist

Access is commonly granted to satisfy an immediate operational need. When provisioning works smoothly while review and revocation lag behind, accumulated permissions grow over time. This is *privilege accumulation*.

Common causes:

- Employees transfer teams or change roles while remaining members of old groups in SCM, cloud IAM, or CI systems.
- Contractors finish engagements while accounts, SSH keys, PATs, or app grants remain active.
- Service accounts created for experimental pipelines are forgotten after replacement pipelines take over.
- Permissions are granted both directly and through nested groups, obscuring total effective privileges from administrators.
- One token carrying read, write, publish, and deploy rights is reused across multiple workflows for convenience.
- An integrated app is granted organization-wide permissions even though it serves only one repository.
- Bypass rights, runner administration rights, or production approval rights are not re-evaluated when duties change.
- Long-lived credentials lack expiration dates or accountable rotation owners.
- Resources migrate to new repositories, projects, or cloud accounts while permissions on legacy locations remain undeleted.

Not every recently unused permission is excessive. A backup signing key or break-glass account may need to be retained under strict controls. Conversely, actively used permissions are not automatically appropriate. Reviews must examine purpose, owner, scope, and necessity rather than relying solely on last-used timestamps.

## 2. Distinguishing types of permission issues

Accurate classification helps choose the right remediation and avoid accidentally revoking legitimate operational access.

| Issue type | Description | Example in CI/CD |
|---|---|---|
| Excessive privilege | Identity holds broader permissions than current tasks require | Test job holds `contents: write`, `packages: write`, or deploy rights despite needing only checkout and test execution. |
| Stale access | Permissions were once valid, but duties or work scope have changed | Maintainer moved to another project yet retains write access to the old repository. |
| Orphaned identity | Account or workload lacks an active, identifiable owner | Service account still publishes images though the creating team was dissolved. |
| Orphaned credential | Token, key, certificate, or grant remains valid after the need ended | Legacy deploy key retains repository read/write access after migrating to a GitHub App. |
| Unintended inherited permission | Permissions arising from groups, org roles, policies, or other trust relationships | User lacks direct admin access yet belongs to a group permitted to bypass branch protection. |
| Duplicate entitlement | Multiple mechanisms grant the same capability, complicating management and revocation | A bot holds a PAT, a deploy key, and an app installation all granting repository write access. |
| Environment-inappropriate permission | Permissions in sensitive environments exceed need or are misused | Staging deploy identity can modify production workloads. |

A single permission can fall into multiple categories simultaneously. For example, a transferred employee's PAT is both an orphaned credential and stale access; if the token holds admin privileges, it is also a high-impact excessive privilege.

## 3. Scope to include in reviews

Reviewing only repository member lists misses many access paths. Inventory permissions across every system involved in fetching code, building, storing artifacts, publishing, and deploying.

| System/scope | Identities and permissions to inspect |
|---|---|
| Identity Provider (IdP) | Users, groups, nested groups, HR status, MFA/SSO, service accounts, and active sessions. |
| SCM and repositories | Owners, maintainers, collaborators, teams, read/write/admin rights, branch/tag protections, bypass actors, CODEOWNERS, and deploy keys. |
| CI/CD | Runner groups, workflow token permissions, reusable workflows, secret access, environment reviewers, approval bypasses, and pipeline admin rights. |
| Integrated apps | GitHub Apps, GitLab integrations, OAuth grants, webhooks, bots, and repository scopes accessible to apps. |
| Registries and artifact stores | Package readers/publishers/admins, version deletion or overwrite rights, namespaces, retention, and service credentials. |
| Cloud and infrastructure | IAM roles, service principals, OIDC trust policies, projects/subscriptions, clusters, namespaces, secret managers, and resource modification rights. |
| Signing and release systems | Rights to request signatures, use keys, create attestations, create releases, and approve promotions. |
| Observability/audit systems | Rights to read logs, modify/delete logs, manage retention, edit alerts, and administer monitoring systems. |

Include both direct and indirect permissions in the inventory. For instance, a user may not be added directly to a repository yet gain access through a team; a workflow may store no cloud keys yet obtain access via OIDC federation; an app installed organization-wide may automatically gain access to new repositories.

## 4. Building an inventory of identities and effective permissions

A useful inventory links each identity to its owner, purpose, resources, actions, grant sources, and credentials. Do not record only role names; record the actual capabilities the role confers.

Fields to include:

| Field | Meaning |
|---|---|
| Identity ID | Stable ID of the user, service account, app, or workload. |
| Identity type | Human, service account, app integration, or workload identity. |
| Owner | Accountable person or team for the identity. |
| Business/technical purpose | Pipeline or task served by the identity. |
| Resource scope | Accessed repository, package, project, environment, cluster, or service. |
| Effective permissions | Actual permitted actions after accounting for direct grants, groups, and inherited policies. |
| Grant source | Role, group, policy, token scope, app permission, or trust relationship conferring access. |
| Credential reference | ID or management location of token/key/certificate; never store raw secret values in inventory. |
| Created / expires | Creation date, expiration date, or review cycle. |
| Last used | Most recent usage timestamp and confirming log source, if available. |
| Approval reference | Ticket, approver, justification, and exception expiration. |
| Review decision | Retain, reduce, revoke, reassign owner, or investigate. |

Illustrative data structure example:

```yaml
identity:
  id: workload:release-publisher
  type: workload
  owner: team-release-engineering
  purpose: Publish verified packages for service-api
  resource_scope:
    - registry: packages/service-api
  effective_permissions:
    - package:write
  grant_source:
    - oidc_trust_policy: release-workflow-main
  credential:
    type: short-lived-federated-token
    secret_value_stored: false
  review:
    last_reviewed: 2026-10-01
    next_review_due: 2027-01-01
    decision: retain
```

This is a conceptual model, not a standard schema for a specific platform. Real data should be pulled from APIs, IdPs, audit logs, and access management systems. Never place tokens, private keys, or secret values into inventory files or tickets.

### Calculating effective permissions

Effective permissions are the union of directly assigned permissions, group memberships, organization roles, cloud roles, inherited policies, and indirect access via apps or workload federation. An audit reading only direct assignments may falsely conclude an identity lacks sensitive permissions.

When calculating effective permissions, inspect:

- Direct and nested group memberships.
- Default roles at the organization, enterprise, project, or cloud account level.
- Admin privileges capable of overriding branch protection or environment policies.
- Lists of actors/apps granted ruleset bypasses.
- Token scopes, repository selections, and integrated app permissions.
- OIDC trust policies and claims a workload can satisfy.
- Access granted through runner groups, environment secrets, and service connections.
- Read/write/delete permissions across registries, cloud resources, and audit systems.

Do not simply sum role names to infer risk level. Map roles to concrete actions and identify the specific resources those actions target.

## 5. Determining required permissions by task

Before deciding to retain or revoke, identify the identity's current duties. A permission should exist only when there is a clear need, owner, and usage condition.

| Task | Typically required permissions | Typically unnecessary permissions |
|---|---|---|
| Build/test pull request | Read relevant repository source; download dependencies; write temporary reports if needed | Source write, package publish, production deploy, review bypass. |
| Code review | Read source, view diffs, submit approvals/comments per role | Package write, artifact signing, production deploy if role excludes releasing. |
| Pull request creation bot | Read source and create branches/PRs in assigned repositories | Bypass branch protection, package publish, deploy. |
| Package publish | Read artifacts/metadata and write packages to permitted namespaces | Source write, registry administration, production deploy. |
| Deploy staging | Read artifact digest and deploy to staging | Modify source, write packages, access production. |
| Deploy production | Read verified artifacts and modify scoped production resources | Source write, full cloud account admin, or overwriting published packages. |
| Repository administration | Manage repository settings per duties | Ownership of all cloud accounts or signing keys if outside responsibility. |
| Audit administration | Read and manage logs within scope | Deleting logs or altering source/pipelines without independent controls. |

This matrix is a reference guide. Some roles may require auxiliary permissions, yet every additional permission must be justified by a concrete operation and resource boundary. Avoid retaining privileges "just in case" when temporary elevation can be granted on demand.

## 6. Reviewing permissions when users change duties

Role changes are mandatory triggers to re-evaluate access. Identity lifecycle events are commonly framed in three stages: Joiner, Mover, and Leaver.

### Joiner: new starters

- Receive role, group, project, and start-date details from trusted HR sources.
- Provision permissions from approved role templates, prioritizing read access first.
- Require separate approval for write, publish, deploy, admin, and bypass permissions.
- Attach owners and expiration dates to temporary or contractor access.
- Verify the user has enabled MFA/SSO and satisfies access conditions.

### Mover: transferring teams or changing responsibilities

This is the most common source of privilege accumulation. Adding new permissions without reviewing old ones leaves a user holding privileges from both roles.

A transfer workflow should:

1. Receive role-change events from IdP/HR or authoritative personnel systems.
2. Recalculate required permissions for the new role and new project.
3. List old permissions, new permissions, and overlapping or conflicting access.
4. Revoke unneeded old permissions, including group memberships, repository access, bypasses, environment approvals, and cloud roles.
5. Inspect tokens, SSH/deploy keys, OAuth grants, app installations, and personal credentials created under the prior role.
6. Grant new permissions after approval; avoid unnecessary overlap windows where a person holds both old and new access.
7. Record decisions and verify effective permissions post-change.

Do not assume changing a team in the IdP automatically removes all access in SCM, registries, and clouds. Verify SCIM sync or automation updated every system, and inspect permissions assigned directly outside groups.

### Leaver: departing employees or ending contracts

- Disable the identity per IdP procedures and revoke login sessions/tokens capable of maintaining access.
- Remove memberships and direct permissions across SCM, CI/CD, registries, cloud, and deployment systems.
- Revoke active PATs, SSH keys, deploy keys, OAuth grants, app tokens, and personal credentials.
- Transfer ownership of repositories, workflows, secrets, packages, and resources to new owners.
- Review credential usage near the departure date and investigate anomalous activity.
- Rotate shared secrets if the departing person could have read them.
- Verify no effective access remains through nested groups, apps, or other workloads.

Disabling a user account does not automatically revoke all previously issued tokens or credentials copied to external systems. Invoke each provider's specific revocation APIs and procedures, then verify via access tests or appropriate audit logs.

## 7. Reviewing non-human identities

Service accounts, app integrations, and workload identities typically outlive individuals and may fall outside HR workflows. Review them against pipeline lifecycles, owners, and actual activity.

For each non-human identity, verify:

- The accountable team or owner still exists and confirms ongoing purpose.
- Which pipelines, repositories, or services still invoke that identity.
- Effective permissions across SCM, package registries, cloud, runners, secret managers, and environments.
- Which tokens/keys/certificates remain valid, their expirations, and storage locations.
- Last used timestamp, source IPs/workloads, and actual operations.
- Whether workflow, ref, repository, audience, and environment are constrained in trust policies.
- Whether a newer replacement identity or duplicate credential exists.

### Service accounts and long-lived tokens

If a service account lacks an owner or its pipeline has retired, never leave credentials valid indefinitely. Before revoking, identify active dependencies; migrate to a new identity if needed; update secret references; test the pipeline; then revoke the old credential and verify it is no longer accepted.

A token lacking usage logs does not automatically prove it is unused. Audit sources may be incomplete, or the token may run infrequently. Combine last-used data, owner input, workflow configuration, and confirmation from dependent systems before revoking.

### Integrated apps and workload identities

Review repository selections, app permissions, OAuth grants, webhooks, and installation identities. Remove access to repositories outside scope; downgrade write/admin permissions to read where sufficient; uninstall ownerless apps.

For OIDC, inspect trust policies and assumable roles. A workflow deleted from a repository can leave behind an overly broad trust rule; a replaced reusable workflow can cause old claims to stop reflecting actual processes. Delete or narrow obsolete trust relationships and verify unintended workloads can no longer assume roles.

## 8. Periodic permission review process

Periodic reviews confirm whether current access remains necessary. Cadence should match resource sensitivity and impact, supplemented by event-driven reviews.

A process can follow these steps:

1. **Define scope:** select organizations, repositories, registries, cloud accounts, environments, and identity types to review.
2. **Collect:** extract memberships, roles, permissions, token metadata, app grants, trust policies, and audit usage from authoritative sources.
3. **Compute effective access:** expand nested groups, inherited policies, and indirect access paths.
4. **Reconcile against duties:** compare permissions against current roles, active pipelines, and owned resources.
5. **Assess risk:** prioritize admin, bypass, source write, publish, production deploy, secret management, and audit-log modification rights.
6. **Request attestation:** send permission lists to accountable owners and reviewers; require explicit decisions for each entitlement.
7. **Execute:** reduce, revoke, reassign ownership, or create time-bounded exceptions.
8. **Verify:** re-query effective permissions, test old credentials, and retain evidence.
9. **Close review cycle:** record completion rate, unconfirmed ownerless permissions, overdue exceptions, and residual risks.

### Cadence by risk tier

| Scope | Reference cadence | Rationale |
|---|---|---|
| Admin, owner, branch/ruleset bypass | Monthly or after every major change | Can disable multiple protective layers. |
| Publish, signing, production deploy, and cloud privileges | Monthly or quarterly depending on criticality | Can replace artifacts or impact running systems. |
| Repository write and CI admin rights | Quarterly | Can alter workflows, source code, and security gates. |
| Standard repository read access | Semi-annually or per org policy | Lower impact, though still risks exposing proprietary source. |
| Service accounts, app integrations, and workload identities | Quarterly and when pipelines change | Prone to being forgotten or retaining unneeded privileges. |
| Contractors and temporary access | At expiration; review at least once per defined short cycle | Assignments and contracts are typically time-bounded. |

These cadences are reference baselines, not universal mandates. Production-releasing repositories, sensitive systems, or regulated environments may require shorter cycles. Role transfers, contract endings, owner changes, pipeline replacements, cloud account changes, or incidents must trigger immediate reviews without waiting for periodic cycles.

## 9. Evaluating unused and anomalous permissions

Last-used is a helpful signal that must be interpreted carefully. A permission might appear unused because a pipeline runs infrequently, a fallback mechanism is used only during incidents, or audit logs are incomplete. Conversely, frequently used permissions can still be overly broad.

Combine multiple signals:

- Last-used timestamp and usage frequency.
- Actual operation types: read, write, delete, publish, deploy, bypass, or admin.
- Accessed resources versus approved scope.
- Originating pipeline, runner, repository, and ref.
- Token lifetime, expiration date, and latest rotation.
- Current owner, group status, and project status.
- Before/after permission changes, grant source, and related tickets.
- Anomalous behavior such as a publish token used from a test workflow or a deploy role requested from an unlisted repository.

Do not automatically revoke solely because a credential is infrequently used. For high-impact rights, confirm owner and dependencies; narrow scope or set an expiration first, then revoke once migrated. However, credentials suspected of exposure or identities no longer authorized to operate must go through incident response immediately rather than waiting for the next review cycle.

## 10. Approvals and evidence for every decision

A review cycle is meaningful only when an accountable person confirms each decision. Simply sending emails or opening tickets does not complete a review if owners never submit decisions.

Standard decisions:

| Decision | When to use | Evidence to retain |
|---|---|---|
| Retain | Access remains necessary and properly scoped | Owner, task, resource, justification, and next review date. |
| Reduce | Granted permissions exceed need | Before/after permissions, narrowing rationale, and verification result. |
| Revoke | Task ended, permission unneeded, or identity invalid | Revoked credential/entitlement, timestamp, and confirmation access is blocked. |
| Reassign | Previous owner no longer responsible, yet resource remains active | Old/new owner, approval, and post-transfer permission check. |
| Exception | Valid temporary need exceeding baseline | Justification, scope, compensating controls, approver, and expiration date. |
| Investigate | Owner, purpose, or behavior cannot be determined | Finding, data source, assignee, and investigation status. |

The permission requester must not be the sole approver of their own access. For admin, bypass, publish, signing, and production deploy permissions, require independent review from the system owner or security team. If no response arrives by the deadline, flag the permission as unconfirmed and escalate to an accountable manager; never treat silence as approval.

### Exceptions must be time-bounded

Exceptions require a start date, expiration date, exact scope, justification, owner, approver, and compensating controls. Systems should alert prior to expiration and verify that access was subsequently narrowed or revoked. Never alter baselines simply to legitimize prolonged excessive privileges.

## 11. Safely narrowing and revoking permissions

Revoking permissions can disrupt releases if pipelines still depend on legacy credentials. Proceed methodically, yet never leave suspected compromised credentials active solely because migration is incomplete.

For routine changes, a safe process includes:

1. Identify all workflows, repositories, runners, and services using the permission/credential.
2. Create a replacement identity or credential with proper scope if the task remains active.
3. Update pipelines and secret references; test in non-production environments.
4. Verify required actions still succeed while out-of-scope actions are denied.
5. Revoke old permissions, keys, or tokens at the issuing source, not just by removing copies from config files.
6. Check post-revocation usage logs and confirm the old credential is no longer valid.
7. Update inventory, owners, and review schedules.

For exposed credentials or hijacked identities, prioritize containment: disable tokens/sessions, revoke grants, block trust relationships or access, and rotate related secrets per incident response. Only afterward restore pipelines with clean, narrowly scoped, audited credentials.

### Do not overlook dependent permissions

When revoking a service account, check scheduled jobs, reusable workflows, webhooks, package publishing, deployment automation, secret managers, and monitoring systems calling it. Transfer ownership of repositories, packages, and resources before deleting an account if those assets must persist. For deletion or admin rights, verify the replacement recipient holds appropriate accountability and permissions.

## 12. Detecting and automating reviews

Collection, reconciliation, and review reminders can be automated, while decisions to retain sensitive permissions require an accountable human or independent policy.

Capabilities to deploy:

- Sync personnel lifecycles via IdP/SCIM to detect joiners, movers, and leavers.
- Use task-based role templates and issue temporary access with TTLs.
- Collect memberships, app grants, deploy keys, token metadata, and IAM roles via APIs.
- Calculate effective permissions, including nested groups and inherited policies.
- Alert on ownerless identities, expiring credentials, overly broad apps, and newly added bypass rights.
- Compare permissions against actual activity and approved baselines.
- Generate periodic access reviews, assign owners, and track decisions to completion.
- Automatically revoke temporary permissions when TTLs expire without approved extensions.
- Ship permission grant/change/revocation logs to an independent audit store.

Do not give the automation system broader rights than all identities it manages without safeguards. Separate inventory read permissions, change proposal permissions, and revocation execution permissions; require approval for actions affecting production or owners/admins. Protect automation configurations, API tokens, and audit logs of the review system itself.

### Permission review flow

```mermaid
flowchart TD
    EVENT["Role change event / review cycle"] --> COLLECT["Collect identities and permissions across systems"]
    COLLECT --> EFFECTIVE["Compute effective permissions and related credentials"]
    EFFECTIVE --> COMPARE["Compare against duties, owner, and baseline"]
    COMPARE --> REVIEW["Owner / reviewer decides"]
    REVIEW -->|Retain| RETAIN["Record justification and next review date"]
    REVIEW -->|Reduce / revoke| CHANGE["Execute permission change"]
    REVIEW -->|Exception| EXCEPTION["Set scope, compensating controls, and expiration"]
    CHANGE --> VERIFY["Re-query permissions and verify access"]
    VERIFY --> AUDIT["Update inventory and audit evidence"]
    RETAIN --> AUDIT
    EXCEPTION --> AUDIT
```

## 13. Review scenarios in CI/CD pipelines

| Scenario | Indicator | Appropriate action |
|---|---|---|
| Maintainer transfers to another team | Still listed as CODEOWNER, reviewer, or branch bypass actor on old repository | Recalculate permissions for new duties; remove unneeded groups, approvals, and bypasses. |
| Contractor finishes engagement | Account locked yet PAT/deploy key remains active | Revoke credentials and grants in every system; check audits after end date. |
| Publish pipeline is replaced | Old service account lacks active workflows yet retains `packages: write` | Verify dependencies, migrate to new workload identity if needed, revoke old account. |
| Repository transfers ownership | Legacy app and deploy key still hold permissions from prior org | Confirm new owner, adjust app installations, and remove privileges where no longer managed. |
| Staging project ends | Deploy role, namespace, and secrets still exist | Preserve required evidence, delete resources per procedure, and revoke staging role/credentials. |
| Bot holds excessive permissions | Version-bump bot holds admin or bypass rights | Downgrade to branch/PR creation permissions; keep branch protection and reviews enforced. |
| Stale OIDC trust policy | Cloud role accepts retired repositories/workflows | Narrow subject/claims or remove trust relationship; verify tokens are no longer accepted. |
| App owner unknown | App holds write access across many repositories while owning team disbanded | Suspend or narrow permissions per impact assessment; assign new owner or uninstall. |

## 14. Metrics to track permission review quality

Metrics help determine whether the process reduces risk or merely generates tickets. Useful indicators:

- Percentage of identities with documented owners and purposes.
- Percentage of sensitive permissions reviewed on time.
- Number of admin, bypass, publish, and production deploy permissions lacking clear owners.
- Number of service accounts, app grants, and workload identities lacking activity or confirmed dependencies.
- Number of credentials lacking expirations or past expiration.
- Number of permissions reduced/revoked post-review and mean time to completion.
- Number of active exceptions, overdue exceptions, and average exception lifespan.
- Number of identities with duplicate entitlements or scopes broader than role templates.
- Number of residual permissions remaining after mover/leaver events and remediation time.
- Number of denied access attempts post-revocation, confirming old credentials no longer work.

Do not optimize metrics by mass-revoking without understanding dependencies. Quality is demonstrated by owner-backed permissions, accurate scopes, time-bounded exceptions, and proof that legacy credentials have lost validity.

## 15. Checklist for reviewing excessive and residual permissions

- [ ] Inventoried human identities, service accounts, app integrations, and workload identities.
- [ ] Every identity has an owner, purpose, resources, expiration, and grant source.
- [ ] Effective permissions account for nested groups, organization roles, inherited policies, and bypass rights.
- [ ] Source read, source write, package publish, and deploy permissions are separated by task.
- [ ] Joiner/mover/leaver events trigger permission updates across IdP, SCM, CI/CD, registries, and cloud.
- [ ] Users changing duties have old permissions removed before unnecessary privileges accumulate.
- [ ] Credentials, deploy keys, PATs, OAuth grants, and app installations are reviewed separately from memberships.
- [ ] Service accounts and workload identities have clear owners, dependencies, scopes, and lifetimes.
- [ ] Admin, bypass, signing, publish, and production deploy permissions undergo independent reviews on shorter cycles.
- [ ] Last-used timestamps are cross-checked with logs, duties, and dependencies; unused rights are not blindly assumed useless.
- [ ] Every exception has justification, owner, approval, compensating controls, and an expiration date.
- [ ] Revoked permissions are verified at the issuing source; old credentials no longer operate.
- [ ] Audits preserve decision-makers, before/after changes, timestamps, and verification results.
- [ ] Review workflows track non-responses and never treat silence as approval.

If an item fails, document the identity, permission, resource, grant source, owner, risk, and remediation deadline. Prioritize permissions capable of modifying source code, bypassing reviews, publishing artifacts, or deploying to production.

## Conclusion

Excessive and residual permissions accumulate when duties change while memberships, tokens, apps, roles, and trust policies are not updated in sync. Effective reviews must cover both humans and workloads, calculate effective permissions across groups and inherited policies, reconcile against current duties, and verify credentials post-revocation. When mover/leaver processes, periodic access reviews, time-bounded exceptions, and auditing operate consistently across SCM, CI/CD, registries, and deployment environments, access rights remain aligned with real tasks and reduce the chance of stale identities becoming entry points into pipelines.

# Reviewing and Removing Excessive Permissions

## Lesson Objectives

In the **Least privilege** chapter, permission review is the process of confirming which capabilities an identity still needs to complete its work. Removing excessive permissions means applying and verifying changes so actual permissions return to the required scope.

Within **Privileged Access Management (PAM)**, review subjects include admin accounts, service accounts, workloads, and paths that obtain permissions on sensitive infrastructure. Resource scope, time, credentials, sessions, and delegation capabilities must all be examined.

After this lesson, you can:

- Distinguish excessive permissions, unused permissions, and permissions lacking enough evidence to decide.
- Evaluate effective permissions rather than viewing only directly assigned role lists.
- Run reviews with owners, evidence, and traceable decisions.
- Choose remediation via revocation, narrowing, or migrating to JIT/JEA.
- Verify permissions decreased on target systems while legitimate tasks still work.

## 1. What Are Excessive Permissions?

**Excessive permissions are capabilities exceeding the subject's accepted need in action, resource, time, or usage condition.**

A permission can be excessive along several dimensions:

| Dimension | Example |
| --- | --- |
| Action | Diagnostic-only user holds IAM edit permissions |
| Resource | Job for app A can read secrets of app B too |
| Environment | Testing-only user holds production admin rights |
| Time | Migration permissions still exist months after release |
| Subject | Person who changed teams stays in old admin group |
| Condition | Unprotected pipeline still receives release role |
| Delegation | Operational role can self-grant general admin rights |

An account with a single role can still have many excessive permissions. Conversely, holding multiple roles does not prove permissions are too broad if each serves a valid need and total privilege is controlled.

The goal is not minimizing role count. The goal is aligning actual capabilities with tasks and accepted risk.

## 2. Distinguishing States Often Lumped Together

| State | Meaning | Handling direction |
| --- | --- | --- |
| Confirmed excessive permission | No longer needed or exceeds required scope | Plan change to remove, narrow, or time-bound |
| Unused observed permission | No usage events within observation window | Check need and data completeness before concluding |
| Unowned permission | No accountable party identified | Find owner, assess risk, and handle per policy |
| Rarely needed permission | Used for long cycles, recovery, or incidents | Consider JIT, activation conditions, and emergency access |
| Needed yet overly broad permission | Legitimate need exists while role or scope exceeds need | Design narrower permission rather than binary keep-or-delete |
| Temporarily exempted permission | Cannot be narrowed immediately for accepted reason | Assign owner, limits, compensating controls, and review deadline |

Absence of usage logs is insufficient to conclude a permission is excessive. Data can be missing because:

- Only certain protocols or actions are collected.
- Logs started after the permission was used.
- Work occurs on cycles longer than the observation window.
- Account has another path to assume roles so events appear under another principal.
- Recovery permissions are only exercised in rare situations.
- System lacks granular logging to distinguish capabilities.

Conversely, a permission having been used does not mean it remains necessary. Usage may belong to an old task or represent out-of-need activity itself.

## 3. Reviews Must Be Grounded in Work Needs

A permission holder should not merely answer "still need admin." Clarify:

1. Which task does the subject perform?
2. On which resources and environments?
3. Which actions are required?
4. What is the frequency and timing of use?
5. Is permanent permission needed or can it be task-granted?
6. Is there a narrower alternative that still completes the work?
7. Who is accountable for confirming need and accepting residual limits?

Example:

> Service account A needs to write processing results to data store A; it does not need to read deployment secrets, manage accounts, or access data store B.

This description provides a basis for evaluation, instead of keeping a generic role because the app "has always run that way."

For emergency permissions, need is not measured solely by login counts. Confirm recovery purpose, activation conditions, owner, and usability when needed.

## 4. Evaluating Effective Permissions and Granting Paths

Reviewing direct-assignment lists is necessary yet insufficient.

```text
Identity under review
        |
        +--> Direct roles or permissions
        |
        +--> Groups, nested groups, and inheritance
        |
        +--> Eligible roles for activation
        |
        +--> Resource policies and trust relationships
        |
        +--> Permissions to manage credentials or other principals
        |
        +--> Ability to edit stronger workloads, code, or policies
                         |
                         v
              Actual capability set to evaluate
```

Each platform has its own evaluation rules. Do not assume effective permissions equal a simple union of all roles.

Key questions:

- Does removing a binding remove capability or does another role still allow it?
- Can the user assume another principal to do the same job?
- Are there standalone credentials bypassing the central identity system?
- Does reading secrets open paths to stronger credentials?
- Can editing pipelines or workloads be leveraged under a privileged identity?
- Who can alter grant conditions themselves?

### Revoking the Wrong Target Can Miss the Goal

For instance, user A holds permissions via a group and via a direct role. Removing the direct role may leave A's capabilities unchanged.

Conversely, editing a shared role definition to fix user A alone can disrupt every subject using that role. Distinguish:

- Removing a permission binding.
- Changing a binding's scope.
- Changing group membership.
- Editing a role definition.
- Deleting a principal or credential.

These changes carry different impact scopes.

## 5. Who Participates and Owns Accountability?

| Role | Primary responsibility |
| --- | --- |
| Task or service owner | Explain needs, dependencies, and operational impact |
| Resource or permission owner | Confirm appropriate access scope |
| Manager or sponsor | Confirm work relationship, position, and duration |
| IAM/PAM or platform team | Analyze effective permissions, grant and revocation mechanics |
| Change implementer | Apply exact accepted changes |
| Outcome verifier | Test actual permissions and legitimate tasks |
| Security or response team | Engage upon abuse indicators, leaked credentials, or high risk |

One person may wear multiple hats depending on organization size. For sensitive permissions, apply appropriate independent review.

Do not let anyone bulk-approve solely from role names. Need confirmers require context, while technical analysis must explain what the role actually allows.

## 6. Preparing an Evidence-Backed Review Cycle

### 6.1. Define Scope and Data Snapshot

Specify:

- Covered systems, environments, and identity types.
- Timestamp of the entitlement snapshot.
- Usage observation sources and time range.
- Actions or access paths lacking telemetry.
- Accountable owners and review deadline.

In fast-changing environments, findings can go stale if roles or resources change between analysis and remediation. Detect drift and re-verify affected changes.

### 6.2. Collect Minimum Required Information

| Evidence group | Contents |
| --- | --- |
| Identity | Subject type, status, owner, sponsor |
| Grants | Roles, groups, scope, conditions, duration, and grant source |
| Work | Tasks, resources, schedules, change windows, or recovery scenarios |
| Usage | Actions, resources, sessions, results, audit sources |
| Credentials | Type, lifecycle, distribution path, dependents |
| Changes | History of transfers, role creations, scope expansions, or exceptions |
| Revocation | Ability to block new grants, handle existing credentials and sessions |

Do not include passwords, tokens, or private keys in review records. Credential info should use reference IDs and relevant lifecycle metadata.

### 6.3. Mark Conclusion Confidence

Distinguish:

- Clear need and evidence.
- Signs of excess requiring owner confirmation.
- Insufficient usage data.
- Unclear dependencies.
- High risk needing urgent incident handling.

This classification prevents turning missing information into false certainty.

## 7. Which Permissions to Prioritize First?

Prioritize by combining potential impact, abuse paths, and lack of controls.

Groups typically needing early review:

- Permissions managing IAM, granting roles, or altering trust relationships.
- Broad admin rights in production.
- Reading shared secrets or managing other principals' credentials.
- Modifying audits, backups, or recovery mechanisms.
- Unowned accounts or accounts of departed personnel.
- Shared long-lived credentials.
- Release roles assumable by untrusted workloads.
- Temporary permissions past accepted conditions or durations.

This is an analysis prioritization guide, not a rule to blindly delete everything in these categories.

If abuse indicators appear, do not wait for a periodic review cycle. Escalate to incident response, preserve evidence, and contain impact per urgency.

## 8. Choosing Decisions: Beyond Keep or Delete

| Decision | When suitable | What to verify |
| --- | --- | --- |
| Keep with justification | Matches need with proper bounds | Owner, scope, and next review date |
| Revoke | No longer needed or subject ineligible | Dependencies, other grant paths, and active sessions |
| Narrow actions | Task exists while role allows more than needed | Legitimate tasks still succeed |
| Narrow resources | Applies to too many environments or objects | Source, target, and dependent resources checked |
| Reduce duration | Needed only for a task or interval | Grant, expiration, revocation, and session mechanics |
| Move to JIT/JEA | Need can be served via task-based grants | Activation conditions and protection of control boundaries |
| Separate identities | One principal serves multiple purposes or subjects | Credential migration, audit, and accountability |
| Time-bounded exception | Cannot narrow immediately for valid reason | Compensating controls, owner, deadline, and renewal decision |

### JIT Does Not Erase All Broad-Permission Risks

If an account can always self-activate a broad admin role, role expiration may not sufficiently constrain usage.

Examine eligibility to activate, approval conditions, and permissions that can be created while the role is active.

### JEA Needs Substantive Limits

A narrow task tool allowing arbitrary edits to code, targets, or execution arguments can still grant broad privileges. Migrating permissions to such a tool is not effective narrowing.

## 9. End-to-End Example: A Pipeline's Excessive Permissions

A pipeline for application A holds a role with capabilities to:

- Update service A in production.
- Modify resources of other applications.
- Read many secrets unrelated to deploying A.
- Manage several IAM bindings.
- Change audit configurations.

The owner confirms the pipeline only needs to release application A. Usage data shows recent runs focused on deploying A, though it must not be used as sole basis.

### Analysis

| Capability | Confirmed need | Handling direction |
| --- | --- | --- |
| Update service A | Needed for release | Keep with matching scope and conditions |
| Modify other apps | Not part of task | Remove from pipeline A's permissions |
| Read unrelated secrets | Not part of task | Narrow secret-retrieval paths and target rights |
| Manage IAM bindings | Unneeded for normal releases | Remove or move to separate task if valid need exists |
| Change audit | Not part of task | Remove from release role |

Before editing, check whether other workloads use the role. If so, avoid changing a shared role in ways that break others' legitimate tasks.

One approach is creating or adopting a narrow permission set for pipeline A, moving the exact binding, verifying operation, then revoking the old broad binding.

### Illustrative Decision Record

This is a **review record description, not a specific tool configuration**:

```yaml
review_item:
  id: review-example-028
  subject: application-a-release
  owner: application-a-operations
  target_scope: production/application-a

evidence:
  business_need: release-application-a
  entitlement_snapshot: snapshot-example-12
  usage_reference: audit-query-example-19
  coverage_gaps:
    - rare-recovery-workflow-requires-separate-confirmation

decision:
  outcome: reduce-scope-and-capabilities
  replacement: application-a-release-limited
  old_grant: shared-production-admin-binding
  accepted_by: resource-owner-example

completion:
  target_permission_check: required
  valid_release_check: required
  old_access_paths: reviewed
  session_and_credential_handling: required
```

Records should reference protected evidence rather than copying credentials or full sensitive data into decisions.

## 10. Controlled Revocation

A permission change needs a concrete target, for example:

> Pipeline A can no longer administer resources outside app A, nor manage IAM or audits from its release role.

From there, build the plan:

1. Identify exact bindings, roles, groups, or policies to alter.
2. Check dependents and blast radius.
3. Prepare replacement permissions if legitimate tasks remain.
4. Define timing, implementer, and verification steps.
5. Apply changes through controlled workflows.
6. Handle credentials or sessions still carrying old permissions per platform mechanics.
7. Verify capabilities to retain and capabilities to remove.
8. Log outcomes, exceptions, and remaining tasks.

### Rollback Plans Must Not Reopen Broad Access Indefinitely

If an error occurs due to a genuinely needed missing permission, identify the missing action and resource to add appropriately.

When reverting old permissions to maintain service, record reason, scope, duration, and follow-up actions. If every error permanently restores system-wide admin, reviews yield no lasting reduction.

### Do Not Change Shared Configs Without Understanding Impact

Modifying a shared role, group, or policy can affect many subjects. Check who uses it and whether they share identical needs.

Narrowing a specific binding or splitting tasks may be better than altering a shared definition for everyone.

## 11. Credentials, Sessions, and Post-Revocation Derived Permissions

Distinguish four layers:

```text
Granted permissions / eligibility conditions
                  |
                  v
Issued or retrieved credentials
                  |
                  v
Active sessions / connections
                  |
                  v
Previously created permissions, credentials, or configs
```

Handling the first layer does not ensure subsequent layers have lost validity.

For example:

- Removing group membership may not immediately invalidate an issued token.
- Blocking vault secret retrieval does not revoke already-copied credentials.
- Changing a password may not close current sessions.
- Revoking an initial role does not delete principals or keys created using that role.
- Disabling a source identity may not handle all sessions on target systems.

Exact behavior depends on platform and authentication mechanisms. Plans must specify blocking new grants, handling existing grants, and confirming outcomes.

For suspected leaked credentials, beyond reducing permissions, conduct incident response, rotation, or proper revocation. Never treat review as a substitute for investigating effects already caused.

## 12. When Is Remediation Considered Complete?

A "revoked" decision in a record does not prove permissions are gone at target systems.

Confirm three areas:

| Confirmation area | Question |
| --- | --- |
| Change applied | Were the exact bindings, roles, groups, or policies updated? |
| Effective capability | Does the subject retain other paths to perform the removed action? |
| Legitimate work | Do retained tasks operate properly under new permissions? |

Example for pipeline A:

- Releasing A via approved workflow still works.
- No longer holds rights to modify resource B per design goal.
- No longer holds rights to manage IAM or audits from release identity.
- No legacy credentials or sessions continue granting broad out-of-policy access.
- Audit sources suffice to substantiate these conclusions.

Verification methods must fit the system and impact level. No need to run destructive actions in production to prove they are forbidden; use policy evaluation tools or appropriate test environments if supported.

If telemetry gaps remain or permissions are awaiting platform expiration, record that status. Do not close review items merely because a policy update command returned success.

## 13. Managing Exceptions and Rare Needs

An exception should specify:

- Permissions and scope not yet narrowed.
- Specific business need or technical constraint.
- Accountable owner.
- Residual risk and authorized acceptance decision.
- Compensating controls.
- Expiration and re-review conditions.
- Work needed to retire the exception.

Compensating controls can include shorter access windows, alerts, context limits, monitoring, or dedicated task procedures. They must not be described as having removed excessive permissions while broad access still exists.

For recovery and rare work, keep a controlled activation path rather than permanent privileges. Confirm that path works in the scenarios it was built for.

Do not set generic log retention or "delete if unused for N days" rules across all systems. Thresholds must reflect work cycles, risk levels, and applicable requirements.

## 14. Evidence and Tracking Metrics

### Evidence of a Review Item

Should connect:

1. Permission state prior to change.
2. Confirmed need and usage data sources.
3. Observation limits or unclear dependencies.
4. Decision-maker, rationale, and timestamp.
5. Applied change.
6. Verification result at target.
7. Exceptions or remaining tasks.

Protect evidence against unauthorized edits or deletion while restricting viewers, since it can reveal permission structures and sensitive resources.

### Metrics Should Not Count "Approved" Clicks Alone

Useful metrics may include:

- Percentage of in-scope subjects reviewed with sufficient evidence.
- Findings decided yet unapplied.
- Findings applied yet unverified.
- Overdue exceptions.
- Time from confirming excess to remediation and verification.
- Re-emerged broad permission paths after remediation.

Define consistent measurement units. Mixing counts of roles, bindings, capabilities, and identities can distort ratios.

For example, in a cycle with **12 confirmed findings needing reduction**:

- 5 findings revoked and verified.
- 4 findings narrowed or moved to task-based mechanisms, verified.
- 3 findings remain exempted or pending.

The verified remediation rate of that set is **9/12 = 75%**. Do not count the three exceptions as eliminated excessive permissions just because someone approved them.

This rate does not measure overall risk reduction: one organization-wide admin finding can outweigh many small-scope findings.

## 15. Sustaining Results After Review Cycles

Permissions can creep back when:

- Users change roles while keeping old permissions.
- New pipelines or apps reuse existing overly broad roles.
- Incidents leave temporary permissions unrevoked.
- Labels, groups, or parent scopes change.
- Shared roles gain new capabilities.
- New resources automatically fall under wildcards or inheritance.

Therefore, beyond scheduled reviews, run event-driven reviews for role transfers, project completions, ownership changes, role updates, or trust-relationship edits.

Data gathering, drift detection, and follow-up reminders can be automated. Automated decisions require clear, approved rules; never turn contextless "last used" fields into bulk permission-deletion engines.

## 16. Self-Assessment Scenario

An organization plans to revoke every permission lacking usage logs within an observation window. The list includes:

- Old production permissions of someone who switched teams.
- Emergency recovery permissions unused during that interval.
- Role of a job running on cycles longer than the observation window.
- A role unused directly while the subject can assume another role.
- Credentials fetched earlier from vault that remain valid at targets.

### Analysis

**Team switcher:** confirm current need; old permissions may be excessive yet still require proper handling of bindings, credentials, and sessions.

**Recovery permissions:** lack of usage does not prove lack of need; evaluate emergency path, owner, and activation conditions.

**Long-cycle job:** observation window is unrepresentative; examine job schedule and supplementary evidence.

**Path to assume another role:** cannot rely purely on direct-role stats; analyze trust relationships and target principals.

**Retrieved credentials:** revoking vault access does not revoke credential validity at targets.

### Handling Direction

Group by confidence and risk, confirm needs with owners, and decide to keep, narrow, move to task-based access, or revoke. Every change needs verification results and explicit exceptions.

High-quality review outcomes explain why permissions were kept or changed, rather than relying on a single data field.

## 17. Key Takeaways

- Excessive permissions exceed need in action, resource, time, or condition; they are not synonymous with every unobserved permission.
- Reviews must combine tasks, effective permissions, usage evidence, and observation limits.
- Account for inheritance, groups, role eligibility, and indirect privileges.
- Actions include revocation, narrowing, identity separation, or migrating to JIT/JEA—not solely keep or delete.
- Credentials and sessions have separate lifecycles. A revocation decision is incomplete if permissions remain usable at targets.
- Consider a finding closed only when **changes are applied, actual permissions align, and legitimate tasks are verified**.

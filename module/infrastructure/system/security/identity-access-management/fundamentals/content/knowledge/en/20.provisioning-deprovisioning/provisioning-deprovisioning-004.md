# Manual provisioning

## 1. What is manual provisioning?

**Manual provisioning** is when an authorized person directly performs identity or access provisioning operations based on a verified request.

Operations can take place in an admin portal, command-line tool, or management API. The defining characteristic is that a human remains responsible for selecting targets, interpreting requests, making decisions, or executing steps for each provisioning run.

Example:

~~~text
An administrator receives a request to add a collaborator to the reporting portal.
The administrator verifies identity and approvals.
The administrator creates an application account if needed.
The administrator adds tenant membership and assigns approved permissions.
A verifier confirms effective access and closes the request.
~~~

Manual provisioning can still use software to generate IDs, validate data, write audit logs, or assist with certain steps. Manualness is defined by how the operational workflow runs, not by whether a computer is used.

In IAM, manual provisioning must connect with authentication, directories, memberships, groups, RBAC/ABAC, SSO, and the revocation lifecycle. Creating an account is only part of the work; the required outcome is **the right subject holding the right permissions, in the right scope and timeframe**.

After this lesson, learners can:

- Distinguish account creation from permission assignment and credential preparation.
- Identify the requester, beneficiary, approver, and executor.
- Write a provisioning request with clear enough scope to execute.
- Execute a runbook with pre-checks, state readbacks, and error handling.
- Control post-approval changes to requests.
- Prepare expirations, reviews, and revocation after granting access.

## 2. What objects are provisioned?

A "create user" request can encompass several distinct objects:

| Object | Example | Question to answer |
| --- | --- | --- |
| Directory account | Internal account `U-81` | Does it already exist, and does it belong to the right person? |
| Application account | Local profile in the reporting portal | Is separate creation needed, or does the app use SSO linking? |
| Tenant membership | U-81 joins T-A | What are the membership state and scope? |
| Role or grant | `REPORT_VIEWER` | Which actions and resources are actually included? |
| Group membership | Group used by policy to grant access | What inherited permissions does the group carry? |
| Usage license/entitlement | Access to a product feature | Is it genuinely needed and within scope? |
| Credential or login link | Permitted sign-in method | Who sets it up, hands it over, and verifies it? |
| Access duration | Grant expires at a specific timestamp | Which mechanism enforces or tracks revocation? |

Having a directory account does not automatically mean having membership in every tenant. Having a license also does not prove a user may read all data.

Conversely, adding someone to a group can grant many permissions via inheritance. A seemingly simple admin action can impact multiple applications.

Therefore, requests must describe the **desired target state**, not just the name of a button to click.

## 3. An end-to-end scenario

This lesson uses a hypothetical organization needing to grant a collaborator access for 14 days. The rules below are the example's policy, not universal duration requirements for every enterprise.

~~~text
Beneficiary:
    Verified directory user U-81.
    Login identity linked via configured IdP.

Target application:
    reports-portal

Tenant:
    T-A

Desired state:
    Application account exists if required by the system.
    Valid membership in T-A.
    REPORT_VIEWER for R-100 and R-101 only.

Out of scope for this request:
    Exporting data.
    Editing reports.
    Inviting members.
    Tenant administration.

Duration:
    From 2026-11-27 08:00 +07:00
    Until before 2026-12-11 08:00 +07:00

Need owner:
    Sponsor U-10

Approval:
    Person with authority over the application and resource scope.

Execution:
    Administrator authorized to grant that exact type of access.
~~~

Dates and times serve only this learning scenario.

If the application only supports `REPORT_VIEWER` tenant-wide without restricting to two reports, the target state cannot be satisfied by that role. The administrator must clarify or change the plan through the proper workflow; do not grant tenant-wide access and mark it "done."

Similarly, if adding someone to a group also allows exporting data, that group does not match the stated request even if the group name contains "viewer."

## 4. Responsibilities and scope of authority

### 4.1. Roles in the process

| Role | Responsibility in the example |
| --- | --- |
| Requester | Submits the need and necessary locating details |
| Beneficiary | Account receiving access |
| Sponsor | Confirms reason, duration, and tracks when need changes |
| Approver | Permits a specific change within their managed scope |
| Executor | Applies the change using appropriate administrative access |
| Verifier | Compares actual state against the approved request |
| Account/resource owner | Accountable for maintaining or terminating access per policy |

One person may hold multiple roles if policy permits and risk is acceptable. For sensitive access, organizations may require separating approvers and executors.

NIST SP 800-53 Rev. 5, control AC-2, covers defining account types, account managers, authorized access, approvals, and lifecycle management per organizational policy. It serves as a reference framework for designing clear accountability. [Source: NIST SP 800-53 Rev. 5 — AC-2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf).

### 4.2. Job titles do not automatically determine all approval authority

A team lead may confirm a business need without necessarily being authorized to approve platform-wide admin rights or another tenant's data.

Separate:

~~~text
This person has a valid need.
This person is eligible to receive the specific permission.
The approver has authority over that permission/scope.
The executor is permitted to assign that permission/scope.
~~~

All four conditions may require policy checks.

Someone permitted to create accounts is also not implicitly permitted to assign privileged roles. For instance, Microsoft Entra documentation distinguishes permissions needed to create users, invite guests, and assign administrative roles. [Source: Microsoft — Create, invite, and delete users](https://learn.microsoft.com/en-us/entra/fundamentals/how-to-create-delete-users).

### 4.3. Controlling self-elevation

In sensitive hypothetical scenarios, organizations require the approver to be neither the beneficiary nor the executor.

This rule must be enforced in the workflow, not just written at the top of a runbook. If an admin portal allows editing the approver to be the acting executor after approval, separation of duties exists only on paper.

Emergency mechanisms, if present, require separate scope and audit trails. Do not use the word "urgent" to turn a routine request into permission to bypass all controls.

## 5. An actionable provisioning request

### 5.1. Identifying the right person and environment

A request should specify:

~~~text
Request ID and revision.
Requester.
Beneficiary via stable identifier.
Identity verification source/sponsor.
Target application and environment.
Tenant or administrative scope.
Role/group/permission to grant.
Resource scope.
Start and end timestamps.
Business justification.
Approver and approval scope.
Person accountable for review/revocation.
~~~

Do not merely write "grant same as Binh" or "give system access like everyone else." Two people with the same title may hold different permissions due to tasks, tenants, or historical exceptions.

### 5.2. Illustrative ticket template

~~~yaml
requestId: REQ-204
revision: 3
environment: production
targetApplication: reports-portal

beneficiary:
  directoryUserId: U-81
  identityReference: verified-idp-link-81

scope:
  tenantId: T-A
  roleId: REPORT_VIEWER
  resourceIds:
    - R-100
    - R-101
  roleCatalogRevision: reports-policy-7

validFrom: "2026-11-27T08:00:00+07:00"
validUntil: "2026-12-11T08:00:00+07:00"

businessReason: "Reconcile reports during confirmed collaboration phase"
sponsorId: U-10
approverId: U-20
reviewOwnerId: U-10

acceptance:
  - "Can read R-100 and R-101 within duration"
  - "Cannot export or edit data"
  - "Cannot access tenant T-B"
~~~

This schema is defined by the lesson itself, not a standard ticket format. Tickets must not contain passwords, activation tokens, or MFA secrets.

`roleCatalogRevision` identifies the role definition in effect at approval time. If the role's permissions change while the ticket awaits execution, review the impact before applying.

### 5.3. Approvals must bind to specific content

An approval for revision 3 does not carry over to revision 4 that adds export rights.

Content requiring binding includes:

~~~text
Beneficiary.
System/environment.
Tenant.
Role or grant.
Resources.
Duration.
Relevant policy/permission version.
~~~

Systems can use versioned snapshots or equivalent binding mechanisms. An "approved" line lacking clear targets and scope is insufficient to know what changes were authorized.

If a request changes after approval, re-evaluate through the workflow. Do not edit a ticket afterward to match granted access and treat it as prior approval evidence.

## 6. Checks before acting

### 6.1. Confirming current state

Before creating anything new, know:

1. Does the directory account exist and remain suitable?
2. Does the application account already exist?
3. Are identity links accurate?
4. What is the current tenant membership?
5. Which relevant permissions does the user already hold?
6. What permissions does the intended role/group actually confer?
7. Are there conflicting-duty constraints or account limits?
8. Are the request and approval still valid?

Look up accounts using appropriate stable source/ID identifiers. Emails and display names can assist search but are not sufficient on their own to conclude two accounts are the same person.

If near-matching accounts or conflicting mappings exist, pause provisioning steps dependent on that conclusion to resolve them. Creating extra accounts for speed can fragment permissions and hinder revocation.

### 6.2. Verifying executor authority

Administrators must use an authorized administrative identity in the correct application, environment, and tenant.

Do not use shared admin accounts if individual attribution is required. Do not borrow the beneficiary's credentials to complete actions.

Admin sessions may require recent authentication or MFA per policy. Being able to log into a console does not prove the person is allowed to assign every visible role.

### 6.3. Knowing exactly what the tool will change

Before clicking save or running an admin command, verify:

~~~text
Am I operating on production or a test environment?
Is the target tenant correct?
Does the change add one grant or replace the entire list?
What inherited permissions does the selected group hold?
Does the tool immediately send invitations or notifications?
Is the expiration enforced or merely a note?
Does any step activate the account before conditions are met?
~~~

A "save groups" form may replace the entire group set instead of adding just one. Do not infer semantics from button labels if documentation or previews indicate otherwise.

## 7. Manual provisioning runbook

### 7.1. Overall flow

~~~mermaid
flowchart TD
    A[Receive scoped request] --> B[Verify identity and current state]
    B --> C[Approve exact content and authority]
    C --> D[Execute authorized changes]
    D --> E[Read back state at target system]
    E --> F[Complete activation conditions and handover]
    F --> G[Verify effective permissions and limits]
    G --> H[Record evidence, owner, and revocation deadline]
    H --> I[Close request per acceptance criteria]
~~~

If a step fails, status must reflect what was done and what remains undone. Do not jump straight to "completed" simply because an account appeared in a list.

### 7.2. Execution steps

| Step | Action in the example | Evidence to retain |
| --- | --- | --- |
| 1 | Open ticket at exact approved revision | Request ID, revision, approver |
| 2 | Confirm account U-81 and target application | Related source ID and target ID |
| 3 | Create app account if genuinely absent | System-assigned account ID |
| 4 | Set up SSO link or allowed login method | Link reference, no secrets stored |
| 5 | Add T-A membership per policy | Membership ID/status |
| 6 | Grant role/scope R-100, R-101 | Role, resource scope, duration |
| 7 | Apply required access conditions | Appropriate policy status |
| 8 | Read back target data | Actual stored state |
| 9 | Hand over activation flow to the right person | Delivery record without secrets |
| 10 | Verify effective permissions and limits | Check outcomes per acceptance criteria |
| 11 | Record owner and termination method | Owner, duration, revocation mechanism |
| 12 | Close ticket when criteria met | Result and any outstanding items |

Exact ordering depends on the target system. For example, an IdP may require a user to exist before assigning an application; another app creates the account on first login.

If a `PENDING_ACTIVATION` state exists, distinguish completion of preparation from the user being allowed to use it. Do not activate earlier than `validFrom` if the permission state requires waiting until that timestamp.

### 7.3. Record work state and account state separately

Request states might include:

~~~text
SUBMITTED
APPROVED
APPLYING
WAITING_ACTIVATION
VERIFYING
COMPLETED
NEEDS_REVIEW
CANCELLED
~~~

Accounts may carry different states such as `PENDING`, `ACTIVE`, or `SUSPENDED`.

An `APPROVED` ticket does not mean the account is active. An active account also does not prove the ticket met acceptance criteria. Both state types serve distinct purposes.

## 8. Least privilege and checking effective access

OWASP recommends least privilege, deny by default, and proper authorization checks for access requests. In provisioning, this supports explicitly describing allowed permissions instead of granting broad roles by default. [Source: OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

For example REQ-204, cross-check both direct and inherited permissions:

~~~text
Direct roles.
Group memberships.
Nested groups if supported by the system.
Grants at tenant or application level.
Ownership or sharing relationships.
ABAC rules that may expand/restrict access.
~~~

"Only adding viewer" can still give the user export rights if they belong to another group. What must be verified is effective access under policy, not just the list of actions just taken.

Do not arbitrarily delete pre-existing out-of-scope permissions just to force results to match a ticket. If excess or conflicting permissions are found, identify their source, owner, and appropriate resolution workflow.

Copying all permissions from a colleague easily carries over temporary grants or obsolete exceptions. If permission templates are used, templates must be governed and have clear semantics.

## 9. Preparing login and handing over to the right person

### 9.1. Prefer the designed authentication flow

If the application uses SSO and the user already has an appropriate identity at the IdP, provisioning may need only the account/mapping and app permissions. No need to create local passwords if architecture does not require them.

If new credentials must be set up, use the authentication system's flow and corresponding policy:

~~~text
Identify the right recipient.
Issue an allowed invitation or activation method.
Recipient completes required verification and setup steps.
Apply MFA requirements or access conditions.
Record activation outcome per contract.
~~~

Having an activation link does not mean the recipient's identity has been verified to every assurance level. The flow must fit the trust level required by the application.

### 9.2. Do not put secrets in tickets or routine evidence

Tickets may be read by many people, emailed, or retained long-term. They should not contain:

- Initial or current passwords.
- Usable activation or reset tokens.
- MFA seeds or recovery codes.
- Access tokens, refresh tokens, or API secrets.
- Screenshots showing any of the above.

If a system requires a temporary password, use authorized generation and delivery mechanisms, enforcing usage/change conditions actually supported by policy. Do not set one shared password for an entire onboarding cohort for memorability.

Do not ask users to send passwords back to prove they received the account.

### 9.3. Setting or resetting passwords

If handover design uses reset tokens, OWASP advises that reset tokens be securely generated, securely stored, single-use, and expire after an appropriate interval. [Source: OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Know which account the token binds to, which endpoint accepts it, and the state after consumption. Resending notifications must not lead administrators to accidentally route credentials to an unverified alternate email.

Changing recipients, adding login methods, or recovering accounts are sensitive identity changes. Do not perform them simply because someone replied to a ticket email thread.

### 9.4. Handover differs from permission verification

A sent notification email does not prove the user completed activation. Successful activation also does not prove roles and resource scope are right.

If activation conditions are not yet met, use an appropriate waiting state. Record who holds the next step and when to review again; never close a request complete on a condition that has not yet occurred.

## 10. Java guard for content-bound approval

### 10.1. Purpose of the helper

An admin portal can assist manual provisioning by preventing stale approvals from being used for modified plans.

The following Java 17 example checks:

~~~text
Execution content matches approved snapshot.
Approval has not expired.
Grant has not exceeded its business timeframe.
Role catalog still matches the approved revision.
Approver is neither beneficiary nor executor
per the separation-of-duties rule of the illustrative scenario.
~~~

`StoredApproval` must be read from an authoritative approval store. Never construct it from client-supplied JSON saying `"approved=true"`.

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

final class ManualProvisioningGuard {
    record AccessPlan(
        UUID requestId,
        long revision,
        UUID beneficiaryId,
        String applicationId,
        String environment,
        String tenantId,
        String roleId,
        Set<String> resourceIds,
        Instant validFrom,
        Instant validUntil,
        String roleCatalogRevision
    ) {
        AccessPlan {
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(beneficiaryId);
            Objects.requireNonNull(applicationId);
            Objects.requireNonNull(environment);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(roleId);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(validUntil);
            Objects.requireNonNull(roleCatalogRevision);
            resourceIds = Set.copyOf(resourceIds);

            if (revision < 1 || !validUntil.isAfter(validFrom)) {
                throw new IllegalArgumentException(
                    "Invalid access plan"
                );
            }
        }
    }

    record StoredApproval(
        UUID approverId,
        AccessPlan approvedSnapshot,
        Instant expiresAt
    ) {
        StoredApproval {
            Objects.requireNonNull(approverId);
            Objects.requireNonNull(approvedSnapshot);
            Objects.requireNonNull(expiresAt);
        }
    }

    static void assertPlanApproved(
        AccessPlan currentPlan,
        StoredApproval approval,
        UUID executorId,
        String currentRoleCatalogRevision,
        Instant now
    ) {
        Objects.requireNonNull(currentPlan);
        Objects.requireNonNull(approval);
        Objects.requireNonNull(executorId);
        Objects.requireNonNull(currentRoleCatalogRevision);
        Objects.requireNonNull(now);

        if (!currentPlan.equals(approval.approvedSnapshot())) {
            throw new IllegalStateException(
                "Plan differs from approved snapshot"
            );
        }

        if (!now.isBefore(approval.expiresAt())
                || !now.isBefore(currentPlan.validUntil())) {
            throw new IllegalStateException(
                "Approval or access interval has expired"
            );
        }

        if (!currentPlan.roleCatalogRevision()
                .equals(currentRoleCatalogRevision)) {
            throw new IllegalStateException(
                "Role catalog requires review"
            );
        }

        if (approval.approverId()
                    .equals(currentPlan.beneficiaryId())
                || approval.approverId().equals(executorId)) {
            throw new IllegalStateException(
                "Separation-of-duties rule violated"
            );
        }
    }
}
~~~

### 10.2. Limits to understand accurately

The helper does not authenticate the executor, verify full approver authority, or provision permissions in the target system. Those checks belong to the respective workflow and policies.

`currentRoleCatalogRevision` must be fetched server-side from trusted current configuration/permissions, not accepted as an arbitrary client string treated as proof.

The helper allows checking a plan with a future `validFrom` to support procedural preparation. It does not permit turning on permissions before the start time. Activation points and grant-enforcing backends must still honor `validFrom`.

If a role catalog change does not affect the permission under review, an organization may apply different evaluation rules. The example chooses to require re-review when the revision changes to illustrate controlling permission semantics.

Records and equality checks only prevent one class of mistakes. They do not replace verifying effective access after manual operations.

## 11. Reading back state and verifying outcomes

### 11.1. Distinguishing three types of evidence

| Evidence | What does it prove? | What does it NOT yet prove? |
| --- | --- | --- |
| Approved ticket | A change is authorized within recorded scope | The change has been applied |
| Console reports saved successfully | The tool accepted or performed an action per its semantics | Every enforcement point holds the right permissions |
| Readback and effective access check | Observed state matches acceptance at check time | No need to monitor future changes |

Do not substitute a screenshot of a "success" toast for verifying the actual account, tenant, role, and duration.

### 11.2. Reading back via stable identifiers

After a WRITE, look up the exact affected account/grant/membership again:

~~~text
Target account ID.
Target application.
Tenant ID.
Membership state.
Role/group/grant ID.
Resource scope.
validFrom and validUntil.
Origin or request that created the change if supported by the system.
~~~

Prefer system-issued IDs and state fields over display names alone. Matching names do not confirm the right person was modified.

With asynchronous synchronization, distinguish persisted state, propagating state, and actually effective state. Never equate "queued" with completed provisioning.

### 11.3. Verify both permitted actions and boundaries

For REQ-204:

~~~text
Positive:
    Can read R-100, R-101 when conditions are met and within duration.

Negative:
    Cannot edit.
    Cannot export.
    Cannot access tenant T-B.
    Does not receive unrequested administrative roles.
~~~

You can use permission evaluators, test resources, or authorized verification workflows. Do not export real customer data or borrow the beneficiary's password solely to test a forbidden permission.

If the user holds export rights from another grant, do not mark the negative test as passed. Route the conflict to review and trace the grant origin; never silently delete out-of-scope permissions to make test results look clean.

### 11.4. Request closure conditions

In the illustrative process, `COMPLETED` requires:

1. Exact beneficiary, application, environment, and tenant.
2. Actual changes match approved content.
3. Necessary activation conditions are complete.
4. Effective access and boundary checks pass acceptance.
5. Owner, duration, and termination method are established.
6. Evidence contains no secrets and no unresolved errors remain.

If an organization splits preparation and activation into two requests, each request can have its own completion gate. Record clearly which outcome was accepted, avoiding a single "done" label for all phases.

## 12. Partial failures, unknown states, and remediation

### 12.1. Account created successfully, but permission assignment fails

Example:

~~~text
Application account created.
T-A membership not yet added due to error.
Invitation not yet sent.
~~~

Record the created account ID and incomplete portion. If policy permits a pending state with no permissions, the account can remain in that state while resolution continues.

Do not grant a broader role just to work around an error with the approved role. Do not report completion merely because account creation succeeded.

### 12.2. Timeouts do not prove failure

A save command may have succeeded on the server while the client timed out. Clicking create again can duplicate accounts, send multiple invitations, or add unintended grants.

Before retrying, check state using a request/correlation ID or the object's stable identifier. Distinguish:

~~~text
Not yet executed.
Already executed.
In progress.
Outcome undetermined.
~~~

If the tool supports idempotency, follow its contract. Do not assume every administrative API is idempotent.

### 12.3. Remediate only changes belonging to this work item

Suppose the user already holds accounts and memberships in multiple tenants. The ticket only adds one grant in T-A.

If provisioning fails, do not disable the entire user or delete shared accounts as a default rollback.

Determine:

~~~text
Which objects existed beforehand?
Which grants did this work item create?
Are objects serving other needs?
Were there concurrent changes from other sources?
Which permissions may be revoked within remediation scope?
~~~

Even a membership may be relied upon by multiple needs. Removing it must consider semantics and corresponding grant sources, not just that the ticket touched the membership.

### 12.4. Wrong tenant or excessive permissions granted

This is a deviation requiring timely resolution per operational procedures:

1. Identify the exact affected grant or object.
2. Block/revoke the erroneous access within authorized scope.
3. Check impact across relevant enforcement points.
4. Log the event and notify the owner per procedure.
5. Re-apply the correct state only after prerequisites are met.

Do not edit the ticket to turn mistakenly granted access into approved access. Revoking access afterward does not erase a data read that already occurred.

### 12.5. Do not open access when information is insufficient

If the beneficiary cannot be verified, the approval source is unreachable, or the role catalog is ambiguous, do not complete provisioning parts dependent on that information.

Move the request to an action-required state with the reason and owner. Process availability must never create a branch that "just grants temporary admin and fixes it later."

## 13. Durations, renewals, and ties to deprovisioning

### 13.1. Recording an expiration date does not equal automatic revocation

Two cases differ:

| How duration is recorded | Practical meaning |
| --- | --- |
| Backend enforces grant `validUntil` | Grant cannot be used outside the validity window per deployed policy |
| Date written only in a ticket or note | Another process is required to execute revocation; no technical guarantee blocks access automatically |

If the target system lacks expiry support, specify who revokes, when, and how overdue access is detected. Never claim access expires automatically just because a ticket has a date field.

If requirements demand access ending at an exact cutoff that the tool cannot enforce, select an appropriate enforcement mechanism or resolve that gap before granting.

### 13.2. Renewal is a permission change

For a 14-day permission, changing the end date to indefinite alters the meaning of the grant. Do not treat it as a harmless clerical edit.

Renewal requires:

~~~text
Need still exists.
Beneficiary and scope remain accurate.
Current role remains appropriate.
Approver holds authority.
New duration is explicit.
Evidence is updated per procedure.
~~~

Do not reuse one old approval forever for subsequent extensions.

### 13.3. Ending one grant differs from closing an entire account

In the example, when T-A work concludes, only the role/scope for that engagement may need revocation. If U-81 holds other duties, other accounts and permissions must follow corresponding policies.

Conversely, when an account must terminate globally, removing one role in `reports-portal` is insufficient. Deprovisioning must span relevant apps, sessions, credentials, and relationships.

Good manual provisioning leaves behind sufficient identifiers and grant sources so deprovisioning operators know precisely what to revoke.

### 13.4. Reviews need an owner

Sponsors or owners can change positions or leave the organization. Processes should define how accountability transfers and how to handle missing valid owners.

An account list "with a watcher" is useful only when that person remains accountable and has a mechanism to act when the need ends.

## 14. Audits and completion records

A work record might capture:

~~~text
requestId and revision
beneficiaryId
application/environment/tenant
approvedRole and resourceScope
approvalReference
approverId
executorId
verifierId if any
targetAccountId
affected membershipId/grantId
operation start/end timestamps
validFrom/validUntil
readbackResult
effectiveAccessVerification
partialFailure or remediationReference
reviewOwner
outcome
~~~

Fields should fit real workflows; do not force operators to copy data that serves neither verification nor traceability.

Evidence should answer:

~~~text
Who requested and who authorized it?
For which account, in which system/tenant?
What permissions and for how long?
Who performed which actions?
What does the target system actually store?
Which boundaries were tested?
Who is accountable for termination?
~~~

Do not treat self-written executor comments as sole proof that backend state is right. When tools produce audit logs or transaction IDs, link that evidence.

Screenshots can assist with tools lacking good state exports, provided secrets and out-of-scope data are redacted. Image filenames or timestamps do not by themselves prove contents are unaltered; evidence rigor must meet organizational requirements.

## 15. Limits of manual processes and how to improve

### 15.1. Common failure points as volume grows

- Picking the wrong tenant or a similarly named account.
- Forgetting an application or a grant/revocation step.
- Copying a colleague's permissions containing exceptions.
- Renewing without reviewing need.
- Closing tickets before permissions take proper effect.
- Leaving temporary access active long past end dates.
- Duplicate execution by multiple handlers.

Adding more manual copy-paste steps does not make a process safer. Fields and checks must serve clear purposes.

### 15.2. Automating repetitive parts while preserving clear authority

Incremental improvements include:

~~~text
Managed role catalog.
Request templates by need type.
Mandatory checks on beneficiary/tenant/time window.
Binding approvals to revisions.
Tools displaying diffs before apply.
Structured readbacks.
Tracking expirations and backlogged errors.
Periodic reconciliation between requests and target state.
~~~

Scripted actions still require proper permissions and permitted scope. Automation does not conjure authoritative sources or make vague requests accurate.

When transitioning to automated provisioning, standardized manual workflows help define inputs, policies, success conditions, and remediation. Do not merely automate repetitive clicks that were already over-provisioning.

### 15.3. Measuring quality instead of counting closed tickets

Metrics might include:

| Metric | Operational question |
| --- | --- |
| Time from valid request to verified access | How fast do users receive accurate access? |
| Rework rate | What is the rate of identity, scope, or execution mistakes? |
| Drift found on reconciliation | Does actual state match approvals? |
| Overdue unrevoked permissions | Is the access-termination cycle working? |
| Unresolved partial failures | Are accounts/grants left in unknown states? |
| Rate of out-of-template grants | Are many exceptions signaling a need to revisit role design? |

A ticket closed quickly with wrong permissions or unrevoked expiry is not a good outcome.

## 16. Testing and rehearsal scenarios

Rehearsals can run in permitted test environments or resources:

| Scenario | Expectation under illustrative process |
| --- | --- |
| Complete ticket, approval matches scope | Proceeds to execution and verification |
| Beneficiary has only ambiguous name/email | Identity-dependent grants withheld |
| Wrong environment or tenant selected | Caught before apply or routed to remediation if applied |
| Executor allowed to create users but not assign roles | Over-privileged portion not executed |
| Request edits resource scope post-approval | Old snapshot approval not used |
| Role catalog changes permissions post-approval | Reviewed per policy before execution |
| Approver is beneficiary when separation of duties applies | Blocked |
| Approval expired | Not applied |
| `validFrom` in the future | Can prepare if allowed, permissions not turned on early |
| Target account already exists | No duplicate created merely because ticket says "new user" |
| Create account command times out | State checked before retry |
| Account succeeds, membership fails | Partial failure recorded, not marked complete |
| New grant lacks backend expiry | Does not claim auto-revocation from ticket date |
| Export permission exists from an old source | Negative acceptance forbidding export not marked passed |
| Activation incomplete | Remains in waiting state per defined gate |
| Screenshot contains activation token | Not stored as routine evidence |
| Rollback a grant in T-A | Does not drop valid permissions in other tenants |
| Permission renewed | Valid need and approval exist for new duration |
| Grant reaches end date | Enforcement/revocation mechanism tested per contract |
| Concurrent out-of-band change outside ticket | Does not overwrite or remove out-of-scope permissions |

For the Java helper, tests should cover:

1. Exact matching snapshot passes binding checks.
2. Changing beneficiary, tenant, environment, role, resource, or duration fails match.
3. At exact approval expiry time, helper rejects.
4. At exact grant expiry time, helper rejects.
5. Mutating external resource sets does not alter the copied snapshot.
6. Different role catalog revisions are handled per the example rule.
7. Approver distinct from executor/beneficiary rule is enforced.

Integration tests are still needed for executor permissions, approval stores, target operations, readbacks, and grant effectiveness. Passing a snapshot-check helper does not prove end-to-end provisioning succeeds.

These tests are guidance content, not a report that the example was executed against a real IAM system.

## 17. Applied exercise

An enterprise needs to grant access for three user types:

~~~text
New employee:
    Corporate account and job-based application access.

Collaborator:
    Access restricted to one tenant with an end date.

Temporary administrator:
    Special access for an approved change.
~~~

Design a manual provisioning runbook for each type, specifying:

- Who verifies identity and need?
- Which objects must be created anew, and which only linked?
- Who approves and who executes?
- Which scope and duration must bind to the approval?
- Are there groups or inherited permissions to check?
- Through which flow are credentials set up and delivered?
- What are the readback outcomes and negative checks?
- If only part of the operation succeeds, how is it remediated?
- Which mechanism blocks or revokes access at termination?
- Which records tell later operators precisely what to revoke?

A complete process must connect **valid need**, **scoped approval**, **authorized execution**, **verified effective access**, and **termination accountability**.

# Designing the User Lifecycle: Capstone for Managing Users from Onboarding to Access Termination

User lifecycle is the lifecycle of identity, accounts, and access capabilities tied to a person within an organizational scope. Lifecycle design does not stop at two operations—"create user" and "delete user": it needs to define the decision source, effective time, granted permissions, state transitions, and evidence at target systems.

This practice lab builds a complete design on a hypothetical scenario. The goal is to connect IAM knowledge into an implementable and testable flow: from joiner, mover, and leaver to MFA, sessions, provisioning, tenant-scoped permissions, error handling, and reconciliation.

The timelines, person names, and policies below are assumptions of the exercise, not general requirements from a standard or legal regulation.

## 1. Problem Statement and System Scope

An Binh Company uses:

| Component | Role in the Exercise |
| --- | --- |
| HR | Authoritative source of employee employment relationship state |
| Partner Portal | Authoritative source of external collaborator relationship |
| Identity Service and IdP | Manages accounts, authenticators, and centralized login |
| CRM Application | Permissions by sales team and assigned customers |
| Finance Application | Permissions to enter, view, and approve expense records |
| Lifecycle Orchestrator | Computes desired state and syncs to targets |
| Operational Evidence Store | Tracks decisions, actions, errors, and observed outcomes |

Three synthetic personas are used:

- **Lan**: starts as a sales employee, then transfers to customer support.
- **Minh**: collaborator with a sponsor and a relationship end date.
- **Huong**: operations administrator, with a working account and the ability to perform privileged tasks upon approval.

The design must answer six questions:

1. Who has the authority to establish the change?
2. Which accounts and relationships are affected?
3. Which permissions need to be added, retained, or revoked?
4. From when do the changes take effect?
5. What should be done when a target is slow or fails?
6. What evidence proves the outcome at the point of access?

The primary scope is human users. Related workloads are examined in terms of owners and credentials needing handover; do not automatically turn an employee's departure into a command to delete every service account that person once managed.

## 2. Separating Person, Relationship, Account, and Permissions

These four concepts are often merged into a single user record, causing difficulties when users change roles or hold multiple relationships.

| Concept | Meaning | Example |
| --- | --- | --- |
| Person/subject | Subject identified by the system within management scope | Lan has a stable internal identifier |
| Relationship | Relationship forming the basis for using services | Employment or collaboration contract |
| Account | Representation of a subject in a system | IdP account, CRM account |
| Entitlement/grant | Granted access capability with provenance | Permission to read sales team records |

One person can have multiple relationships, one relationship can lead to multiple accounts, and one permission can arrive through multiple grant paths.

~~~mermaid
flowchart LR
    P[Subject] --> R1[Employee relationship]
    P --> R2[Other collaboration relationship]
    R1 --> G1[Grants from employee relationship]
    R2 --> G2[Grants from collaboration relationship]
    G1 --> A[Accounts and permissions at targets]
    G2 --> A
    A --> O[Actual access observation]
~~~

For example, terminating a collaboration relationship in tenant A does not necessarily terminate another still-valid relationship in tenant B. Conversely, a security event locking the entire subject can have a broader scope than a single relationship.

Before every action, the design must specify which level is being acted upon. Do not use name or email as a reason to automatically merge two people.

## 3. Selecting Authoritative Sources by Fact Type

A single system does not need to be the source of truth for every field. Authority must be defined per fact and scope:

| Fact | Authoritative Source in Exercise | Party Not Allowed to Self-Decide |
| --- | --- | --- |
| Employment start/end date | HR | CRM Connector |
| Sponsor and collaboration expiration | Partner Portal | User self-declaration |
| Job team | HR combined with approved mapping | Role value from signup form |
| Sensitive permissions | System owner and approval workflow | Job title attribute alone |
| Authenticator status | Identity service | HR record |
| Emergency incident lock | Delegated security process | An old sync job |
| Existing permissions at target | Target is the observation source | Do not automatically treat as approved permission |

A target may report "Lan currently belongs to group CRM-Sales", but that does not prove the membership should still exist. The orchestrator needs to compare this observation against the current decision.

When sources conflict, the design needs defined resolution rules. For example, active HR information does not automatically lift an active security lock. Nor can users extend a collaboration relationship themselves by editing the expiration date on a personal profile.

Data versions are only meaningful within the scope defined by the source. Do not directly compare an HR revision number with a Partner Portal revision number.

## 4. Stable Identifiers and Minimal Data Model

The exercise can use the following conceptual model; this is not a standard schema of any product:

~~~yaml
subject:
  subjectId: person-1042

relationship:
  relationshipId: employment-502
  subjectId: person-1042
  organizationId: org-anbinh
  type: EMPLOYEE
  state: ACTIVE
  source: HR
  sourceRecordId: hr-8842
  sourceVersion: 17

targetAccount:
  targetSystem: CRM
  targetTenant: tenant-anbinh
  targetAccountId: crm-user-603
  subjectId: person-1042

grant:
  grantId: grant-771
  relationshipId: employment-502
  permission: crm.customer.read.assigned
  scope: team-sales-a
  origin: job-policy-sales
  approvalReference: approval-230
  state: ACTIVE
~~~

Points to explain in the design document:

- Internal identifier does not change when the user changes name or email.
- Source record ID is always accompanied by source identifier and organizational scope.
- Target account mapping is explicitly managed, avoiding duplicates on retry.
- Each grant has a basis, scope, and termination condition.
- Merging, splitting, or restoring identities requires a separate process.

If using SCIM, `id` is issued by the service provider; `externalId` is issued by the provisioning client and is scoped to the provisioning domain. Do not assume the server automatically guarantees `externalId` is globally unique. [RFC 7643 — Common Attributes](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

When an email is issued to a new person, the mapping must not carry over the previous person's permissions, sessions, or personal resources. An identical email is only a fact to be handled, not proof that two records belong to the same subject.

## 5. Separating Business State from Sync State

Example states of a **relationship**:

~~~text
PLANNED -> ACTIVE -> ENDED
               -> ON_LEAVE -> ACTIVE
~~~

These transitions do not by themselves describe all account states. An account may be created before the start date without business access yet; an active relationship may still have access suspended due to an incident.

An illustrative account model:

| State | Meaning in the Exercise |
| --- | --- |
| PENDING | Being prepared, not yet eligible for business access |
| ACTIVE | Can access according to still-valid grants |
| SUSPENDED | Temporarily blocked by a scoped decision |
| DISABLED | Not usable for the terminated scope |
| ARCHIVED | Record retained per policy, permissions not restored |
| DELETED | Processed for deletion per defined semantics and scope |

Separating sync state as well:

~~~text
desired = DISABLED
observed.CRM = DISABLED
observed.Finance = ACTIVE
convergence = PARTIAL_FAILURE
~~~

This result means the decision has been established but not fully enforced. Do not revert `desired` back to `ACTIVE` just to make the aggregate status look consistent.

For each transition, record the initiating actor, preconditions, effective timestamp, and impact on grants, authenticators, sessions, and owned resources. "Request received" differs from "access blocked".

## 6. Joiner: From Approved Record to Initial Permissions

Lan's onboarding flow can be designed as follows:

1. Receive relationship record established by the authoritative source.
2. Verify identifier, source, effective time, and potential duplicates.
3. Create or link subject according to approved rules.
4. Create required accounts in a prepared state.
5. Complete authenticator enrollment through a protected flow.
6. Compute baseline grants by job and scope.
7. Grant sensitive permissions only with additional justification.
8. Allow access at the eligible time.
9. Reconcile actual accounts and permissions at targets.

For example, a work email created before the start date does not mean CRM is opened before the start date. The effective date must be enforced in access decisions, not merely displayed in the profile.

The bootstrap step design must state clearly what an invitation recipient is allowed to do. A session used to complete enrollment may only allow authenticator registration; it does not need to be granted full business permissions from the start.

Do not send a shared password to both the manager and the new hire. If using invitations, define expiration, scope, how to verify the right person, and conditions for reissuing when an invitation fails.

The joiner test suite needs a valid record, a record cancelled before the start date, target account creation succeeding with lost response, and resubmission of the same request.

## 7. Mover: Recomputing Permissions Instead of Accumulating Roles

Lan transfers from sales to customer support. If the flow only adds the new group without reviewing old permissions, the account gradually accumulates permissions beyond need.

In the example, the orchestrator computes:

~~~text
desiredGrants =
    justified grants from valid relationships
    and still-valid approvals
    after applying current constraints, denials, and policies
~~~

Then compare against existing grants to determine additions, retentions, and removals. Do not merely compare two role names.

Example:

| Grant Before Team Transfer | Basis After Team Transfer | Action |
| --- | --- | --- |
| Read sales team customers | Old job ended | Remove at effective time |
| View personal profile | Employee relationship still valid | Retain |
| Handle assigned tickets | New job | Grant |
| Time-bound special permission | Approval review needed | Do not auto-renew |

The same permission may have two still-valid grant bases. When removing one basis, do not blindly delete grants from another basis; at the same time, do not use an invalid grant source to keep a permission.

If a handover period is needed, that is a transitional grant with a scope, approver, and expiration timestamp. Do not retain all permissions of the old team indefinitely.

For conflicting permissions, such as both creating and self-approving expense items, decide an appropriate removal/grant ordering or block sensitive operations during transition. Do not promise an atomic distributed transaction if targets do not support it.

## 8. Leaver: End-to-End Access Termination

When Minh's relationship expires, the design must identify the exact parts to terminate:

- New logins into the expired scope.
- Creating or refreshing sessions and tokens.
- Permissions granted in target applications.
- Existing sessions, personal credentials, and privileges.
- Jobs or delegations acting on behalf of the user.
- Ability of old jobs to re-grant permissions.
- Resource management responsibilities needing handover.

Do not just flip a flag at the IdP and assume all applications are blocked. An application with its own sessions or a local login path may continue serving the user.

NIST distinguishes login sessions from access tokens; tokens and refresh tokens can persist after a session ends. Therefore, the exercise needs to enumerate each type of access capability rather than treating logout as ending everything. [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

If using OAuth token revocation, verify which tokens and grants are affected, along with propagation capability to points of use. RFC 7009 notes propagation delay of invalidation information in implementations. [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1).

Operators should not reverse a successful revocation in CRM because the Finance application is failing. Instead, preserve the desired state, track targets not yet reached, and apply restriction measures within the designed scope.

## 9. Effective Milestones and Revocation Deadlines

Must distinguish:

| Milestone | Meaning |
| --- | --- |
| Source establishes decision | HR or sponsor records the change |
| Effective time | Timestamp when the change must take business effect |
| Received time | Orchestrator receives the event |
| Applied time | A target records the change |
| Observed denial | Test observes access properly blocked |

Exercise-specific assumption: for a relationship ending at T0, An Binh sets the following targets:

| Outcome | Illustrative Target |
| --- | --- |
| Block new access creation via IdP in terminated scope | T0 + 1 minute |
| Handle sessions and personal credentials per finalized inventory | T0 + 5 minutes |
| Target applications reach expected access state | T0 + 15 minutes |
| Reconciliation confirms no open drift | T0 + 24 hours |

The reconciliation milestone does not extend the access-blocking deadline. If an application is still serving the user after 15 minutes, running reconciliation the next day does not make that outcome compliant.

The numbers are only for practicing setting measurable requirements. If a target or architecture does not support them, learners need to record design gaps and mitigations, not change how measurements are taken to hide failures.

Events may arrive after effective time. When that happens, the system needs to apply the change immediately upon learning, record the overdue status, and keep the original measurement baseline. Do not measure only from when the connector started running and conclude it was on time.

For future-dated events, a mechanism to execute at the right milestone and a mechanism to detect missed schedules after restart are needed. Timestamps must include explicit timezones or offsets; clocks and observation latency also need to be accounted for in reporting.

## 10. Designing Replayable and Reconcilable Events

An illustrative event from the exercise:

~~~json
{
  "eventId": "evt-hr-00418",
  "eventType": "RELATIONSHIP_CHANGED",
  "source": "HR",
  "organizationId": "org-anbinh",
  "sourceRecordId": "hr-8842",
  "relationshipId": "employment-502",
  "sourceVersion": 18,
  "effectiveAt": "2027-03-01T17:00:00+07:00",
  "newState": "ENDED",
  "reasonCode": "RELATIONSHIP_END"
}
~~~

Dates in the example are synthetic data. Payloads contain no passwords, tokens, or document scans.

The event contract needs to specify:

- Who may emit and how the source is authenticated.
- Identifier keys and revision value domain.
- Whether events carry full state or partial deltas.
- How to handle missing fields, unsupported schemas, and invalid signatures.
- Deduplication keys and how to resume incomplete work.
- How to fetch latest state when missing events are suspected.
- Effective timestamps and rules for resolving retroactive changes.

If a source only emits deltas, the receiver must have rules to detect missing revisions or a way to re-read snapshots. Do not apply a patch onto an unknown state and treat the result as certainly correct.

Pseudocode illustrating internal flow:

~~~text
verify event source and schema
identify correct organization, source record, and relationship

inside internal transaction:
    check received events ledger
    if duplicate event:
        keep accepted outcome and ensure any unfinished jobs continue
    if stale revision per source contract:
        record skip, do not apply old state
    if unexplained gap:
        request source reconciliation, do not guess data
    if valid:
        update accepted source snapshot
        recompute desired state
        record sync intent with desired revision
        write events to emit into outbox

outside transaction:
    dispatch jobs to connectors
    track each target until outcome is verified
~~~

The outbox here bridges state updates and job dispatch in the illustrative design. Receivers must still handle redelivery; do not assume all target systems participate in the same transaction.

A duplicate event should not create a second account. However, merely saving `eventId` and ignoring all retries is insufficient if the previous attempt only updated the record without completing synchronization.

## 11. Connectors, SCIM, and Confirming State at Targets

Each target needs a clear contract:

| Item | Question That Must Be Answered |
| --- | --- |
| Mapping | Which account corresponds to the subject and relationship? |
| Create/update | Is there a way to avoid creating duplicates on lost response? |
| Disable | Which access paths are blocked? |
| Membership | Does removing a group actually revoke effective permissions? |
| Sessions/credentials | Are there separate APIs or handling mechanisms? |
| Readback | What is read to verify the outcome has been applied? |
| Errors | Which errors retry, and which require human intervention? |

In SCIM, the `active` attribute describes administrative state; exact semantics depend on the service provider. Do not assume `active: false` has revoked all sessions, API keys, or data permissions. [RFC 7643 — User Resource](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1).

SCIM DELETE has protocol requirements for handling deleted resources, but service providers may not physically delete permanently. Therefore, deleting an access account and handling data retention are two decisions that must be distinguished. [RFC 7644 — Deleting Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.6).

A PATCH example solely to illustrate a SCIM operation:

~~~http
PATCH /scim/v2/Users/<target-account-id>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

Endpoint paths are implementation assumptions; an actual connector needs appropriate authentication and permissions. PATCH syntax is described in [RFC 7644, Section 3.5.2](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5.2).

A success response needs to be verified against administrative status and critical access behavior. If a request times out after the target applied it, the connector should verify state before deciding to recreate or take other actions.

Aggregate status must preserve information like "target A reached, target B unverified". Do not force all failures into a single success label or blindly resend side-effecting operations.

## 12. Preventing Re-Granting by Stale Events and Jobs

Challenging scenario from the exercise:

~~~text
1. A permission-granting job for Lan was created but has not run yet.
2. HR ends the relationship; the system computes desired = DISABLED.
3. The connector disables the account.
4. The old permission-granting job resumes and sends an enable request to the target.
~~~

Checking duplicate `eventId` alone does not prevent this scenario. The grant job may be a completely separate event that was valid when it was created.

Connector design needs to check the current desired revision before execution and when recording outcomes. If the target supports conditional updates or stale-command blocking mechanisms, use them properly. Serializing work per account also helps reduce races.

However, local revision checks are insufficient if an old enable command has already left the system and is being processed by the target. A request timeout does not prove the command was cancelled.

For targets lacking suitable conditional updates, the design document must specify how to handle commands with undetermined outcomes: stop issuing new grants in scope, re-verify the target, continue applying the new state, and maintain independent access-blocking controls if available. If exercise deadlines still cannot be guaranteed, that is a risk or blocker to document.

Do not mark complete simply because the latest disable call returned success. It is necessary to know whether old in-flight commands, old queues, or reconciliation jobs could re-enable the account.

## 13. MFA, Recovery, and Emergency Locking

User lifecycle also encompasses the authenticator lifecycle. NIST SP 800-63B-4 distinguishes binding additional authenticators, replacement, loss or compromise, and account recovery; these are events that require separate management. [Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

In the capstone, learners need to design paths for:

| Event | Design Requirement in the Exercise |
| --- | --- |
| Initial enrollment | Verify the right subject, limit bootstrap permissions |
| Add authenticator | Authenticate per policy and notify appropriately |
| Lost authenticator | Handle old authenticator and control permission to add new ones |
| Recovery | Have recovery basis, not merely asking name/email |
| Security lock | Prevent normal HR flows from automatically unlocking |
| Relationship termination | Close access capabilities within scope |

Huong having operations support permissions does not mean she can arbitrarily reset MFA for all privileged accounts. The design needs to specify support scope, events requiring approval, and action evidence.

A temporary security lock should also not erase relationship state history. When unlocking, the system recomputes permissions from current bases, rather than restoring an old permission snapshot that expired during the lock.

## 14. Temporary Leave, Rehire, and Resource Handover

These cases need to be designed upfront rather than handled through ad-hoc administrative actions.

**Temporary leave:** the relationship may still exist while certain permissions are paused. Identify which permissions are kept, expected resumption schedule, and reactivation conditions. An expected return date should not automatically open permissions if the source has not confirmed required conditions.

**Returning to the organization:** verify the exact subject and decide whether to reuse or create an account per policy. If creating a new relationship, grant sources must reflect the new relationship. Do not automatically restore all privileges from the previous tenure.

**Owned resources:** inventory document repositories, scheduled reports, integration accounts, and workloads that the user was responsible for managing. Identify who takes handover and which credentials need rotation.

For example, Minh owns a report export schedule for the team, but the job uses a separate workload identity. Terminating Minh's account does not necessarily delete that workload; the team needs to transfer responsibility and review the workload's permissions. If the job acts on behalf of Minh himself, execution permissions must be evaluated under a different policy.

**Retention and deletion:** access rights may have ended while records or evidence are retained under established policy. The design needs to state data scope, authorized handlers, and retention termination conditions, rather than picking a single universal period for all data.

## 15. Observation, Reconciliation, and Operational Accountability

Each change record should connect the chain:

~~~text
decision source
  -> accepted relationship and revision
  -> desired state and grants
  -> per-target-system jobs
  -> operation outcomes
  -> readback and access tests
  -> conclusion and remaining open items
~~~

Illustrative metrics:

| Metric | Meaning |
| --- | --- |
| Overdue changes | Missed deadline relative to effective time |
| Unconverged targets | Desired and observed still differ |
| Orphan accounts | Account exists without a valid basis found |
| Unattributed grants | Permission cannot be reconciled to a decision |
| Persistent connector errors | Requires handling beyond automatic retries |
| Stale events attempting to open access | Check risk of reverting to inappropriate state |
| Expired permissions still present | Expiration job or sync not yet effective |

Reconciliation is comparing actual state against state decided from valid sources. It is not merely checking whether an account exists on both sides.

When detecting a grant from a manual operation, determine whether it has a valid approval or is drift. Do not keep all discovered permissions by default, nor delete all permissions differing from baseline without understanding the grant source.

Clearly assign who is responsible for fixing bad sources, failing connectors, permission exceptions, and confirming business impact. An alert without an owner is not a complete remediation mechanism.

## 16. Minimum Acceptance Test Suite for the Capstone

Use only synthetic accounts and data in the practice environment. Each case needs a baseline, trigger, expected outcome, and evidence.

| ID | Scenario | What Must Be Proven |
| --- | --- | --- |
| J01 | Future start date | Business permissions not opened before milestone |
| J02 | Cancelled before start date | Old invitation/job does not activate account |
| J03 | Target creation succeeds but response lost | Retry does not create duplicate account |
| M01 | Team transfer | Old permissions losing basis are removed, new permissions match scope |
| M02 | Permission with two grant sources | Remove right basis without mistakenly affecting valid source |
| L01 | Collaboration expiration | New logins and old sessions meet time requirements |
| L02 | One target application is down | Do not report full completion; failed part remains tracked |
| E01 | Duplicate event | No unexpected repeated side effects |
| E02 | Stale revision arrives after leaver | Does not re-open permissions |
| E03 | Old enable command with unknown outcome | Does not ignore overwrite risk at target |
| R01 | Returning user | Does not automatically restore old privileges |
| S01 | Security lock followed by HR update | Routine update does not automatically unlock |
| T01 | One person with multiple relationships | Terminate exact scope without collateral impact |
| O01 | Reconciliation detects orphan account | Has a decision and remediation owner |
| A01 | Lost authenticator | Recovery does not create an account takeover path |

A leaver case needs valid sessions and credentials prepared before T0. If a token expires naturally before the test begins, a denial result does not prove the revocation mechanism worked.

A control account with still-valid relationships and permissions is also needed. That helps detect a flow that mistakenly disables an entire tenant or blocks everyone when only one relationship terminates.

When observing via polling, record the polling interval. The first time a block is observed is the observation timestamp, not necessarily the exact moment the system actually transitioned state.

## 17. Design Deliverables to Hand Over

A capstone design package may include:

1. Scope, assumptions, and inventory of access paths.
2. Authoritative source matrix with conflict resolution rules.
3. Subject, relationship, account, grant, and identifier model.
4. State transition table with conditions and effective timestamps.
5. Joiner, mover, leaver, lock, recovery, and rehire flows.
6. Event contract, deduplication, out-of-order, and future-schedule handling.
7. Connector contracts and per-target verification mechanisms.
8. Time targets, metrics, alerts, and remediation accountability.
9. Test matrix, synthetic data, and evidence templates.
10. List of gaps, exceptions, and open decisions to resolve.

Example of an evidence entry:

~~~yaml
scenario: L01
relationshipId: partner-201
desiredRevision: 24
effectiveTime: T0
targets:
  idp:
    result: VERIFIED_DENIED
  crm:
    result: VERIFIED_DISABLED
  finance:
    result: NOT_VERIFIED_CONNECTOR_UNAVAILABLE
overallResult: INCOMPLETE
followUpOwner: iam-operations
~~~

This is an exercise report template, not a run result. Do not change `INCOMPLETE` to `PASS` because most targets succeeded.

An acceptable design must allow someone else to trace a specific change: which source decided, which permissions were affected, which targets executed, and what still lacks evidence. User lifecycle then becomes an accountable and verifiable access management process, rather than a collection of account creation/deletion scripts.

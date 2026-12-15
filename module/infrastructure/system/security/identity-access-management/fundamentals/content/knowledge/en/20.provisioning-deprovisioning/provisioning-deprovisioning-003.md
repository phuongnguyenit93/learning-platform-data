# Leaver process

## 1. The leaver process terminates permissions tied to a relationship

An employee leaving the company, a contractor whose contract expires, or a collaborator leaving a tenant can all be **leaver** events. What must end is not merely a profile row, but access permissions that lose their basis once the corresponding relationship terminates.

**Leaver process** is the process of confirming a relationship-termination event, determining scope, revoking access, handling associated accounts and resources, and verifying outcomes.

For example, an instructor leaves organization A while remaining an individual learner on the same platform. The process must remove instructor permissions and memberships belonging to A per policy; it should not by default delete the personal account or valid memberships in organization B.

Four outcomes must be tracked separately:

```text
Access permissions:
  access paths lacking a basis have been blocked.

Target accounts:
  relevant applications have applied the required state.

Resources:
  data, jobs, and ownership have handling plans.

Evidence:
  visibility into which operations took effect and what remains missing.
```

A termination notification email or a successful HTTP response from a connector does not prove all four outcomes were achieved.

This lesson uses an illustrative technical workflow for an organization with an HR source, an IdP, and multiple applications. Specific deadlines, states, and sequences must be defined by each organization according to its requirements; there is no single universal offboarding timeframe applicable to every system.

## 2. Identifying the right subject and right scope

### 2.1. Leaver of which relationship?

A single subject may simultaneously hold:

- An employment relationship with the organization.
- A collaborator or contractor relationship on a project.
- Memberships across multiple tenants.
- An instructor role in a class.
- A personal account used outside the enterprise relationship.
- Ownership or sponsorship responsibilities for a workload.

Ending one relationship does not prove all remaining relationships must end. Scope requires authoritative sources and clear bases.

An internal processing key might contain:

```text
source_id
tenant_id or organization_id
subject_id
relationship_id
lifecycle_generation or relationship-cycle identifier
```

Field names are illustrative design choices. The goal is to distinguish the same person across multiple relationships and multiple onboarding cycles.

### 2.2. Do not identify by email or name

Emails, usernames, and display names can change or be reassigned. A delayed command to "disable the person with this email" can hit the wrong person if the address changed hands.

Connectors need mappings from stable source identifiers to subjects and target accounts. Before each sensitive operation, re-confirm the tenant, target account, and appropriate relationship version or generation.

Do not pass an old email to a newcomer and treat the newcomer as the old subject. Nor should you delete mappings while they are still needed to revoke access across target systems.

### 2.3. Distinguish global accounts from memberships

If an application uses one shared account across multiple tenants, a leaver in tenant A may only need termination of A's membership. Disabling the global account can block valid access in other tenants.

Conversely, if an account is a dedicated enterprise identity existing solely for a terminated relationship, policy may require suspending that account.

This decision must live in the identity model and policy, not left to connectors guessing from usernames or directory paths.

## 3. Trigger sources, timing, and authority

Triggers can come from HR, contractor management systems, tenant owners, or authorized security workflows. Do not treat every manager request or self-edited profile field as an authoritative revocation command.

An illustrative message:

```json
{
  "eventId": "leaver-event-8401",
  "sourceId": "hr-main",
  "organizationId": "org-a",
  "tenantId": "tenant-a",
  "subjectId": "S1",
  "relationshipId": "employment-2024-071",
  "sourceVersion": 42,
  "effectiveAt": "2026-11-26T04:00:00Z",
  "reasonCategory": "RELATIONSHIP_ENDED"
}
```

This is an illustrative application schema, not a mandatory JML event standard.

Messages must undergo source authentication, schema validation, and processing authorization. An integration signature or credential proves who sent it; whether that source is authorized to terminate relationships in this tenant must be checked separately.

Milestones to distinguish:

| Milestone | Meaning |
| --- | --- |
| Requested at | When the request was created |
| Received at | When IAM received it |
| Effective at | When relationship termination takes effect |
| Access blocked at | When control points blocked access |
| Verified at | When target outcomes were confirmed |
| Closed at | When the process met closure conditions |

For scheduled leavers, due times must follow timezone contracts and be re-checked before execution. "Last day" is ambiguous if the system lacks effective time and end-of-day handling rules.

For urgent revocation scenarios, an organization may maintain a separate path. It still requires identifying the right subject, scope, and authorized actor; urgency does not make an arbitrary request valid.

If a request is cancelled, rescheduled, or superseded, old jobs must detect it. Checking only at scheduling time is insufficient for a job executing days later.

## 4. Inventorying access paths and resources

An IdP account is typically only one slice of the access surface.

| Category | Items to review within scope |
| --- | --- |
| Interactive sign-in | IdP, directory, local accounts inside applications |
| Sessions | Browser sessions, mobile sessions, standalone app sessions |
| Tokens and grants | Refresh grants, access tokens, delegated OAuth access |
| Personal credentials | Personal access tokens, API keys, SSH keys, or related certificates |
| Permissions | Roles, groups, entitlements, direct and inherited memberships |
| Privileges | Admin rights, privileged sessions, roles eligible for activation |
| Tasks | Scheduled jobs, integrations, automations running under personal identity |
| Resources | Projects, repos, documents, mailboxes, or resources owned by the person |
| Machine identities | Service accounts or workloads sponsored by the person |
| Devices and network paths | Organization-managed access paths within processing scope |

This list is a starting point, not an assertion that every organization has all of these resource types.

Know which target application accounts truly belong to the subject. A matching login name does not suffice to confirm mapping.

Also distinguish personal credentials from shared service credentials. Revoking personal tokens may be right; blindly shutting down a service account running for multiple teams can cause out-of-scope outages.

If the departing person knew a shared secret, plan secret rotation, consumer updates, and verification. Removing that person from a group does not make them forget a secret they already know.

## 5. Phased workflow and prioritization

A process can be structured as follows:

```mermaid
flowchart TD
    A["Receive authoritative event"] --> B["Confirm subject, relationship, and timing"]
    B --> C["Plan impact"]
    C --> D{"Due and request still valid?"}
    D -->|No| E["Keep schedule or handle superseded request"]
    D -->|Yes| F["Block access within scope"]
    F --> G["Revoke related sessions, grants, and permissions"]
    G --> H["Apply to target accounts"]
    H --> I["Reconcile effective access"]
    I --> J["Hand over resources and handle data"]
    J --> K["Close when conditions are met"]
```

The diagram depicts primary responsibilities and does not force every task to run strictly sequentially. Many independent steps can run in parallel; dependent steps need clear barriers or conditions.

### 5.1. Before effective time

You can inventory resources, identify successor owners, prepare tasks, and verify connectors. Preparation steps do not necessarily require keeping access open for the departing person past the termination time.

Handover procedures should avoid critical resources having only a single departing person with management access.

### 5.2. At effective time

Prioritize control points capable of blocking access within the defined scope, especially privileged paths and paths that mint new credentials.

Do not wait for every administrative task like reclaiming licenses or clearing profile photos to finish before blocking access that must end on time.

If the system only blocks new sign-ins while old sessions remain usable, record the actual state. Do not call that full access revocation.

### 5.3. After blocking access

Complete target updates, hand over resources, revoke or rotate related credentials, and reconcile.

A failed handover step should not automatically re-open revoked access just to make the workflow easier to resume. Error handling must preserve the revocation goal and involve an authorized actor for the remainder.

## 6. Blocking sign-in, revoking sessions, and tokens

Blocking new sign-ins does not automatically terminate all ongoing interactions. An app may maintain its own session or continue accepting previously issued access tokens.

Microsoft Entra documentation describes delays between a revocation request and when access actually ends, depending on token types and how applications enforce them. This product example illustrates the need to understand every access path. [Microsoft Learn — Revoke user access](https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access).

In a general design, answer:

```text
Can creation of new sessions or grants be prevented?
Are old refresh tokens or grants still usable?
How are issued access tokens checked for status?
By what mechanism are per-app sessions terminated?
Are local accounts or secondary login paths still usable?
```

RFC 7009 defines OAuth token revocation at the authorization server; effects on related tokens depend on token type and server policy. Do not infer that one revocation request automatically ends every application session. [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html).

An issued JWT does not change its payload when a user leaves. Actual invalidation speed requires mechanisms such as status checks, resource-server enforcement, or accepted lifetime limits in the design.

Changing a password is also not proof that all tokens or sessions have been revoked. Authentication paths and session-continuation paths must be governed under explicit contracts.

If a step removes authenticator bindings or recovery channels, ensure credential-reissuance paths cannot reopen the account outside valid workflows. Handling bindings must preserve audit evidence and avoid destroying investigative data just to blank out records.

## 7. Revoking direct, indirect, and privileged permissions

One person may hold the same permission from multiple bases:

```text
department group
project membership
directly assigned role
time-bound exception
activatable admin role
resource owner relationship
```

Removing one group does not prove access is gone if another basis remains. Conversely, a leaver from one project does not necessarily delete independently justified permissions in another project.

The plan must determine **which permissions must end with the relationship**, then trace all grant paths leading to them. Direct grants can be missed if reports inspect only groups.

For privileges, examine active roles, eligible/activatable roles, privileged sessions, and the ability to create additional accounts, keys, or grants. An account stripped of roles may still hold admin credentials in a target system providing an access path.

If transition exceptions exist, they must state scope, approver, expiration, and expiration-revocation mechanics. Do not use a "handover needed" note to keep all permissions indefinitely.

Permission to view handover data also belongs to authorized recipients. Do not assume a manager can read all of a leaver's data merely because the manager's name appears in HR.

## 8. Target application effects and SCIM example

An application may be provisioned via SCIM. SCIM's `active` attribute represents the user's administrative status; its exact semantics are decided by the service provider, with `false` commonly representing suspension. [RFC 7643, §4.1.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1).

Therefore, connectors need an explicit contract: does setting `active=false` block new logins, invalidate open sessions, or have other effects? Never infer full behavior from a field name.

Hypothetical request example for a server supporting PATCH and allowing the connector to update status:

```http
PATCH /scim/v2/Users/target-user-071 HTTP/1.1
Host: app.example.org
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

The example omits integration credentials and is not an executed request. The target ID must come from a verified mapping, not by taking a username or email and guessing a path.

SCIM PATCH describes operations on a resource; it does not create a shared transaction across the IdP, applications, groups, and session stores. [RFC 7644, §3.5.2](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5.2).

When targets support versioning, use corresponding mechanisms to detect conflicts. If an unknown outcome occurs due to timeout, read back state and reconcile before deciding to retry.

Post-operation checks should answer:

```text
Is it the right target account and tenant?
Has target state reached the requested value?
Does the app still allow old sessions to operate?
Are local login paths or standalone tokens affected?
Have related permissions and groups been handled separately?
Do personal tasks or credentials continue running?
```

A success response for updating a user does not answer the remaining questions.

Deleting a resource differs from suspension. Do not send mass DELETEs as a default first step while mappings, owned resources, or evidence are still needed to finish revocation.

## 9. Distributed orchestration, retries, and idempotency

### 9.1. Maintain desired state and observed state

A workflow might record:

```text
Desired:
  relationship R has ended;
  memberships for the relationship are no longer valid;
  in-scope enterprise accounts must be suspended.

Observed:
  IdP blocked;
  application A confirmed suspension;
  application B has a connector error;
  ownership transfer for job C is pending.
```

Do not collapse everything into `offboarded = true` right after the first step.

An illustrative state model:

| State | Meaning |
| --- | --- |
| SCHEDULED | Prepared, effective time not yet reached |
| VALIDATING | Checking source, scope, and current version |
| ACCESS_BLOCK_APPLIED | A blocking point took effect within recorded scope |
| REVOCATION_PENDING | Sessions, grants, or access paths remain to handle |
| TARGETS_PENDING | Target apps have not yet reached required state |
| HANDOVER_PENDING | Responsibilities or resources remain to be handed over |
| PARTIAL_FAILURE | Portions failed to complete and need resolution |
| COMPLETED | Closure conditions verified |
| CANCELLED_OR_SUPERSEDED | Request is no longer current intent |

States need not form a single linear chain. Multiple progress flags or a task ledger may be needed to represent parallel tracks.

### 9.2. Every task must carry scope and provenance

A task key can be built from workflow, target, action, and intent version. Duplicate tasks must recognize completed work so they do not emit unnecessary duplicate notifications, handover requests, or entitlement records.

However, idempotency does not solve every ordering issue. An old leaver task may have a different event ID yet still be invalid after cancellation or establishment of a new relationship.

Before target mutations, re-check current intent. For versioned data, compare within the same source and relationship scope; never compare an HR sequence number against an application sequence number on the same scale.

### 9.3. Bounded retries and preventing unintended re-activation

Network errors or rate limits may need policy-based retries. Do not endlessly retry bad mappings, missing connector permissions, or ambiguous target accounts.

A timeout may occur after the app already applied the disable. Workers must reconcile outcomes rather than assuming the effect did not happen.

If a downstream task fails, do not compensate by re-enabling the IdP account as a default rollback. Preserve revocation goals on succeeded points while handling the remainder separately.

Other sync flows must also respect leaver intent. An old profile payload with `active=true` must not re-open an account simply because it arrives after a suspension message.

## 10. Java: checking whether a leaver task is still valid

The Java 17+ example below checks only **preconditions to start a scoped task**. It does not call an IdP, disable real accounts, or claim offboarding is complete.

Events must enter through a source-authenticated and authorized adapter. Current snapshots must come from an authoritative state store. Comparing `sourceId` strings in code does not replace integration authentication.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class LeaverEligibilityDemo {

    enum Intent {
        LEAVE, CANCELLED
    }

    enum Decision {
        READY_FOR_SCOPED_REVOKE,
        WAIT_UNTIL_EFFECTIVE,
        SKIP_SUPERSEDED,
        SKIP_CANCELLED,
        RELOAD_CURRENT_STATE,
        REVIEW_SCOPE_OR_DATA
    }

    record SourceTenant(String sourceId, String tenantId) {
    }

    record Scope(
            String sourceId,
            String tenantId,
            String subjectId,
            String relationshipId) {
    }

    record LeaverEvent(
            String eventId,
            Scope scope,
            long sourceVersion,
            Instant effectiveAt) {
    }

    record CurrentIntent(
            Scope scope,
            long sourceVersion,
            Intent intent,
            Instant effectiveAt) {
    }

    static Decision evaluate(
            LeaverEvent event,
            CurrentIntent current,
            Set<SourceTenant> allowedSources,
            Instant now) {

        if (event == null || current == null || now == null
                || allowedSources == null
                || !present(event.eventId())
                || !validScope(event.scope())
                || !validScope(current.scope())
                || event.sourceVersion() < 1
                || current.sourceVersion() < 1
                || event.effectiveAt() == null
                || current.intent() == null) {
            return Decision.REVIEW_SCOPE_OR_DATA;
        }

        SourceTenant authority = new SourceTenant(
                event.scope().sourceId(), event.scope().tenantId());

        if (!allowedSources.contains(authority)
                || !event.scope().equals(current.scope())) {
            return Decision.REVIEW_SCOPE_OR_DATA;
        }

        if (event.sourceVersion() < current.sourceVersion()) {
            return Decision.SKIP_SUPERSEDED;
        }

        if (event.sourceVersion() > current.sourceVersion()) {
            return Decision.RELOAD_CURRENT_STATE;
        }

        if (current.intent() == Intent.CANCELLED) {
            return Decision.SKIP_CANCELLED;
        }

        if (!Objects.equals(event.effectiveAt(), current.effectiveAt())) {
            return Decision.REVIEW_SCOPE_OR_DATA;
        }

        if (now.isBefore(current.effectiveAt())) {
            return Decision.WAIT_UNTIL_EFFECTIVE;
        }

        return Decision.READY_FOR_SCOPED_REVOKE;
    }

    private static boolean validScope(Scope scope) {
        return scope != null
                && present(scope.sourceId())
                && present(scope.tenantId())
                && present(scope.subjectId())
                && present(scope.relationshipId());
    }

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-26T04:00:00Z");
        Scope original = new Scope(
                "hr-main", "tenant-a", "S1", "employment-old");

        Set<SourceTenant> authorities = Set.of(
                new SourceTenant("hr-main", "tenant-a"));

        LeaverEvent due = new LeaverEvent(
                "event-42", original, 42, now);
        CurrentIntent current = new CurrentIntent(
                original, 42, Intent.LEAVE, now);

        System.out.println("Current and due: "
                + evaluate(due, current, authorities, now));

        LeaverEvent future = new LeaverEvent(
                "event-43", original, 43, now.plusSeconds(3600));
        CurrentIntent futureIntent = new CurrentIntent(
                original, 43, Intent.LEAVE, now.plusSeconds(3600));

        System.out.println("Future effective time: "
                + evaluate(future, futureIntent, authorities, now));

        CurrentIntent cancelled = new CurrentIntent(
                original, 43, Intent.CANCELLED, null);
        System.out.println("Old event after cancellation: "
                + evaluate(due, cancelled, authorities, now));

        Scope newRelationship = new Scope(
                "hr-main", "tenant-a", "S1", "employment-new");
        CurrentIntent otherRelationshipIntent = new CurrentIntent(
                newRelationship, 1, Intent.LEAVE, now);

        System.out.println("Different relationship: "
                + evaluate(due, otherRelationshipIntent, authorities, now));

        LeaverEvent newer = new LeaverEvent(
                "event-44", original, 44, now);
        System.out.println("Event newer than snapshot: "
                + evaluate(newer, current, authorities, now));
    }
}
```

Expected output:

```text
Current and due: READY_FOR_SCOPED_REVOKE
Future effective time: WAIT_UNTIL_EFFECTIVE
Old event after cancellation: SKIP_SUPERSEDED
Different relationship: REVIEW_SCOPE_OR_DATA
Event newer than snapshot: RELOAD_CURRENT_STATE
```

In the example:

- Old events are not executed merely because their scheduled run time arrived.
- A version newer than the snapshot triggers reloading state rather than treating the event as sufficient on its own.
- Same subject with a different relationship cannot be substituted.
- Event and current intent must match in effective time.
- `READY_FOR_SCOPED_REVOKE` only permits proceeding to evaluate and execute the in-scope plan; it does not mean disabling every account of the subject.

This is a point-in-time check. Between checking and mutating, a new request may arrive. Real implementations need appropriate concurrency control, versioning, or fencing so stale tasks cannot bypass new changes.

The code also does not replace a task ledger: calling the same function twice can return the same `READY` result. Connectors still must handle retries safely and record per-task completion evidence.

## 11. Resources, workloads, and credentials formerly managed by the leaver

The leaver process must address both access termination and work continuity.

A scheduled job running under a personal token may stop after revocation. The proper approach is identifying a new owner and migrating to a managed workload identity if architecture requires; do not keep a leaver's token as an indefinite exception.

An independent service account may need to keep running, but must have an active owner or sponsor, purpose-scoped permissions, and managed credentials. Updating an owner name in a database is insufficient if the former employee still holds the secret or recovery path.

A handling checklist can be structured as:

| Resource | Decision required |
| --- | --- |
| Repo, project, or workspace | Authorized successor owner with sufficient permissions to receive |
| Scheduled job | Continue, swap execution identity, or stop cleanly |
| Personal OAuth connection | Revoke grant or re-issue under appropriate principal |
| Previously known shared secret | Whether rotation is needed, affected consumers, update evidence |
| Sponsored service account | New sponsor, permission scope, and expiration needing review |
| Business documents and data | Handover per allowed permissions and retention policy |
| Organizational devices or data | Handle per authorized management scope |

Revoking access cannot retrieve copies of data already downloaded earlier. Requirements involving devices, offline data, or investigations need corresponding processes and tools.

Do not assume blanket wiping or control of personal devices. Technical management scope and authorization for each action must be defined separately.

## 12. Suspension, deletion, and data retention are distinct decisions

Leaver does not mean immediately deleting the subject or all related data.

Keeping a suspended account may be necessary to preserve transaction references, audits, target mappings, or handover workflows. Keeping a record does not mean keeping access rights for the person who left the relationship.

Conversely, an account deleted in one place does not guarantee access is gone everywhere if local accounts, tokens, or standalone sessions remain.

Decisions should be separated:

```text
Ending access:
  block actions that no longer have a basis.

Ending accounts:
  suspend, archive, or delete in each system per contract.

Handling resources:
  transfer ownership, shut down jobs, or hand over necessary data.

Data retention and deletion:
  execute per approved policy for each data category.
```

Do not set a single retention period across all records, logs, mailboxes, and security evidence. Organizational rules and applicable requirements may vary.

If an authorized legal/data preservation hold is active, deletion operations must respect it. Read access to preserved data must remain restricted; "for investigation" does not automatically give every admin access to read everything.

When personal data is processed or deleted, a minimal reference may still be needed to avoid mistakenly re-issuing identifiers and to explain retained transactions. Reference design must have its own purpose, read permissions, and lifecycle.

## 13. Cancellations, reschedules, and re-hires

### 13.1. Cancelling a request before effective time

If a scheduled leaver is cancelled, schedulers and consumers must receive the new intent version. Deleting a job from the UI is insufficient if old messages sit in a queue or retry store.

A cancelled operation must be marked so late-arriving old events do not resurrect an expired revocation intent.

Do not rely on processing clocks to decide "last message wins." Old events can arrive late while newer sources were ingested earlier.

### 13.2. Changing timing while the workflow is running

If some permissions were already revoked before a timing change arrives, an authoritative decision on current desired state is needed.

Do not blindly undo all completed steps by default. Data or permissions may have changed, new security findings may have emerged, or target accounts may not support equivalent restoration.

Steps restoring permissions must pass current conditions. A workflow built to revoke does not automatically gain authority to re-grant every old entitlement.

### 13.3. Re-hiring or re-joining

A person may return under a new relationship. The organization may retain the old subject or issue new accounts per its model, but must distinguish relationship cycles and provision under the new basis.

Do not blindly restore all roles, tokens, grants, or exceptions from the previous stint. Current permissions must be computed from currently valid roles and approvals.

Previously revoked credentials must not become valid again solely because the account turns active. Links and authentication methods must go through designed issuance or recovery workflows.

A retry from an old leaver must never disable an account belonging to a new relationship. This is a key reason to carry clear relationship IDs, generations, or versioning on every task.

## 14. Completion criteria and handling partial failures

A workflow should only be closed against criteria pre-defined for its scope.

Example technical conditions:

| Component | Evidence required per contract |
| --- | --- |
| Central block | Control point applied to the right subject and scope |
| Sessions and grants | Revocable types processed; remaining validity limits known |
| Mandatory applications | Each target confirmed required state and effectiveness |
| Permissions | Entitlements slated to end no longer have valid bases |
| Personal credentials | Related tokens or keys processed within scope |
| Resources | Successor owner assigned or authorized shutdown/retention decision |
| Pending jobs | No stale jobs capable of unintended re-granting |
| Audit and exceptions | Outcomes, actors, timestamps, and remaining risks recorded |

Reading back a target field is one type of evidence; it is not always sufficient to prove open sessions are blocked. Criteria must match how applications actually enforce access.

If a mandatory application fails revocation, status should reflect the missing piece and assigned owner. Additional containment at other effective points within authorized scope may be required rather than merely continuing retries.

If the organization accepts a temporary exception, explicitly record remaining access scope, accountable person, expiration, and termination method. Never turn an exception into a "verified no access remaining" report.

Connector outages must not be used to keep permissions indefinitely by default. Yet a single target's failure does not mean deleting records to make reports look clean.

Processes must distinguish **task completed** from **desired access outcome achieved**. A finished API call may be only one step along the path to the outcome.

## 15. End-to-end example: employee leaving the organization

Assume S1 has:

```text
Relationship:
  employee of tenant-a.

Access paths:
  enterprise IdP;
  active session in the learning app;
  local account in a legacy tool;
  personal token for an automation.

Resources:
  owner of project P;
  sponsor of workload W.

Other relationship:
  personal learner outside tenant-a.
```

Illustrative plan:

| Phase | Task | What to verify |
| --- | --- | --- |
| Preparation | Confirm source, relationship, and timing | Authoritative intent, accurate mapping |
| Preparation | Find new owner for P and sponsor for W | Recipients have adequate permissions, no unintended scope expansion |
| Effective time | Block access for the enterprise relationship | Do not mistakenly disable independent personal account |
| Effective time | Revoke related sessions and grants | App enforces it; remaining validity window known |
| Effective time | Suspend legacy tool local account | No IdP-bypass path remains |
| Effective time | Handle personal automation token | Revoked or replaced with approved mechanism |
| Afterward | Transfer workload responsibility and related shared secrets | Former employee retains no secrets or admin access |
| Reconciliation | Check remaining permissions and tasks | No stale payloads auto-re-enabling account |
| Closure | Store evidence and any exceptions | Reported status accurately reflects outcome |

If the learning app blocked access while the legacy tool lost connectivity, the workflow must display the unconfirmed access gap. S1's personal account is not automatically deleted merely to simplify overall status.

If the new workload owner is not yet approved, S1's personal permissions are not kept indefinitely for that reason either. An authorized party must handle workload continuity under an appropriate permission model.

This example shows leaver is an outcome problem across multiple access paths and responsibilities, not merely flipping one status field.

## 16. Audit, operational metrics, and privacy

### 16.1. Recording by subject and impact

A technical event might include:

```json
{
  "eventType": "LEAVER_TARGET_VERIFIED",
  "workflowId": "leaver-workflow-8401",
  "sourceEventId": "leaver-event-8401",
  "tenantId": "tenant-a",
  "subjectId": "S1",
  "relationshipId": "employment-2024-071",
  "sourceVersion": 42,
  "targetSystem": "learning-app",
  "targetAccountRef": "target-user-071",
  "action": "SUSPEND_RELATIONSHIP_ACCESS",
  "result": "VERIFIED",
  "verifiedAt": "2026-11-26T04:00:08Z"
}
```

This is an illustrative record, not evidence that a real account was revoked.

Include the executing actor or service identity via related traces, policy version, and approval source references where needed. Detailed HR employment information need not appear in every connector log.

Do not log still-usable tokens, passwords, secrets, or full HR files. Operators of a target application may only need to know the relationship ended and which technical task to perform, without reading full HR separation reasons.

### 16.2. Measuring latency against meaningful milestones

Useful indicators include:

- Time from effective timestamp until blocking points apply.
- Time until mandatory applications confirm outcomes.
- Number of unprocessed access paths or targets.
- Number of stale tasks or events skipped because they were superseded.
- Prolonged retries, mapping errors, and connector permission errors.
- Number of resources lacking successor owners.
- Number of overdue or unreconciled exceptions.
- Accounts or grants discovered active after the workflow reported completion.

If events arrive late from the source, separate intake delay from internal processing latency. Never use the timestamp IAM received the event in place of the relationship's effective time to make metrics look better.

Target timeframes must be set by the organization per risk tier and access-path type. This lesson does not prescribe a universal SLA for every environment.

## 17. Practice scenarios

### Scenario A: leaving one tenant while keeping another

S1 leaves tenant A while remaining a valid member of tenant B.

**Expected outcome:** revoke permissions belonging to A per the ended relationship. Do not globally disable the account if the model and authority only cover ending membership in A.

### Scenario B: IdP blocked, app still open

Admin sees the account disabled at the IdP, yet an old application session can still read data.

**Expected outcome:** handle the application's session path and record effective latency. Disabling at the IdP is insufficient as evidence of complete revocation.

### Scenario C: stale event arrives after termination cancellation

Job version 42 is awaiting retry; new intent version 43 cancelled the leaver.

**Expected outcome:** the old job detects it was superseded. Do not execute merely because the event has a valid signature or its run time arrived.

### Scenario D: same email, new relationship

A person returns to work or an email is issued to someone else; an old task knows only the email.

**Expected outcome:** do not act by email. Stable mappings and relationship generations are needed to identify the target; ambiguous cases route to controlled handling.

### Scenario E: last app suffers connector failure

All other targets reached required state; one critical app remains unconfirmed.

**Expected outcome:** preserve completed revocations, record the gap, and manage per risk and assigned owner. Do not re-enable the central account or report false completion.

### Scenario F: automation running on personal token

Revoking the token stops a scheduled report.

**Expected outcome:** resolve operational identity and ownership of the automation. Do not use report continuity as a reason to keep a leaver's token indefinitely.

### Scenario G: stale profile update re-opens user

Consumer receives an `active=true` payload from before the leaver time.

**Expected outcome:** source and versioning rules prevent old tasks from reversing current intent. Never apply "last message wins" indiscriminately across all change types.

### Scenario H: returning to the organization

S1 receives a new relationship and requests restoration of old permissions.

**Expected outcome:** determine permissions from new bases and approvals; previously revoked credentials, grants, and exceptions do not revive automatically. Tasks from the old relationship do not act upon the new relationship cycle.

## 18. Questions to answer before deployment

The process must establish who may emit events, which relationships end, which timestamps govern effectiveness, and which identifiers locate accounts at each target.

For access, know which paths block new logins, which terminate sessions, grants, or credentials, which permissions stem from the ended relationship, and which local accounts exist outside the IdP.

For operations, have task states, deduplication, stale-event controls, closure criteria, owners for failed items, and evidence of actual enforcement.

For resources and data, have authorized successor owners, plans for workloads and related secrets, and separate retention or deletion policies.

The leaver process succeeds when permissions lacking a basis are handled within the right scope and on time per policy, while resources, still-valid relationships, and audit trails remain soundly governed.

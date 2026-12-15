# Identity update

## 1. Identity updates can alter access permissions

An employee transfers from Engineering to Finance, changes direct manager, and receives a new corporate email address. In the UI, these look like a few profile fields. In IAM, they can affect permission groups, approval chains, login methods, recovery channels, and data propagated to many applications.

**Identity update** is the process of modifying information or relationships attached to an existing identity while preserving the right subject, source authority, and related security conditions. The goal is to bring the system to an evidence-backed, traceable new state that is enforced wherever that identity is used.

An `UPDATE users SET ...` statement modifies a record at only one point. A complete update process must also answer: who can edit which field, what validation the new value requires, which permissions are affected, whether old sessions remain appropriate, and whether target systems have received the change.

In this lesson, the main example is an enterprise with a directory, IdP, HR system, and project portal. Field names, states, and workflows are illustrative designs; when integrating a specific protocol, apply the corresponding schema and requirements.

After this lesson, learners can:

1. Classify identity changes by their impact on display, authentication, and authorization.
2. Identify the sources authorized to update each attribute and relationship.
3. Protect sensitive changes such as recovery email or verified information.
4. Handle concurrent overwrites, duplicate events, and late-arriving stale data.
5. Track the application of changes to permissions, sessions, and target applications.

## 2. Distinguish mutable attributes from identifiers that must remain stable

### 2.1. Do not use mutable information to identify the subject

Full names, emails, and usernames can change. An internal identity needs a stable identifier within the chosen scope so account history, bindings, and permissions remain attached to the right subject.

For instance, changing `displayName` or email is not a reason to generate a new `identity_id`. Conversely, reassigning an email address to another person does not mean they inherit the history and permissions of its prior holder.

When updating, the server must identify the resource via an authoritative identifier, check the tenant, and verify caller permissions. An unpredictable ID does not replace access control checks.

### 2.2. Classify by how the data is used

| Change category | Examples | Impacts to consider |
| --- | --- | --- |
| Display and preferences | Display name, language, timezone | Data quality, UI impersonation risk, self-edit limits |
| Contact information | Email, phone number | Notifications, invitations, login, and recovery if used |
| Verified identity attributes | Verified name, date of birth, or core attributes per policy | Verification basis of the new value and whether assurance scope still holds |
| Organizational relationships | Department, manager, unit, contract type | Roles, groups, approval routes, and data scope |
| Resource relationships | Project, tenant, sponsor | Membership, indirect permissions, and revocation responsibility |
| Login bindings | IdP, issuer and subject, username if used for login | Subject identification, authentication paths, and mis-linking risk |
| Security components | Authenticators, recovery channels, account state | Account control, sessions, and recovery paths |

Sensitivity depends on **usage**, not just field name. `department` is display metadata in one application yet may govern financial data read permissions in another. A `manager` field can alter who approves privileged access requests.

Do not route everything through a single profile-edit endpoint with uniform permissions. Adding authenticators, switching IdPs, merging identities, or moving an account to another tenant usually requires dedicated workflows because they alter trust boundaries.

## 3. Specify authoritative sources per field

An identity may receive data from HR, the user, managers, IdPs, and connectors. "Last source to update wins" is a dangerous rule when sources hold different authorities.

An illustrative update matrix:

| Attribute or relationship | Authorized writer in example | How other sources are handled |
| --- | --- | --- |
| Preferred display name | User within policy limits | Do not allow this value to replace verified legal name |
| Employee status and department | Integrated HR | Requests from applications are only proposals to fix at source, not direct overwrites |
| Manager relationship | Authoritative org management source | Validate relationship, prevent self-management or disallowed loops |
| Primary work email | Directory or designated source | Self-editing restricted if enterprise-managed |
| Personal recovery email | Security flow for account owner | Do not accept from a general profile update API |
| Project permissions | Resource owner or approved policy | Department change is only an evaluation input, not a substitute for required approval |
| Verified status | Corresponding verification service or workflow | Client must not self-submit `verified = true` |

Write authority must be enforced on the server, per specific resource and field. A user allowed to edit their own display name must not be able to modify `tenant_id`, `account_status`, `role`, or data provenance by adding those fields to JSON.

If using PATCH with nested paths or filters, validate paths after parsing. An allowlist checking only top-level object names can miss nested security attributes.

For manual overrides, record the decision-maker, reason, scope, and expiration. Without defining override precedence, the next sync may silently revert it; or an indefinite override may permanently block the primary source from updating.

## 4. New values require their own verification basis

A previously verified attribute does not make subsequent replacement values automatically verified. When an email changes, the verification status of the old email must not be copied verbatim to the new address. When proofed information changes, define which checks must be re-executed.

NIST SP 800-63A-4 distinguishes self-updating non-core attributes from core attribute updates requiring validation; it also addresses change notifications and reporting unauthorized updates. When applying standards, cross-check the complete rules and exceptions for each attribute category. [NIST: Subscriber Account Maintenance and Updates](https://pages.nist.gov/800-63-4/sp800-63a/accounts/#subscriber-account-maintenance-and-updates).

In internal design, the following can be stored separately:

```text
Currently active value:
  current_value
  source
  checked_at
  check_method_reference

Proposed change:
  proposed_value
  requested_by
  request_version
  validation_state
  approval_state
  effective_at
```

Field names are illustrative only. Separating proposals prevents unverified values from being used for login, recovery, or authorization.

Not every change requires resubmitting full identity documents. If a user changes display name, format validation and edit authorization may suffice. If an attribute used as an identification basis changes, select checks that address the specific change rather than demanding unrelated data by default.

Users who lose control of an old verification channel need a pre-designed recovery or support path. Do not solve this by allowing sensitive checks to be skipped directly inside the update endpoint.

## 5. Plan changes before applying them

### 5.1. Compute meaningful deltas

Update inputs should be interpreted into specific changes after checking source, data type, and scope. Do not overwrite the entire profile just because the frontend sends back a stale read snapshot.

Clarify the semantics of:

- Attribute omitted from the request.
- Attribute set to `null` or empty string.
- Operation removing a value.
- Replacing an entire list versus modifying a single element.
- Value matching current value yet differing in source or verification state.

Semantics depend on the API and schema. Do not assume `null`, empty string, and delete operations are equivalent. For multi-valued lists like emails or groups, replacing the whole list could wipe out elements the caller has no authority to manage.

### 5.2. Determine downstream impact

A change plan can include:

| Work item | Example when employee transfers departments |
| --- | --- |
| Source data | Update department and manager from authoritative source |
| Effective condition | Apply at the official transfer timestamp, in defined timezone |
| Old permissions | Evaluate groups and roles granted due to old department |
| New permissions | Determine baseline permissions of new unit and required additional approvals |
| Separation of duties | Check whether holding both permission groups simultaneously is allowed |
| Sessions and tokens | Decide whether old permission context must be invalidated |
| Target systems | Update directory, groups, and relevant applications |
| Notification and audit | Record basis, timestamp, and accountable party |

Request time, business effective time, and target application time may differ. If scheduling a future update, re-verify relationships and state when the effective time arrives, as the request may have been cancelled or superseded.

An update approved for department B does not authorize updating to department C. Approval must bind to the reviewed change content and version.

## 6. Controlled update workflow

```mermaid
flowchart TD
    A["Receive update proposal"] --> B["Check caller, tenant, and field-level permissions"]
    B --> C["Read current profile and version"]
    C --> D["Validate source and new value validity"]
    D --> E["Compute data, permission, and security context changes"]
    E --> F{"Sufficient verification and approval?"}
    F -->|"No"| G["Hold proposal in pending state"]
    F -->|"Yes"| H["Re-check conditions and write with version control"]
    H --> I["Write audit and sync intents"]
    I --> J["Apply impacts to permissions, sessions, and target systems"]
    J --> K["Reconcile desired state with observed state"]
    K --> L{"Completion conditions satisfied?"}
    L -->|"No"| M["Track missing items and handle residual risk"]
    L -->|"Yes"| N["Mark complete and notify"]
```

The workflow must re-check conditions at commit or application time, not only when the user opens the form. While awaiting verification or approval, the caller could lose authority and the target account could be suspended.

The pseudocode below illustrates internal processing, not a complete implementation:

```text
applyIdentityUpdate(caller, tenant, request):
    authenticateCaller(caller)
    authorizeObjectAndFields(caller, tenant, request)
    validateRequestSemantics(request)

    begin transaction:
        current = loadCurrentIdentity(tenant, request.identityId)
        requireExpectedVersion(current, request.expectedVersion)
        requireCurrentStateAllowsThisUpdate(current, request)
        requireSourceAuthorityForEachField(caller, request, current)

        proposed = buildProposedState(current, request)
        plan = evaluateDataAndSecurityImpact(current, proposed)

        requireValidationAndApprovalsMatch(plan, request)
        recheckCommitConditions(caller, current, plan)

        saveWithVersionGuard(proposed, current.version)
        recordSecurityEffectsRequired(plan)
        appendAuditRecord(caller, current, plan)
        appendSynchronizationIntents(plan)
    commit transaction

    return updateResultWithPendingEffects(plan)
```

Abstract checks need concrete rules. For instance, a suspended account may still allow HR to update administrative info, yet that operation must not clear suspension or restore login paths. Never use a blanket rule like "on update, set active."

All side effects outside the transaction must be tracked separately. Only return overall completion status once there is evidence for the conditions the service commits to completing.

## 7. Preventing concurrent overwrites and stale data application

### 7.1. Optimistic concurrency prevents lost updates

Suppose two people read profile version 18. A manager edits project relationships, while the employee edits display name. If both submit the full profile and the system simply overwrites, the later request can wipe out the earlier change.

One control is requiring an expected version. The write succeeds only if the current version still matches; otherwise, the caller re-reads and recomputes changes. At the storage layer, check-and-write must be atomic.

Do not blindly retry the exact old snapshot after a conflict. For security changes, re-read the new state, re-verify caller authority, and recompute impact. Field-level merging can fit independent data, but should not auto-merge tightly coupled values like role and tenant.

### 7.2. Source version and profile version solve two problems

- **Internal profile version** detects whether someone wrote changes since read time.
- **Source version or sequence number** determines which event is newer within the source's defined scope.

If HR emits event 28 and event 27 arrives late, the system must not revert the department to the old value simply because event 27 was received later. Nor should an HR version number be compared directly against a directory version number as if they shared the same scale.

Maintain separate progress watermarks per source, object, and data stream as needed. When a source resets sequence numbers or changes event emission mechanisms, handle it per integration contract; do not blindly treat all lower numbers as permanently invalid.

### 7.3. Idempotency does not replace ordering controls

Reprocessing the same valid update request should not send endless duplicate notifications, create multiple approval tasks, or add duplicate memberships. Request IDs scoped to tenant, caller, and operation can be combined with consumer deduplication.

However, two distinct events can still carry newer and older data for the same person. Idempotency only identifies duplicate requests; version policy and source authority decide which data is applied.

## 8. Sensitive example: updating email and recovery channels

Email can be used for display, contact, username, receiving invitations, and recovery. Changing an address may require multiple distinct decisions; do not assume one email field represents all those purposes.

### 8.1. Keep proposed and active addresses separate

An illustrative recovery email change flow:

1. Verify the requester has authority, an active session, and sufficiently fresh authentication evidence per policy.
2. Record the new address in a pending state; do not use it for account recovery yet.
3. Confirm control of the new address using a mechanism designed for that purpose.
4. Perform additional checks or approvals if required by the risk profile.
5. Re-check that the proposal remains valid and un-superseded; apply the change via version-controlled update.
6. Handle pending tokens, old channels, sessions, or related grants per policy and send appropriate notifications.

Confirmation tokens must bind to the account, tenant, purpose, and exact email proposal; have an expiration; and be single-use. If the user switches to another proposed address, the token for the old proposal must not apply to the new address.

Merely opening a link via HTTP GET should not finalize sensitive changes. Email scanners may automatically fetch links; changing state requires an explicit confirmation step and server-side checks.

### 8.2. Do not let an untrusted channel replace the entire basis

If an attacker holds a stolen session and can swap the recovery email merely by confirming their own new mailbox, they can shift account control to a channel they hold. Therefore, confirming the new address must be paired with authority checks and appropriate authentication for the existing account.

Notifications sent to previously configured channels help detect unauthorized updates, though notification alone does not replace preventive controls. When the old channel is suspected compromised or inaccessible, route to a controlled recovery workflow rather than bypassing all conditions.

### 8.3. Changing email is not transferring identity

With OIDC, subject linking relies on verified `iss` and `sub` within a trusted context, not on email. Emails can change or be reassigned; changing this value does not allow merging two accounts. [OpenID Connect Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Changing username also requires checking uniqueness and old aliases. If retaining an alias, define whether it still works for login or only for display or mail delivery. If reassigning an alias to someone else, ensure old mappings do not continue pointing to the prior owner's data.

## 9. Attribute updates must trigger permission re-evaluation

### 9.1. Distinguish source data from derived permissions

For example, HR updates `department = FINANCE`. Policy may derive a baseline Finance permission group, yet that does not automatically grant expense approval or system administration rights.

RBAC can map a business role to a permission set; ABAC can use department, project, and relationship status attributes. Every input needs an authoritative basis. Allowing users to edit attributes used by policy for granting permissions can become an indirect privilege escalation path.

For a change, determine:

```text
Existing permissions from current policy and relationships
Required permissions per new state
Permissions to remove
Permissions retainable due to an independent valid basis
Permissions requiring approval before addition
Permission combinations disallowed from existing simultaneously
```

Do not strip every permission just because one attribute changed, nor retain all old permissions merely to avoid disruption. Know the basis for each permission: department group, project approval, time-bound exception, or direct assignment.

### 9.2. Control the overlap window with both old and new permissions

If a transfer results in two mutually exclusive permission groups, the design may require confirming revocation of conflicting permissions before opening new ones. Non-conflicting permissions may follow a different order if policy accepts it.

A handover exception must specify the approver, scope, duration, and termination method. Do not turn "temporarily retain old permissions" into an indefinite default.

If old permissions have not yet been revoked in a critical application, handle it according to risk: block adding new permissions, restrict access at effective enforcement points, or escalate per procedure. Do not mark success simply because the department attribute changed in the directory.

## 10. Sessions, tokens, and caches may still hold stale state

After an identity update, systems may retain copies of data in application sessions, JWTs, authorization caches, or pre-synced groups. Permissions in the updated database are not automatically reflected immediately in every decision.

An already-issued access token does not alter its contents when a department or role changes. A refresh token also does not guarantee permissions are recalculated accurately unless new token issuance reads and applies current policy.

Enforcement options must be chosen based on architecture and latency requirements:

| Approach | Conditions and limits to understand |
| --- | --- |
| Check current state or permissions on API calls | Enforcement point must have sufficiently fresh data and handle lookup errors |
| Short-lived tokens | Limits stale token usage window per configuration, though a window still exists |
| Revoke related sessions or grants | Must know revocation scope and which systems actually enforce it |
| Permission version or security change watermark | Services must compare against sufficiently fresh server state; adding a claim alone has no effect |
| Invalidate or update caches | Must identify which caches, key scope, and what happens if refresh messages are lost |

There is no need to force everyone to re-authenticate just for changing display language. However, when reducing critical permissions, changing recovery channels, or changing login bindings, explicitly decide which sessions and tokens remain trusted.

Logging out at the IdP does not prove all application sessions have ended. Clearing cookies in one browser does not mean tokens on other devices or clients are revoked. The update record must log the required security effects and actual outcomes rather than merely writing "logged out."

## 11. Syncing updates with SCIM

SCIM describes attribute characteristics such as mutability, uniqueness, and returnability. Connectors must use the actual schema; fields writable per schema must still pass caller authorization. [RFC 7643: Attribute Characteristics](https://www.rfc-editor.org/rfc/rfc7643.html#section-2.2).

SCIM PATCH uses `add`, `remove`, and `replace` operations; atomicity applies to a single request on a single resource. ETag and `If-Match` support versioning when implemented by the service provider. Verify target support before relying on these mechanisms. [RFC 7644: PATCH](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5.2), [Versioning Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.14).

The example below updates the display name of a known resource. Values are hypothetical; the ETag must be obtained from actual server responses, not guessed from field names:

```http
PATCH /scim/v2/Users/user-demo-042 HTTP/1.1
Host: directory.example
Content-Type: application/scim+json
Accept: application/scim+json
If-Match: "version-demo-18"

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "displayName",
      "value": "New Display Name"
    }
  ]
}
```

The example omits integration credentials. Real integrations must authenticate the connector, authorize it, and constrain tenant and writable fields.

On version condition errors such as `412 Precondition Failed`, the connector must re-read and evaluate the change rather than resending the old payload verbatim. Do not use PUT with an incomplete snapshot without understanding the target API's replacement rules and handling of omitted attributes. [RFC 7644: Modifying Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5), [Error Response Handling](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.12).

A successful PATCH on a User does not mean all Groups, application sessions, and other systems have updated. Operations on other resources and application-side effects must be tracked separately.

Do not alter SCIM `id` to rename a user. Target account mappings must remain bound to the same resource; if the real goal is changing subjects or moving trust domains, use a dedicated workflow.

## 12. Distributed synchronization and completion state

An identity record may update successfully in IAM while the finance application connector is failing. Distinguish **desired state**, **observed state**, and **missing security effects**.

An illustrative tracking model:

| State | Meaning |
| --- | --- |
| REQUESTED | Proposal received, not yet concluded as applied |
| VALIDATION_PENDING | Waiting to verify values or source |
| APPROVAL_PENDING | Waiting for approval matching the change |
| IDENTITY_APPLIED | Internal data written; not yet proving all effects are complete |
| EFFECTS_PENDING | Permissions, sessions, or target systems not yet fully applied |
| PARTIAL_FAILURE | Partially applied, partially requiring error handling |
| COMPLETED | Completion criteria defined for the request have been satisfied |
| CANCELLED_OR_SUPERSEDED | Proposal cancelled or replaced by another request |

State names must have consistent definitions. `COMPLETED` needs explicit criteria: which targets are mandatory, observed data freshness, and which security effects must be confirmed.

Sync intents can be recorded with internal changes via a transactional outbox. Consumers handle duplicates safely, store target mappings, and reconcile against desired state. Outbox keeps event emission intent consistent with the local transaction, yet does not put all target systems into a shared transaction.

When retrying an old task, verify whether it remains appropriate for current state. A command adding a group for a new department must not execute after the employee has been suspended and the command invalidated by newer state.

Periodic or event-driven reconciliation detects data drift and manual out-of-band updates. Detecting a discrepancy does not automatically mean overwriting it: apply authoritative source rules and honor active exceptions.

Rollback must also be a decision checked against current time. If update A partially fails and then a valid change B occurs, do not write back the entire pre-A snapshot to "undo," as doing so can erase B or restore permissions no longer allowed.

## 13. End-to-end example: department transfer and email change

Suppose an employee with `identity_id = identity-demo-042` is in Engineering. HR sends a transfer to Finance, while the user simultaneously requests a recovery email change.

| Scenario | Correct handling in example design | Risk if handled like a routine profile edit |
| --- | --- | --- |
| HR sends version 28 department change | Check authority, effective time, and compute permission plan | Only changes display string, keeping all old permissions |
| User changes display name | Allow only permitted field, keep identifier and HR basis | Overwrite with stale snapshot, losing the new department |
| HR event version 27 arrives late | Ignore stale data per source ordering contract | Reverts employee to old unit and may re-add old groups |
| New policy requires removing an Engineering group | Revoke based on grant basis; confirm effect at required targets | Removed only in directory while app still uses old cache |
| Employee proposes new recovery email | Hold in pending state, authenticate appropriately, and verify new value | Lets new email receive recovery immediately on save |
| Employee submits a different proposed email | Supersede old proposal per policy; old token cannot apply to new proposal | Token for previous address completes an unrelated change |
| Finance connector is failing | Record missing portion state and apply risk-based restrictions | Reports complete while old permissions or stale data remain active |
| Account suspended while update tasks are pending | Re-check state; do not allow update task to reopen account | Consumer writes `active = true` from stale payload |

Throughout this sequence, the internal identifier stays bound to the same subject. Each proposal carries its own source, version, and scope; permissions are never decided from self-asserted attributes.

## 14. Auditing, privileges, and operational criteria

### 14.1. Log enough to explain decisions

An audit event should indicate the requesting person or service, target identity and tenant, changed field groups, source, before-and-after versions, effective time, policy, related approvals, and sync outcomes.

Before-and-after values can be sensitive. General logs should not contain passwords, confirmation tokens, MFA secrets, full documents, or unnecessary full identifiers. Use reference IDs, appropriate masking, and access controls aligned with investigation purposes.

Notifications should reflect reality: proposal received, value pending verification, internal data changed, or all effects completed. Users must have a way to report unauthorized changes and receive support for inaccurate data.

### 14.2. Separate sensitive administrative actions from profile edits

Changing tenant owners, administrative accounts, sponsors for critical identities, or IdP federation configurations can alter control over many accounts. These operations require specific authorization, appropriate authentication, approval when needed, and audit trails.

For workloads, changing owner, environment, or purpose can alter trust boundaries. Do not allow a metadata edit task to move a workload from testing to production with its old permission set. Credential or trust binding changes must follow appropriate workflows rather than being treated like editing a display name.

### 14.3. Measure actual effectiveness of updates

Useful indicators include time from effective change to old permissions ceasing to apply, overdue pending verifications, version conflicts, ignored stale data, prolonged connector errors, and discrepancies found via reconciliation.

A successful HTTP response does not prove a safe update. Completeness must be judged by the outcomes the service must control: right data, right permissions, right sessions, and right subject at relevant enforcement points.

Before deployment, clarify who can edit each data type, how new values are validated, which versions are accepted, which permissions must be re-evaluated, which effects must apply immediately, and who handles un-synced portions. Those answers turn identity update into an evidence-based, traceable lifecycle process.

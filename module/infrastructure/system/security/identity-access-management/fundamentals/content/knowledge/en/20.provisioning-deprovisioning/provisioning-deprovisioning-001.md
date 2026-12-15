# Joiner process — Identity onboarding and access provisioning for newcomers

Linh is scheduled to start working at an enterprise on Tuesday morning. The operations team may create accounts a few days in advance, but that does not mean Linh should immediately gain access to internal documents. At the same time, waiting until the first minute of the first workday to prepare every account can leave Linh without the tools needed to begin working.

**Joiner process** is the IAM process for onboarding a new subject into a system-usage relationship: validating the request source, identifying the right subject, determining required permissions, preparing accounts and authentication mechanisms, and enabling usage under the right conditions and at the right time.

In a human resources context, a joiner is typically a new employee. A similar process can also serve contractors, partners, or a new collaboration engagement, with different confirmation sources and conditions. Joiner is not merely creating a user row, sending a welcome email, or copying the permissions of a peer in the same team.

## 1. Objectives of the joiner process

After this lesson, you can:

- Distinguish account preparation, activation, authentication setup, and authorization.
- Identify authoritative inputs and the parties responsible in the process.
- Design baseline access following the least privilege principle and separate permissions that require additional approval.
- Organize pre-start-date states and conditions for permitting business access.
- Handle duplicate jobs, partial failures, start-date changes, and onboarding cancellations.
- Verify that the newcomer has the exact required capabilities in mandatory target systems.

A sound process simultaneously achieves three goals: the right person receives the account, the right approved permission set is granted, and the effective timing is accurate. Provisioning speed is meaningful only when these three conditions are ensured.

### 1.1. Related but distinct activities

| Activity | Direct outcome | Does not by itself prove |
| --- | --- | --- |
| Confirm HR/engagement relationship | A valid business request exists | The right account recipient has been linked |
| Create subject | An internal identifier exists | Business sign-in is already permitted |
| Provisioning | An account or relationship exists at the target | The recipient has completed authentication setup |
| Enrollment/binding | An authenticator is bound to the right account | All permissions have been approved |
| Activation | Usage is permitted within a defined scope | All actions are permitted |
| Authorization | Actions are permitted on specific resources | Access exists for all other resources |
| Readiness verification | Mandatory capabilities have been confirmed | All optional applications are also ready |

## 2. Responsibilities and authoritative sources

### 2.1. Who is responsible for each decision?

| Participant | Responsibility in the example |
| --- | --- |
| HR source or partner manager | Confirms the relationship, organizational unit, effective date, and changes/cancellations |
| Manager or authorized sponsor | Confirms business need within the delegated scope |
| Application/data owner | Defines and approves permissions requiring their authority |
| IAM service | Normalizes identity, enforces policy, orchestrates, and retains evidence |
| Connector/provisioning worker | Applies authorized work to the right target object |
| Newcomer | Completes required account claiming and authentication setup steps |
| Support/operations team | Handles errors and exceptions according to authorized procedures |

A direct manager does not necessarily have authority to approve every privilege in every system. Having technical permission for a connector to create a User does not mean it can autonomously decide to grant an administrative role.

### 2.2. The request source must match the identity type

Employees may come from HR; contractors may come from an engagement management process; partners have an internal sponsor. Which sources are accepted and who may assert attributes must be a governed choice.

Do not treat a self-registration form as proof that the sender belongs to the enterprise. Verifying an email address alone also does not prove that the person has an employment relationship or needs access to internal data.

### 2.3. Field authority and entitlement authority

HR may confirm a department, but a department does not automatically grant signing approval, payroll viewing, or production administration permissions. Organizational fields provide context for policy; specialized permissions require corresponding conditions and approvals.

If a newcomer is allowed to edit their own display name, that should not allow them to edit `tenantId`, roles, the manager used for approvals, or the effective date. Profile editing permissions must be separated from permissions that alter entitlement data.

## 3. Input model and identity linking

### 3.1. What information does a joiner request need?

Example of an internal record after intake:

```json
{
  "joinerRequestId": "joiner-901",
  "tenantId": "tenant-a",
  "sourceSystem": "hr-a",
  "sourceRecordId": "worker-901",
  "engagementId": "engagement-31",
  "subjectId": "subject-linh",
  "relationshipType": "employee",
  "departmentId": "dep-finance",
  "managerSubjectId": "subject-manager-18",
  "effectiveFrom": "2026-12-01T09:00:00+07:00",
  "sourceRevision": "hr-record-184",
  "accessPlanRevision": 7,
  "status": "APPROVED"
}
```

This is an illustrative design schema, not a mandatory protocol payload. The IDs are for explanation only. `subjectId` has been assigned or linked through an identity check step; it is not an arbitrary value chosen by the invitation recipient.

`sourceRevision` references the source state under the source's contract. `accessPlanRevision` manages the version of the internal access plan. The two values cannot be directly compared with each other.

### 3.2. People, work relationships, and accounts are distinct objects

A person may return to an enterprise, hold multiple engagement periods, or participate in multiple tenants. A new work relationship does not necessarily require creating a brand-new person record, nor does it automatically allow reusing an old account in an arbitrary manner.

Distinguish between:

- A stable subject used to identify the principal in the system.
- An engagement or assignment describing the current relationship and its duration.
- Target accounts as local objects in each application.
- Login identifiers as names used for lookup or sign-in, which may change per policy.

NIST SP 800-63A-4 describes subscriber accounts as having a unique identifier and a record of associated authenticators. This lesson uses the principle of stable identifier management to explain design; the illustrative process does not by itself claim to satisfy all NIST requirements. [Source: NIST — Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).

### 3.3. Correlation must be clear before granting access

Two profiles sharing the same email or name are not enough to auto-merge. Email addresses can be recycled; an existing account may belong to a different person or a different authoritative source.

If a target account with the same name is detected, the next step is to verify correlation and the authority to take over management of that account. Do not overwrite passwords, SSO links, or roles just to prevent user creation from reporting a duplicate error.

Mappings should explicitly record the tenant, source domain, source ID, internal subject, target, and target account ID. These links must be durably stored to handle retries, name changes, or personnel changes.

## 4. Verifying business preconditions before preparation

### 4.1. Minimum input conditions per policy

A policy may require an authenticated source, an accepted relationship, a valid tenant, a clear start time, and an authorized approver. For certain identities, an end time, sponsor, or verified organizational details may also be required.

When mandatory data is missing, the request should remain in a waiting or action-required state. Do not fill in a dummy manager, an overly broad department, or a start time of "right now" just to complete provisioning.

### 4.2. Identity verification to the required assurance level

HR confirming that someone will work does not mean IAM has proven the person claiming the invitation is that exact subject. The verification level and account-claiming channel must fit the threat model and the types of permissions being granted.

In an organization using federation, the flow may rely on a trusted configured IdP and a proper subject binding. Do not auto-link by email from an unauthorized issuer or accept arbitrary partner tenants.

### 4.3. Conditions can change while the process is running

Start dates may be pushed back, job offers may be rescinded, or the approved permission set may change. A decision valid at intake is not sufficient to activate an account days later without re-checking.

The current desired state and relevant revisions must be maintained. Stale data must not resurrect a superseded plan simply because an event arrived late.

## 5. Building the access set based on job needs

### 5.1. Baseline permissions and separately approved permissions

An access plan for Linh might include:

| Capability | Basis in the example | Additional conditions |
| --- | --- | --- |
| Employee portal | Valid employee relationship | Correct tenant, effective time reached |
| Team shared documents | Accepted department assignment | Restricted scope and data classification |
| Create own expense requests | Approved basic functional permission | Only data within allowed scope |
| Approve expenses | Separate business role | Approval authority, limits, and separation of duties |
| Production administration | Separate privileged need | Privileged access process, time limit, and corresponding authentication requirements |

Categorizing access this way prepares the necessary tools without turning onboarding into default administrative access.

### 5.2. Do not copy a colleague's permissions verbatim

Someone with the same job title may hold temporary permissions, unrevoked historical access, or permissions from another project. Copying everything carries those anomalies over to the newcomer.

Role-function or assignment-based templates are better governed than a random permission snapshot. Templates still require versioning, owners, applicability rules, and review when the organization changes.

### 5.3. Approvals must be bound to a specific plan

An approval should specify the approver, approved permissions/scope, target subject, duration if any, and the associated policy or access plan version. Do not use a generic "approved" checkbox to later grant extra permissions outside what was reviewed.

If a plan changes in a way that affects access, determine which parts must be re-evaluated or re-approved. Changing a display name does not necessarily carry the same impact as adding transaction approval rights.

Separation-of-duties constraints must be checked before granting sensitive combinations. Successful onboarding does not automatically permit one person to both create and self-approve work prohibited by policy.

### 5.4. Record grant reasons to prepare for subsequent lifecycle stages

Every automatically created role or membership should carry a basis such as an assignment, rule, or approval decision. When Linh transfers teams or ends the engagement, IAM can recompute access from still-valid reasons.

If the system only records "Linh is a member of Finance" without knowing why, later mover/leaver processes will struggle to distinguish baseline permissions from a still-valid exception.

## 6. Organizing states and dependencies

### 6.1. Do not use a single flag for all of onboarding

A joiner record may simultaneously hold these states:

```text
Business request: approved
Subject: prepared, business access not yet allowed
Authentication setup: waiting for user completion
Application A: account created in restricted mode
Application B: awaiting retry due to connection error
Business effective time: not yet reached
```

Collapsing all of this into `onboardingComplete=true/false` makes it hard for operations to know which condition is blocking the newcomer. It also makes it easy to mistake creating one account successfully for readiness of the entire flow.

### 6.2. General flow

```mermaid
flowchart TD
    A[Receive request from authorized source] --> B[Verify relationship and link identity]
    B --> C[Determine, evaluate, and approve access plan]
    C --> D[Prepare accounts and provisioning jobs]
    D --> E[Recipient completes required setup steps]
    E --> F{Current conditions and effective time met?}
    F -->|No| G[Wait or resolve missing parts]
    G --> F
    F -->|Yes| H[Allow usage within approved scope]
    H --> I[Verify capabilities in mandatory targets]
    I --> J[Hand over and monitor post-onboarding]
    C --> K[Cancel or modify per authorized decision]
    D --> K
    E --> K
```

This diagram is an illustrative model and does not force every organization to implement one exact technical sequence. Some steps can run in parallel, but security dependencies and effective-time conditions must be preserved.

### 6.3. Pre-start-date setup requires a separate scope

An enterprise may allow newcomers to read orientation materials, check devices, or enroll authenticators before their start date. This flow requires a scoped setup session or permission and must not implicitly grant read access to business data repositories.

An existing account or claimed invitation does not by itself bypass the start-date condition. Conversely, when the start date arrives and a mandatory step is still missing, do not skip that step just to hit a "day-one readiness" metric.

## 7. Preparing accounts in each target system

### 7.1. Creating accounts with clear state and mapping

Each target requires a tracked job: create or link the account, assign managed attributes, establish approved relationships, and set the disabled/enabled usage state.

An illustrative SCIM request, assuming the target supports a prepared state that disallows usage:

```http
POST /scim/v2/Users HTTP/1.1
Host: document-app.example.com
Authorization: Bearer <authorized-provisioning-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "connector-a:subject-linh",
  "userName": "linh@example.com",
  "displayName": "Linh",
  "active": false
}
```

SCIM defines resource creation via POST to the resource type's endpoint. `active` on a User is an administrative status with specific meaning determined by the service provider, so target behavior must be verified before using it for preboarding. [Source: RFC 7644 — Creating Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.3), [RFC 7643 — User Attributes](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1).

The payload above does not assign a shared password or an admin role. After the target creates the resource, the connector must record the target-issued ID and corresponding mapping. `externalId` in the example belongs to the connector's management domain and is not proof of authority to take over any pre-existing account.

### 7.2. Pre-existing accounts must be verified before taking over management

If the target reports that a username already exists, do not automatically reset that account or bind SSO to Linh. You must know which subject it belongs to, which source owns it, and whether a valid linking process applies.

When a conflict is detected, keep the job in an action-required state. Do not switch to another login name and silently create two identities for the same subject if that violates the system's model.

### 7.3. Readiness per target

Targets may differ in pre-creation capabilities, license provisioning timing, inactive states, and permission assignment methods. The access plan must distinguish mandatory systems from optional ones or those awaiting separate approval.

Receiving a success response from a provisioning API is only evidence for that specific step. You must know that the account, entitlements, and required dependencies actually exist at the target before reporting that capability as ready.

## 8. Account claiming and secure authentication setup

### 8.1. An invitation is a purpose-limited capability

An invitation may allow the recipient to initiate account claiming or authenticator setup. It should not by itself allow switching tenants, choosing roles, changing the target subject, or bypassing start-date conditions.

Invitation records should be bound to a specific subject, tenant, joiner request, purpose, and expiration. The secret value must be generated using a suitable random source, protected in storage and transit, single-use per contract, and revocable when the request is no longer valid.

OWASP describes principles of random, expiring, single-use, and securely stored tokens for password recovery flows. Those principles can be referenced when designing invitations, though joiner still requires its own business conditions and constraints; this is not a claim that OWASP defines the entire joiner process. [Source: OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### 8.2. Opening a link should not itself grant business access

Email scanners or browsers may visit links before the recipient does. The flow should use the page-open step to render and initiate the appropriate workflow, while security state changes require a protected confirmation action alongside server-side condition checks.

HTTP defines safe methods with essentially read-only semantics, under which GET is not a request to perform a business state transition such as activating an account. Activation endpoint design must align with those semantics. [Source: RFC 9110 — Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

Do not assume simply moving the operation to POST is sufficient: you must also validate the token, current request state, setup session, anti-request-forgery protections per the application model, and authority to act on the right account.

### 8.3. Authenticators must be bound to the right account

The flow may require setting a password, registering a security key, or another method per policy. If MFA is required, the corresponding registration and verification steps must be completed; merely displaying a QR code or device name does not prove an authenticator was successfully bound.

NIST SP 800-63B-4 defines authenticator binding as establishing the association between a specific authenticator and a subscriber account. The account must maintain necessary information about bound authenticators and related lifecycle events. [Source: NIST — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

Do not send the same default password to multiple people. Do not ask newcomers to send passwords or MFA codes to support so they can "activate on their behalf." Support must go through an authorized workflow with appropriate evidence and limits.

### 8.4. Distinguish channel evidence from identity evidence

Receiving an email or entering a code can prove control of a channel within that protocol's scope. It does not by itself prove an employment relationship, real-world identity proofing level, or approved access.

If the recipient reports a wrong contact channel or lost control, handle channel changes through an appropriate verification procedure. Do not simply resend the invitation to a new address supplied by an arbitrary caller.

### 8.5. Enrollment and recovery have different conditions

Someone who loses an authenticator after onboarding should not reuse an old invitation to add a new authentication method. The invitation may be expired, already consumed, or tied to an ended engagement.

Recovery requires its own policy and evidence. Having a historical joiner record does not replace proving current account control.

## 9. Activating at the right time and under current state

### 9.1. Conditions must be evaluated at execution time

A decision to permit business usage may require:

```text
+ The current source still accepts the corresponding relationship
+ The request is not cancelled and no security restriction applies
+ The identity is properly linked per policy
+ The executing access plan has a valid approval
+ Mandatory setup steps for this scope are complete
+ The permitted usage time has arrived
+ Evidence and context used for evaluation remain acceptable
```

This is an illustrative condition set. An organization may permit access to setup functions before business eligibility is met, but that scope must be represented separately.

Start dates must have clear timezones and semantics. For example, `2026-12-01T09:00:00+07:00` corresponds to `2026-12-01T02:00:00Z`; that is the same instant, not two different activation schedules.

### 9.2. Java example for an activation condition gate

This snippet only evaluates a server-verified snapshot. It does not read HR, send invitations, create users, or replace caller authorization checks.

`relationshipEligible` in the example means the current source accepts the relationship for activation when other conditions and time are met; it does not mean the account is immediately allowed access. `approvedAccessPlanRevision` must match the plan currently being executed.

```java
import java.time.Instant;
import java.util.UUID;

public final class JoinerActivationGate {
    public enum Result { READY, WAIT, REJECT }
    public record Decision(Result result, String reason) {}

    public record Snapshot(
            UUID tenantId,
            UUID subjectId,
            boolean relationshipEligible,
            boolean cancelled,
            boolean securityHold,
            boolean identityLinked,
            boolean mandatoryEnrollmentComplete,
            long desiredAccessPlanRevision,
            long approvedAccessPlanRevision,
            Instant startsAt,
            Instant evidenceConfirmedAt,
            Instant evidenceUsableUntil) {}

    public static Decision evaluate(Snapshot input, Instant now) {
        if (input == null || now == null || input.tenantId() == null
                || input.subjectId() == null || input.startsAt() == null
                || input.evidenceConfirmedAt() == null
                || input.evidenceUsableUntil() == null
                || input.desiredAccessPlanRevision() <= 0) {
            return new Decision(Result.WAIT, "INCOMPLETE_CONTEXT");
        }
        if (input.cancelled()) {
            return new Decision(Result.REJECT, "JOINER_REQUEST_CANCELLED");
        }
        if (input.securityHold()) {
            return new Decision(Result.REJECT, "SECURITY_HOLD");
        }
        if (!input.relationshipEligible()) {
            return new Decision(Result.REJECT, "RELATIONSHIP_NOT_ELIGIBLE");
        }
        if (now.isBefore(input.evidenceConfirmedAt())
                || !now.isBefore(input.evidenceUsableUntil())) {
            return new Decision(Result.WAIT, "REFRESH_EVIDENCE");
        }
        if (!input.identityLinked()) {
            return new Decision(Result.WAIT, "IDENTITY_NOT_LINKED");
        }
        if (input.approvedAccessPlanRevision()
                != input.desiredAccessPlanRevision()) {
            return new Decision(Result.WAIT, "CURRENT_PLAN_NOT_APPROVED");
        }
        if (!input.mandatoryEnrollmentComplete()) {
            return new Decision(Result.WAIT, "ENROLLMENT_INCOMPLETE");
        }
        if (now.isBefore(input.startsAt())) {
            return new Decision(Result.WAIT, "BEFORE_EFFECTIVE_TIME");
        }
        return new Decision(Result.READY, "ACTIVATION_CONDITIONS_MET");
    }
}
```

The code uses modern Java records and example-defined states. Data bound directly from a request does not become trustworthy simply because it has the `Snapshot` type; the IAM layer must control how it is constructed.

`READY` means the conditions in the snapshot are satisfied at evaluation time. It does not prove every target account is ready or that no changes occurred afterward.

### 9.3. Writing state transitions must control concurrency

Between evaluation and writing the active state, the request could be cancelled or the plan could change. The write path must be tied to current versions/conditions and appropriate transaction boundaries or coordination mechanisms.

An old scheduled job must not activate an account based on a payload stored days earlier. It must re-check the current start date, intent, approvals, restrictions, and required conditions.

If the HR source or policy store is a replica, acceptable freshness and change-delivery mechanisms must also be defined. The Java helper does not by itself guarantee the system already knows about a recent change not yet synchronized to it.

## 10. Orchestrating provisioning in a distributed system

### 10.1. Each target has its own job state

A joiner request may include creating accounts in a directory, email, a document app, and a business app. Success at one target does not make the remaining targets succeed automatically.

Store jobs, desired state, attempt counts, errors, mappings, and outcome evidence per target. States such as pending, sent, outcome unknown, intervention required, and verified must be distinguished.

### 10.2. Idempotency for requests and side effects

A re-delivered HR event must not create extra subjects or accounts for the same managed relationship. Request identification keys, correlation, and appropriate data constraints are required.

If a User creation API times out after being sent, the outcome may have already happened at the target. Before re-creating, the connector must verify the outcome or use deduplication mechanisms supported by the target. Do not claim an account with the same email without sufficient mapping evidence.

Resending invitations also needs a contract: which invitation remains valid, which was revoked, and whether a retry generates an additional usable secret. "Sent the email twice" must not turn into two unintended independent account-claiming flows.

### 10.3. Durably persist work before treating it as accepted

If a request is updated and then fails before publishing work to a queue, a provisioning step can be dropped. A design can persist state and an outbox record within the same local transaction, then hand off work to a worker capable of redelivery.

That is a guarantee at the chosen storage boundary, not a distributed transaction spanning every target application. Consumers still need to handle duplicates, ordering, and partial failures.

### 10.4. Incorrect provisioning must not be fixed by granting broader access

If an application has a broken connector, do not create a shared account or grant a temporary admin role just so the newcomer can start working quickly. Exceptions require approval with clear scope, duration, and termination methods.

If one entitlement succeeds while another fails, deciding whether to keep the granted part, wait, or compensate must follow policy and dependencies. Do not arbitrarily delete all created accounts just to make a dashboard look error-free.

### 10.5. Newer desired state must win over old work by contract

When a joiner is cancelled or a start date changes, old jobs must be revoked or rescheduled. If an old request was already sent and the outcome is unknown, handle it per target protocol rather than assuming cancelling a local job cancelled the remote operation.

For requirements needing strong protection against late activation, target-side mechanisms and access control points must satisfy that requirement. A lock in an internal worker does not by itself prevent a target from processing a request it already received later.

## 11. Changes, cancellations, and other joiner types

### 11.1. Postponing or changing the start date

Changing the timing must update the intent, activation schedule, and time-dependent preboarding sessions or permissions. You must know where old schedules still reside, not just update one field on a profile.

When an old scheduled job fires, current version/time checks must force it to wait or stop. Never treat job creation time as proof that the start date is still accurate.

### 11.2. Cancelling a request after accounts are prepared

Revoke related invitations or setup sessions, prevent activation under old schedules, and clean up permissions/accounts created by that request. Provisioned targets must be tracked to an appropriate outcome.

Compensation must stay within scope: a subject may still hold another valid relationship. Do not disable all of their accounts just because one old joiner request was cancelled if the model allows multiple independent relationships.

Maintain audit trails explaining what was prepared and what was revoked. Deleting job history does not mean access has been revoked.

### 11.3. Re-hires / returning workers

A returning worker can be re-linked to an old subject if properly verified per policy. However, the access plan must be based on the current engagement; do not automatically restore all prior permissions, sessions, or recovery methods simply because they were once an employee.

The new relationship needs its own effective period and grant basis. Old accounts retaining business data or ownership must also be handled under each system's rules.

### 11.4. Contractors and partners

Confirmation sources, sponsors, permission scope, and end dates may differ from employees. Extending a collaboration requires an accepted change, not an indefinite default extension simply because the account is still in use.

Do not assign a fake internal department or switch user type to employee just to apply an unsuitable permission template.

### 11.5. New workloads

A new service account or workload needs an owner, purpose, environment, permitted resources, and an appropriate credential lifecycle. By default, it does not complete onboarding via the same email invitation or human MFA methods.

You can reuse the principles of authoritative sources, approval, least privilege, provisioning, and verification. However, workload permissions must follow the service's tasks, not copy all personal permissions of its creator or owner.

## 12. Protecting the process and preserving evidence

### 12.1. Joiner management APIs are authorization enforcement points

Operations to create requests, switch tenants, edit access plans, approve, resend invitations, and activate require distinct permissions by role and scope. Simply hiding buttons in the UI is insufficient if the API still accepts unauthorized callers.

Separate user-editable fields from server-determined fields. Do not mass-bind flags such as `approved`, `active`, or `privileged` from client payloads onto writable objects.

### 12.2. Limiting provisioning component privileges

A connector only needs permissions for the tenants, resource types, and fields it manages. Operations accounts should not implicitly have permission to alter approvals, create access exceptions, or bypass source restrictions.

Permissions to edit templates, mappings, and effective schedules can impact many joiners simultaneously, so such configuration changes must be governed with care commensurate with their impact.

### 12.3. Auditing decisions and outcomes

A useful evidence set includes request/engagement ID, subject, tenant, source and revision, effective timestamp, access plan, approvers, completed setup steps, and per-target outcomes.

It must be possible to explain why a permission was granted and why usage was allowed at a specific time. Recording only "job succeeded" is insufficient without evidence of the target account or entitlement.

Do not log raw invitation tokens, passwords, MFA codes, connector secrets, or full HR records for debugging convenience. Observers checking progress do not necessarily need access to all sensitive newcomer data.

## 13. Completion criteria and practice matrix

### 13.1. Completion based on defined mandatory capabilities

A criteria set may require the relationship to remain valid, correct subject/tenant, accepted current access plan, satisfied mandatory authentication conditions, and verified appropriate states at mandatory targets.

An optional application awaiting approval can be reported separately per contract. Conversely, do not mark overall onboarding complete if a mandatory target still has an undetermined outcome.

Confirming capabilities must rely on system evidence and permitted flows, not asking the user for secrets so an administrator can log in as them. Beyond required permissions, verify that restricted scopes remain closed, such as other tenants' data or unapproved administrative roles.

### 13.2. Meaningful operational metrics

You can track readiness rate at start time, approval wait time, per-target provisioning latency, identity conflict counts, incomplete invitations, failed jobs, and permissions granted outside the access plan.

Do not optimize completion rate by dropping MFA, opening access early, or relaxing verification checks. Speed metrics must be evaluated alongside linking quality, permission accuracy, and cancellation/revocation capability.

### 13.3. Self-verification matrix

| Scenario | Expected outcome | Aspect under review |
| --- | --- | --- |
| Joiner event re-delivered | No unintended duplicate subjects/accounts created | Correlation and idempotency |
| Two people share the same name | Not auto-merged | Source identifiers and mapping |
| Target account with same email already exists | Verify before linking | Avoid taking over the wrong principal's account |
| HR has not confirmed mandatory fields | Wait for processing | Do not fabricate entitlement data |
| Newcomer self-declares an admin role | Not granted from that payload | Authority over access plan |
| Plan modified to add permissions after approval | Re-evaluate parts requiring approval | Approvals bound to specific content |
| Recipient completes MFA before start date | Only permitted preboarding scope | Setup differs from business access |
| Start date arrives but enrollment is incomplete | Do not bypass mandatory condition | Activation gate |
| Start date is pushed back | Old schedule does not auto-activate | Current intent and effective time |
| Request cancelled after invitation sent | Invitations and related jobs processed for revocation | End-to-end lifecycle |
| User creation POST times out | Verify outcome before recreating | Prevent duplicate provisioning |
| A mandatory target still fails | Report completion criteria not yet met | Per-target status tracking |
| Linh has basic access and requests production access | Goes through a separate process | Active does not equal privileged |
| Returning worker | Plan based on current relationship | Do not blindly restore old permissions |
| Cancel one engagement while subject holds another valid one | Processed within proper scope and grant basis | Do not revoke beyond the target relationship |

These scenarios are for learners to predict and verify in practice environments, not a report that Java code or infrastructure was executed in this lesson.

## 14. End-to-end scenario: preparing early without opening access prematurely

Linh is scheduled to start at `2026-12-01T09:00:00+07:00`. HR is the authoritative relationship source in this example. The approved access plan includes the employee portal and team document read access; production admin permissions are not in the plan.

1. IAM receives the request, verifies the source, and links Linh to the appropriate subject. Source/target accounts sharing an email are checked under correlation rules.
2. The plan is computed from approved assignments and needs. Each entitlement carries a grant basis so it can later be accurately revoked.
3. Connectors create target accounts in a target-supported preparation mode and store mappings. Progress is tracked per system.
4. Linh receives the invitation, completes verification steps, and binds an appropriate authenticator. The setup session does not permit reading business documents before the effective time.
5. HR updates the start date to a later date. IAM updates the intent and schedule; an old job reaching its original trigger must check the new state and refrain from opening access on the initial date.
6. At the new effective time, the system re-evaluates the source, current approval, authentication conditions, and restrictions. If satisfied, it executes the state transition within the approved scope.
7. Mandatory targets are verified; any failing target is reported separately and handled according to dependencies. Only capabilities with sufficient evidence are reported as ready.
8. When Linh needs production access, the request enters a separate privileged access flow. Completing joiner does not substitute for that decision.

If the request is cancelled at step 4, invitations, activation schedules, and related permissions/accounts must be handled within the scope created by that request. If an old remote request still has an unknown outcome, the process must continue verifying and revoking appropriately instead of just closing an internal ticket.

This scenario highlights three independent outcomes that must align properly: still-valid business conditions, the right identity receiving the right account, and actual target capabilities matching the access plan.

## 15. Key takeaways

The joiner process onboards an identity into a system-usage relationship using authoritative sources, proper subject linking, a least-privilege access plan, and appropriate setup steps.

Account preparation, invitation claiming, authenticator enrollment, and business access eligibility are distinct milestones. Decisions at activation time must rely on current state, not merely an old approval or schedule.

The process must track each target, handle retries and controlled changes/cancellations, and retain sufficient evidence of grant reasons and outcomes. Completing joiner means achieving mandatory capabilities per policy with clearly verified access scope.

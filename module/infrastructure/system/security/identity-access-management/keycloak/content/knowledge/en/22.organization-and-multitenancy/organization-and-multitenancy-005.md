# Invitations, Onboarding, and Offboarding Membership

## Objective and End-to-End Scenario

A SaaS platform uses Keycloak Organizations to manage Acme and Globex within the same realm. Minh already has an account and needs to join Acme; Lan is a new user; Binh leaves Acme while continuing to work for Globex.

These three scenarios show that membership management is more than adding or deleting a row. The system must control invitations, verify the onboarded identity, grant appropriate permissions, and ensure permissions terminate when the organizational relationship ends.

After this lesson, learners will be able to:

- Distinguish between invitation, account, membership, and application permissions.
- Design onboarding workflows for existing account holders and new users.
- Determine the impact of managed/unmanaged membership before removing a member.
- Handle residual permissions in sessions, tokens, caches, and automatic onboarding sources.
- Build auditing and verification for the entire lifecycle rather than only checking Admin Console operations.

The content uses general concepts and is independent of language or framework. UI, APIs, and invitation administration capabilities must be verified against the exact deployed Keycloak version.

## 1. Four Objects That Must Be Managed Separately

| Object | Question It Answers | Example |
|---|---|---|
| Invitation | Who is proposed to join which organization? | Invite Minh's email to Acme |
| Account | Who is the authenticated principal? | User with issuer and subject in the realm |
| Membership | Which organizations does the account belong to? | Minh is an Acme member |
| Permission | What can the member do with tenant data? | Read invoices but not approve payouts |

Sending an invitation does not mean the recipient has accepted. Creating an account does not mean joining Acme. Having membership also does not automatically confer administrative privileges or access to all resources.

Keycloak documentation describes onboarding paths including adding existing realm users, invitations, and organization-linked identity providers. See [Managing organization members](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/managing-members.adoc).

In SaaS design, represent the link between a Keycloak organization and a data tenant using governed identifiers. Do not use a company name or email domain as the sole key governing authorization.

## 2. Define the Business Lifecycle Before Automating

A workflow model might look like:

```mermaid
stateDiagram-v2
    [*] --> NotAMember
    NotAMember --> Invited: Valid and approved request
    Invited --> Onboarding: Recipient opens onboarding flow
    Invited --> Expired: Expiration reached
    Invited --> Cancelled: Authorized person cancels
    Expired --> Invited: Resend approved
    Onboarding --> Active: Identity and conditions verified
    Onboarding --> Rejected: Wrong recipient or ineligible
    Active --> Offboarding: Offboarding decision
    Offboarding --> Terminated: Revocation and verification complete
    Terminated --> Invited: New joining process approved
```

These are illustrative application/governance business states, not built-in enums or buttons in Keycloak.

Define state transition conditions and accountable owners:

- Who is permitted to create invitations for Acme?
- Is approval required before granting sensitive roles?
- What conditions must the recipient satisfy before membership is usable in the application?
- When offboarding begins, which operations must be blocked immediately?
- Who confirms that revocation has propagated to APIs, BFFs, and relevant permission sources?

If the application lacks an "offboarding" state, an equivalent control mechanism may be required. Do not assume Keycloak natively provides every state of the SaaS workflow.

## 3. Create Invitations with Explicit Scope and Recipient

Before sending, an invitation request should contain at least:

```json
{
  "request_id": "join-acme-2026-0042",
  "organization_id": "org-acme-id",
  "tenant_id": "tenant-acme",
  "recipient_email": "minh@example.test",
  "requested_access": ["invoice-read"],
  "requested_by": "authorized-administrator-reference",
  "business_reason": "Joining reconciliation team",
  "approval_status": "approved"
}
```

This is an illustrative business record schema, not a Keycloak API request body. `requested_access` represents the intended access to evaluate upon onboarding; it does not mean sending an email already grants that role.

An appropriate sequence:

1. Authenticate the requesting administrator or service.
2. Verify member-management permissions specifically for Acme, not just access to a general admin screen.
3. Cross-check the organization–tenant mapping and recipient address.
4. Check existing accounts/memberships/invitations to avoid creating unintended duplicate relationships.
5. Send the invitation using the supported Keycloak version's mechanism.
6. Log the request ID and delivery evidence, without logging the full secret link.

In supported UIs, the flow typically starts from the organization, Members, Add member, and Invite member. Configure an email server appropriately for sending/receiving to work, and verify public URLs behind proxies and deployment environments.

Delegated administration capabilities vary by version. Grant only the administrative permissions needed for the assigned operations and organization; do not use a realm-wide privileged service account solely to simplify invitations.

## 4. Invitation Links Are Data That Must Be Protected

Links typically carry tokens/information for the onboarding flow. Anyone holding the link might attempt to use it, so handle it as a sensitive capability, not a public promotional URL.

Operational requirements should include:

- An invitation expiration window matching the workflow.
- Never logging full tokens/links into logs, analytics, or support tickets.
- Never passing credentials in recipient-chosen redirect parameters.
- Mechanisms to detect misdirected sends, cancel, and resend.
- Rate limits on sending invitations to prevent spam and resource abuse.
- Verifying old links after resend, cancellation, expiration, or prior use.

Current documentation describes managing Pending/Expired invitations, resending, and deleting records; accepted invitations may no longer appear as pending records. Therefore, the invitation list should not be used in place of a long-term audit history.

Do not assume a Resend button always invalidates all previously sent links, or that deleting a record guarantees identical semantics across all older action token mechanisms. Verify the behavior of the exact version. If the product requires cancellation to take effect immediately, implement enforcement controls meeting that requirement.

Do not implement predictable invitation tokens like `organization_id + email`. If the application has its own invitation layer, build proper generation, verification, expiration, and anti-replay mechanisms rather than mimicking Keycloak's URL format.

## 5. Onboarding Existing Account Holders and New Users

### 5.1. Recipient Already Has an Account

Minh already has an account in the realm and receives an invitation to Acme. The workflow must bind the membership to the right principal after authentication.

Do not merely take an email from the browser and look up an account to add. Ensure the person completing the flow is the authorized recipient, per protocol checks and account-linking policy.

If the browser holds an active session for a different account, the UI must explicitly handle switching accounts or rejecting the wrong recipient. Do not silently add the currently logged-in account merely because that person possesses a copy of the link.

Scenarios to verify:

| Scenario | Requirement |
|---|---|
| Correct recipient, correct account | Bind membership to the authenticated principal |
| Browser logged into another account | Do not accept invitation for the wrong principal |
| Email changed since invitation was sent | Handle according to defined verification policy |
| Already an Acme member | Do not create duplicate access or unintended privilege escalation |
| Reused link | Produces no side effects outside the permitted workflow |

### 5.2. Recipient Does Not Yet Have an Account

Lan must create or link an identity before becoming a member. The workflow must bind the invitee to the created identity along with required verification/required actions.

An illustrative onboarding path:

```text
Verify invitation is still valid
→ Complete authentication or registration per configured flow
→ Cross-check recipient and identity data
→ Determine actual membership type
→ Create/verify membership
→ Grant initial permissions per policy
→ Record onboarding completion
```

Registration, IdP linking, and resulting membership type must follow the deployed version and configuration. Do not assume every new account created from an invitation shares the same lifecycle relationship with the organization.

### 5.3. Using an IdP Requires Controlling Both Linking and Admission

Identity brokering flows can onboard users from an organization's IdP. However, "IdP login succeeded" and "permitted to join the organization" are two conditions that must be wired accurately.

Check domain, verified email per policy, IdP–organization link, auto-membership, and broker flow. When one IdP serves multiple organizations, do not add users to all organizations simply for using the same identity provider.

Constraints of the onboarding and authentication flow are described in [Authenticating organization members](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/authenticating-members.adoc). Specific capabilities must be verified against the deployed version.

## 6. Activate Permissions After Onboarding, Not Based on Sent Email

After receiving the onboarding outcome, the application should verify:

```text
Does the invitation/request belong to the right organization?
Who is the authenticated principal?
Does the actual membership exist?
What lifecycle type does the membership have?
What initial permissions were approved?
Is the corresponding data tenant available and properly mapped?
```

An application record might store:

```json
{
  "tenant_id": "tenant-acme",
  "organization_id": "org-acme-id",
  "principal": {
    "issuer": "https://id.example.test/realms/customers",
    "subject": "user-minh"
  },
  "membership_state": "active",
  "access_package": "invoice-reader",
  "admission_request_id": "join-acme-2026-0042",
  "policy_version": "admission-v3"
}
```

This is an illustrative business storage model, not a format emitted natively by Keycloak. The `active` status must reflect a verified outcome, not a frontend self-declaration.

If application permission provisioning fails after membership is created, the system needs an error state and safe retry capability. Do not report "complete" while the user sits between two systems with inconsistent permissions.

Conversely, do not leave a temporary high-privilege role active indefinitely just because the final step did not finish. The workflow needs compensation or continuation based on persisted state.

## 7. Determine Managed/Unmanaged Impact Before Offboarding

In Organizations, managed/unmanaged describes account lifecycle, not trustworthiness or administrative privilege.

| Membership Type | Impact to Account For on Removal |
|---|---|
| Unmanaged | Organization relationship is removed; realm account can continue existing |
| Managed | Removing the member or organization can delete the realm account per the management model |

Therefore, before removing Binh from Acme, know whether that account still holds a Globex membership or other critical references. Do not choose a realm account deletion operation if the goal is solely to terminate Acme access for an account that must persist.

A pre-operation check:

```text
Principal identity = issuer + subject
Organization/tenant being left
Current membership type
Other memberships
Shared roles/credentials/sessions
Account deletion impact if any
Approver and reason
```

Changing membership type to avoid a deletion consequence is also a lifecycle change requiring design and review. Do not perform it as an ad-hoc technical step in every case.

Disabling or deleting an organization also differs from removing a member. Keycloak documentation describes the consequences for managed/unmanaged users and IdP links in [Managing an organization](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/managing-organization.adoc).

## 8. Offboarding Should Block Re-Provisioning Before Cleaning Up Relationships

A common mistake is removing an Acme membership, only for the user to log in again via an IdP with auto-membership and be re-added. The admission source remained active, so removal failed its objective.

An offboarding workflow can execute in phases:

1. Record the termination decision for the exact principal and organization.
2. Put controls in place to block new actions in the tenant being revoked, if the product has such a mechanism.
3. Block sources that could re-grant the relationship/permissions: active invitations, auto-membership, group sync, or provisioning rules.
4. Identify and remove roles/groups/permissions tied exclusively to that membership.
5. Remove the membership using the version-appropriate mechanism, after reviewing lifecycle impact.
6. Handle application sessions, tokens, caches, and related credentials.
7. Verify using new requests and previously issued credentials.
8. Record completion or remaining failed steps requiring follow-up.

This list is a cross-system design pattern, not a claim that Keycloak has a single button executing every phase.

When a user belongs to multiple organizations, do not disable a shared IdP for everyone just to revoke one membership if doing so impacts unrelated targets. Choose scoped measures, such as admission conditions, permissions at the source, or appropriate application controls.

For emergencies, policy may require blocking the entire account and its sessions. That is a different goal from offboarding a single organization; record the exact scope of the decision.

## 9. Removing Membership Does Not Make All Old Tokens and Sessions Disappear Immediately

Places where granted permissions may persist include:

| Component | What Needs Handling |
|---|---|
| Access tokens cached at clients | Lifetime contract, validation, and revocation latency |
| Refresh/offline tokens | Mechanism to prevent requesting new tokens beyond permissions, per session and policy |
| BFF/web app sessions | Remove or update tenant permissions, not just change UI state |
| Authorization caches | Invalidate keyed by exact issuer/subject/organization/tenant |
| Other application API keys/tokens | Revoke according to ownership scope and policy |
| Asynchronous tasks | Verify continuation permissions or handle per approved command |
| Issued data download links | Determine revocation capability and lifetime |

Keycloak notes that logging out a session does not by default immediately invalidate all already-issued access tokens at resource servers performing offline-only verification. See [Managing user sessions](https://www.keycloak.org/docs/latest/server_admin/#_user-sessions).

Thus, define the revocation requirement with an explicit bound—for example, Acme permissions must be denied at the API within the maximum time dictated by product policy. From that requirement, select token lifetimes, caches, live membership checks, and session updates.

Do not treat the absence of the Acme claim in a new token as proof that old tokens no longer work. Verification must include credentials issued prior to offboarding.

If a BFF holds a session shared across multiple organizations, updating Acme permissions must not inadvertently keep a shared "admin" cache valid in Acme, while avoiding breaking Globex permissions outside scope.

## 10. Terminating Permissions Differs from Deleting Data

When Binh leaves Acme, invoices Binh created or audit logs of actions taken usually remain part of Acme's business data. Deleting an account should not destroy traceability or leave documents ownerless in an uncontrolled way.

Separate decisions are needed for:

- Handing over resources, tasks, or group ownership.
- Stopping or reassigning in-flight tasks.
- Preserving principal references in audits.
- Revoking download or new data export permissions.
- Personal data retention and deletion policies per defined requirements.
- Handling replicas, caches, exports, and backups in their respective data workflows.

Do not reassign an old subject's history to a new account solely because the email matches. Emails can change or be recycled; a new identity must be treated as a new principal if issuer/subject differs.

OWASP identifies uncontrolled onboarding/offboarding and lingering permissions as a multi-tenant system risk. See [Multi-Tenant Application Security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

## 11. Make the Workflow Retryable and Auditable

Steps spanning Keycloak, the SaaS, and IdP sources are not always enclosed in an atomic transaction. Store progress, decision versions, and errors for controlled retries.

Conceptual orchestrator pseudocode:

```text
operation = requireApprovedOffboardingRequest(requestId)
subject = resolveExactPrincipal(operation)
organization = resolveExactOrganization(operation)

ensureNoNewTenantAccess(subject, organization)
ensureAdmissionSourcesCannotRecreateMembership(subject, organization)
reviewLifecycleImpactBeforeRemoval(subject, organization)
ensureOrganizationAccessRemoved(subject, organization)
ensureMembershipRemovedAccordingToReviewedPlan(subject, organization)
ensureSessionsAndCachesMeetRevocationPolicy(subject, organization)
verifyOffboardingOutcome(subject, organization)
recordCompletionOrRemainingFailures(operation)
```

These functions are application/workflow design responsibilities, not Keycloak endpoints or library APIs. `ensure` denotes state checks so retries do not create unintended side effects.

In particular, removing a managed account requires a reviewed plan; do not let a retry falsely infer that "membership is already gone" and proceed to delete another account by email.

Minimum audit data to store:

```text
Request ID and action type
Executing administrator/service
Issuer + subject of the onboarded/offboarded person
Organization ID and corresponding tenant
Before/after membership type where relevant
Timestamp, reason, and approver
Completed steps, errors, and correlation ID
API permission verification outcome
```

Do not store invitation links, passwords, or full tokens. If an invitation has been accepted and is no longer in the pending list, a separate audit record must still explain who was added, to which organization, and under which request.

## 12. Lifecycle Verification Matrix

This table defines deployment verification criteria, not results executed against a live system in this lesson.

| Scenario | Expected Outcome |
|---|---|
| Invitation sent but not yet accepted | No application permissions auto-granted solely from sent status |
| Correct recipient with existing account | Membership bound to the right principal |
| Browser logged into another account | Wrong identity is not onboarded |
| New user completes onboarding | Receives membership and initial permissions per policy and lifecycle |
| Expired, cancelled, or already-used link | Does not create membership/permissions contrary to desired state |
| Invitation resent | Old-link behavior and expiration verified per version |
| Invitation for Acme with tampered organization in request | Relationship not switched to an unrequested organization |
| Remove unmanaged Acme member who also belongs to Globex | Acme access lost; account and Globex access preserved as intended |
| Remove managed member | Account outcome matches reviewed plan |
| Log back in via IdP after offboarding | Membership not automatically re-granted against policy |
| Use old access token/session after revocation | Denied within published time bound |
| Mid-way failure in provisioning or cleanup | Resumable state recorded; retry does not open access or delete wrongly |

A complete membership lifecycle has two proofs: eligible individuals are onboarded within the right scope, and terminated individuals can no longer exercise permissions belonging to that organization. Managing invitations and membership in Keycloak is the foundation; data permissions, application sessions, and re-provisioning sources must all participate to achieve this outcome.